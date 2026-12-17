(() => {
  'use strict';

  const DATA_ROOT = 'assets/data/options_chain';
  const $ = id => document.getElementById(id);
  const state = {
    manifest: null, currentDateRows: [], filteredRows: [], page: 1,
    selectedRecord: null, dayCache: new Map(), historyCache: new Map(),
    pageSize: 50, loadingDay: false, dayRequestId: 0, historyRequestId: 0,
    dayAbortController: null, historyAbortController: null, filterTimer: null,
  };
  const DAY_CACHE_LIMIT = 3;
  const HISTORY_CACHE_LIMIT = 4;

  function cacheGet(cache, key) {
    if (!cache.has(key)) return undefined;
    const value = cache.get(key);
    cache.delete(key); cache.set(key, value); // refresh LRU position
    return value;
  }

  function cacheSet(cache, key, value, limit) {
    if (cache.has(key)) cache.delete(key);
    cache.set(key, value);
    while (cache.size > limit) cache.delete(cache.keys().next().value);
  }

  const number = value => {
    if (value === null || value === undefined || value === '') return '—';
    const n = Number(value);
    return Number.isFinite(n) ? n.toLocaleString('en-US', {maximumFractionDigits: 6}) : '—';
  };
  const compact = value => {
    if (value === null || value === undefined || value === '') return '—';
    const n = Number(value);
    return Number.isFinite(n) ? Intl.NumberFormat('en-US', {notation:'compact', maximumFractionDigits:2}).format(n) : '—';
  };
  const text = value => value === null || value === undefined || value === '' ? '—' : String(value);
  const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  const money = value => value === null || value === undefined ? '—' : number(value);
  const fmtIV = value => value === null || value === undefined ? '—' : number(value);

  function setStatus(label, kind='pending') {
    const node = $('data-status');
    node.textContent = label;
    node.className = `status ${kind}`;
  }

  async function fetchJson(path, signal) {
    // Revalidate cached static assets instead of forcing a full no-store download.
    const response = await fetch(`${DATA_ROOT}/${path}`, {cache:'no-cache', signal});
    if (!response.ok) throw new Error(`Unable to load ${path} (HTTP ${response.status})`);
    return response.json();
  }

  function setEmptyRow(message) {
    const tr = document.createElement('tr');
    const td = document.createElement('td');
    td.colSpan = 13; td.className = 'empty-cell'; td.textContent = message;
    tr.appendChild(td); $('chain-body').replaceChildren(tr);
  }

  async function init() {
    try {
      setStatus('LOADING MANIFEST', 'loading');
      state.manifest = await fetchJson('manifest.json');
      const dataset = state.manifest.dataset || {};
      if (!Array.isArray(state.manifest.days) || !state.manifest.days.length) {
        throw new Error('Manifest contains no snapshot dates. Re-run the Parquet export.');
      }
      const dateSelect = $('snapshot-date');
      dateSelect.replaceChildren();
      for (const day of state.manifest.days) {
        const option = document.createElement('option');
        option.value = day.date;
        option.textContent = `${day.date} · ${Number(day.row_count).toLocaleString('en-US')} rows`;
        dateSelect.appendChild(option);
      }
      dateSelect.disabled = false;
      $('expiration-filter').disabled = false;
      const qualitySelect = $('quality-filter');
      for (const quality of Object.keys(state.manifest.quality?.row_quality_class_counts || {}).sort()) {
        const option = document.createElement('option'); option.value = quality; option.textContent = quality.replaceAll('_', ' '); qualitySelect.appendChild(option);
      }
      $('table-subtitle').textContent = `${dataset.date_min || '—'} → ${dataset.date_max || '—'} · ${compact(dataset.row_count)} records · ${compact(dataset.contract_id_count)} unique Contract IDs`;
      setStatus(`DATA READY · ${dataset.snapshot_count} SNAPSHOTS`, 'pass');
      dateSelect.addEventListener('change', loadDay);
      bindControls();
      await loadDay();
    } catch (error) {
      setStatus('DATA NOT LOADED', 'error');
      $('table-subtitle').textContent = error.message;
      setEmptyRow('No published chain data found. Run the Module 2 Colab exporter and publish its assets/data/options_chain folder.');
      $('history-message').textContent = 'Contract history will be available after the Explorer data bundle is exported.';
    }
  }

  function bindControls() {
    const filterIds = ['expiration-filter','right-filter','quote-filter','quality-filter','strike-min','strike-max','contract-search','sort-by','review-only','page-size'];
    filterIds.forEach(id => {
      $(id).addEventListener('input', () => {
        state.page = 1;
        if (id === 'contract-search') {
          clearTimeout(state.filterTimer);
          state.filterTimer = setTimeout(applyFilters, 110);
        } else applyFilters();
      });
    });
    $('reset-filters').addEventListener('click', resetFilters);
    $('prev-page').addEventListener('click', () => { if (state.page > 1) { state.page--; renderTable(); }});
    $('next-page').addEventListener('click', () => {
      const pages = Math.max(1, Math.ceil(state.filteredRows.length / state.pageSize));
      if (state.page < pages) { state.page++; renderTable(); }
    });
    $('load-history').addEventListener('click', () => loadHistory($('history-id').value.trim()));
    $('history-id').addEventListener('keydown', event => { if (event.key === 'Enter') loadHistory($('history-id').value.trim()); });
  }

  function resetFilters() {
    $('expiration-filter').value = 'all'; $('right-filter').value = 'all'; $('quote-filter').value = 'all'; $('quality-filter').value = 'all';
    $('strike-min').value = ''; $('strike-max').value = ''; $('contract-search').value = '';
    $('sort-by').value = 'strike_asc'; $('review-only').checked = false; $('page-size').value = '50';
    state.page = 1; applyFilters();
  }

  async function loadDay() {
    const date = $('snapshot-date').value;
    if (!date) return;
    const requestId = ++state.dayRequestId;
    state.dayAbortController?.abort();
    const controller = new AbortController();
    state.dayAbortController = controller;
    state.loadingDay = true;
    setStatus(`LOADING ${date}`, 'loading');
    $('table-title').textContent = `Options Chain · ${date}`;
    try {
      let payload = cacheGet(state.dayCache, date);
      if (!payload) {
        const dayMeta = state.manifest.days.find(day => day.date === date);
        if (!dayMeta) throw new Error(`Snapshot ${date} is not in the manifest.`);
        payload = await fetchJson(dayMeta.file, controller.signal);
        if (requestId !== state.dayRequestId || date !== $('snapshot-date').value) return;
        cacheSet(state.dayCache, date, payload, DAY_CACHE_LIMIT);
      }
      // A more recent date selection supersedes this request even if the old
      // request completed from cache while a network request was in flight.
      if (requestId !== state.dayRequestId || date !== $('snapshot-date').value) return;
      state.currentDateRows = Array.isArray(payload.records) ? payload.records : [];
      const expirations = [...new Set(state.currentDateRows.map(row => row.expiration).filter(Boolean))].sort();
      const expirySelect = $('expiration-filter');
      const currentExpiry = expirySelect.value;
      expirySelect.replaceChildren();
      const all = document.createElement('option'); all.value = 'all'; all.textContent = `All expirations (${expirations.length})`; expirySelect.appendChild(all);
      for (const expiration of expirations) {
        const option = document.createElement('option'); option.value = expiration; option.textContent = expiration; expirySelect.appendChild(option);
      }
      expirySelect.value = expirations.includes(currentExpiry) ? currentExpiry : 'all';
      setStatus(`DATA READY · ${date}`, 'pass');
      state.page = 1; applyFilters();
    } catch (error) {
      if (requestId !== state.dayRequestId || error.name === 'AbortError') return;
      setStatus('SNAPSHOT LOAD ERROR', 'error');
      setEmptyRow(error.message);
    } finally {
      if (requestId === state.dayRequestId) {
        state.loadingDay = false;
        state.dayAbortController = null;
      }
    }
  }

  function applyFilters() {
    const expiration = $('expiration-filter').value;
    const right = $('right-filter').value;
    const quote = $('quote-filter').value;
    const quality = $('quality-filter').value;
    const minRaw = $('strike-min').value.trim(), maxRaw = $('strike-max').value.trim();
    const minStrike = minRaw === '' ? -Infinity : Number(minRaw);
    const maxStrike = maxRaw === '' ? Infinity : Number(maxRaw);
    const search = $('contract-search').value.trim().toLowerCase();
    const reviewOnly = $('review-only').checked;
    state.pageSize = Number($('page-size').value) || 50;
    let rows = state.currentDateRows.filter(row => {
      const strike = Number(row.strike);
      if (expiration !== 'all' && row.expiration !== expiration) return false;
      if (right !== 'all' && row.right !== right) return false;
      if (quote !== 'all' && row.quote_status !== quote) return false;
      if (quality !== 'all' && row.row_quality_class !== quality) return false;
      if (Number.isFinite(minStrike) && strike < minStrike) return false;
      if (Number.isFinite(maxStrike) && strike > maxStrike) return false;
      if (search && !String(row.contract_id || '').toLowerCase().includes(search)) return false;
      if (reviewOnly && !row.has_any_review_flag) return false;
      return true;
    });
    const sort = $('sort-by').value;
    const sorters = {
      strike_asc: (a,b) => Number(a.strike)-Number(b.strike) || String(a.right).localeCompare(String(b.right)),
      strike_desc: (a,b) => Number(b.strike)-Number(a.strike),
      iv_desc: (a,b) => Number(b.iv ?? -Infinity)-Number(a.iv ?? -Infinity),
      volume_desc: (a,b) => Number(b.volume ?? -Infinity)-Number(a.volume ?? -Infinity),
      oi_desc: (a,b) => Number(b.open_interest ?? -Infinity)-Number(a.open_interest ?? -Infinity),
      gamma_desc: (a,b) => Number(b.gamma ?? -Infinity)-Number(a.gamma ?? -Infinity),
      spread_asc: (a,b) => Number(a.spread_pct_mid ?? Infinity)-Number(b.spread_pct_mid ?? Infinity),
    };
    rows.sort(sorters[sort] || sorters.strike_asc);
    state.filteredRows = rows;
    state.page = Math.min(state.page, Math.max(1, Math.ceil(rows.length / state.pageSize)));
    updateKpis(rows);
    renderTable();
  }

  function updateKpis(rows) {
    const sum = field => rows.reduce((total, row) => total + (Number.isFinite(Number(row[field])) ? Number(row[field]) : 0), 0);
    const twoSided = rows.filter(row => row.quote_status === 'TWO_SIDED').length;
    $('kpi-visible').textContent = compact(rows.length);
    $('kpi-two-sided').textContent = compact(twoSided);
    $('kpi-volume').textContent = compact(sum('volume'));
    $('kpi-oi').textContent = compact(sum('open_interest'));
  }

  function badge(textValue, kind) {
    const span = document.createElement('span'); span.className = `badge-mini ${kind}`; span.textContent = textValue; return span;
  }

  function renderTable() {
    const body = $('chain-body'); body.replaceChildren();
    const rows = state.filteredRows;
    const pages = Math.max(1, Math.ceil(rows.length / state.pageSize));
    const start = (state.page - 1) * state.pageSize;
    const visible = rows.slice(start, start + state.pageSize);
    $('page-info').textContent = `${rows.length.toLocaleString('en-US')} MATCHES`;
    $('result-count').textContent = rows.length ? `Showing ${start+1}–${start+visible.length} of ${rows.length.toLocaleString('en-US')} contracts` : 'No contracts match these filters';
    $('page-number').textContent = `${state.page} / ${pages}`;
    $('prev-page').disabled = state.page <= 1; $('next-page').disabled = state.page >= pages;
    if (!visible.length) { setEmptyRow('No contracts match the selected filters.'); return; }
    for (const row of visible) {
      const tr = document.createElement('tr');
      if (state.selectedRecord && state.selectedRecord.contract_id === row.contract_id && state.selectedRecord.source_row_number === row.source_row_number) tr.classList.add('selected');
      const cells = [
        text(row.expiration), number(row.strike), row.right, money(row.bid), money(row.ask), money(row.mark),
        fmtIV(row.iv), number(row.delta), number(row.gamma), compact(row.open_interest), compact(row.volume),
      ];
      cells.forEach((value, index) => {
        const td = document.createElement('td'); td.textContent = value;
        if (index === 2) td.className = row.right === 'P' ? 'right-put' : 'cell-right';
        tr.appendChild(td);
      });
      const quoteTd = document.createElement('td');
      quoteTd.appendChild(badge(row.quote_status || 'UNKNOWN', row.quote_status === 'TWO_SIDED' ? 'badge-good' : 'badge-warn'));
      tr.appendChild(quoteTd);
      const qualityTd = document.createElement('td');
      const qualityKind = row.row_quality_class === 'TWO_SIDED_UNFLAGGED' ? 'badge-good' : (row.row_quality_class === 'STRUCTURAL_ISSUE' ? 'badge-bad' : 'badge-warn');
      qualityTd.appendChild(badge(String(row.row_quality_class || 'UNKNOWN').replaceAll('_',' '), qualityKind));
      tr.appendChild(qualityTd);
      tr.addEventListener('click', () => selectRecord(row));
      body.appendChild(tr);
    }
  }

  function selectRecord(row) {
    state.selectedRecord = row;
    const root = $('contract-detail'); root.replaceChildren();
    const id = document.createElement('div'); id.className = 'detail-id'; id.textContent = row.contract_id || 'Unknown Contract ID'; root.appendChild(id);
    const fields = [
      ['Snapshot', $('snapshot-date').value], ['Expiration', row.expiration], ['DTE calendar', row.dte_calendar],
      ['Strike', row.strike], ['Right', row.right === 'C' ? 'CALL' : 'PUT'],
      ['Bid × size', `${text(row.bid)} × ${text(row.bid_size)}`], ['Ask × size', `${text(row.ask)} × ${text(row.ask_size)}`],
      ['Mark', row.mark], ['Last', row.last], ['Mid price', row.mid_price], ['Quoted spread', row.quoted_spread],
      ['Spread % of mid', row.spread_pct_mid], ['IV raw', row.iv], ['Delta', row.delta], ['Gamma', row.gamma],
      ['Theta', row.theta], ['Vega', row.vega], ['Rho', row.rho], ['Open Interest', row.open_interest],
      ['Volume', row.volume], ['Quote status', row.quote_status], ['Quality class', row.row_quality_class],
      ['Source row', row.source_row_number],
    ];
    const grid = document.createElement('div'); grid.className = 'detail-grid';
    for (const [label, value] of fields) {
      const item = document.createElement('div'); item.className = 'detail-field';
      const span = document.createElement('span'); span.textContent = label;
      const b = document.createElement('b'); b.textContent = numberLike(value);
      item.append(span,b); grid.appendChild(item);
    }
    root.appendChild(grid);
    const flags = Array.isArray(row.review_flags) ? row.review_flags : [];
    const flagWrap = document.createElement('div'); flagWrap.className = 'detail-flags';
    flagWrap.appendChild(badge(flags.length ? `${flags.length} REVIEW FLAGS` : 'NO REVIEW FLAGS', flags.length ? 'badge-warn' : 'badge-good'));
    for (const flag of flags) flagWrap.appendChild(badge(flag.replaceAll('_',' '), 'badge-neutral'));
    root.appendChild(flagWrap);
    const historyButton = document.createElement('button'); historyButton.className = 'btn btn-primary'; historyButton.type = 'button';
    historyButton.style.marginTop = '13px'; historyButton.textContent = 'Load this contract history';
    historyButton.addEventListener('click', () => { $('history-id').value = row.contract_id; loadHistory(row.contract_id); });
    root.appendChild(historyButton);
    renderTable();
  }

  function numberLike(value) {
    if (value === null || value === undefined || value === '') return '—';
    if (typeof value === 'number' || !Number.isNaN(Number(value))) return number(value);
    return String(value);
  }

  function fnvBucket(contractId, bucketCount) {
    let hash = 2166136261;
    for (let i = 0; i < contractId.length; i++) {
      hash ^= contractId.charCodeAt(i);
      hash = Math.imul(hash, 16777619) >>> 0;
    }
    return hash % bucketCount;
  }

  async function loadHistory(contractId) {
    const requestId = ++state.historyRequestId;
    state.historyAbortController?.abort();
    state.historyAbortController = null;
    if (!contractId) {
      $('history-message').textContent = 'Enter an exact Contract ID.';
      return;
    }
    const historyMeta = state.manifest?.history;
    if (!historyMeta || !historyMeta.bucket_count) {
      $('history-message').textContent = 'Contract history index is unavailable.';
      return;
    }
    const bucketNo = fnvBucket(contractId, Number(historyMeta.bucket_count));
    const bucketMeta = historyMeta.buckets.find(item => Number(item.bucket) === bucketNo);
    if (!bucketMeta) {
      $('history-message').textContent = 'No history bucket found.';
      return;
    }

    const controller = new AbortController();
    state.historyAbortController = controller;
    try {
      $('history-message').textContent = 'Loading contract history…';
      let payload = cacheGet(state.historyCache, bucketNo);
      if (!payload) {
        payload = await fetchJson(bucketMeta.file, controller.signal);
        if (requestId !== state.historyRequestId) return;
        cacheSet(state.historyCache, bucketNo, payload, HISTORY_CACHE_LIMIT);
      }
      if (requestId !== state.historyRequestId) return;
      const history = payload.contracts?.[contractId];
      if (!history || !history.length) {
        $('history-message').textContent = `Contract ID ${contractId} was not found in this dataset.`;
        $('history-body').replaceChildren();
        const tr = document.createElement('tr');
        const td = document.createElement('td');
        td.colSpan = 10; td.className = 'empty-cell'; td.textContent = 'Contract not found.';
        tr.appendChild(td); $('history-body').appendChild(tr);
        return;
      }
      $('history-message').textContent = `${history.length} EOD observations · ${history[0].date} → ${history[history.length-1].date}. Values shown as stored.`;
      const body = $('history-body'); body.replaceChildren();
      for (const record of history) {
        const tr = document.createElement('tr');
        const vals = [record.date, money(record.bid), money(record.ask), money(record.mark), fmtIV(record.iv), number(record.delta), number(record.gamma), compact(record.open_interest), compact(record.volume)];
        vals.forEach(val => { const td = document.createElement('td'); td.textContent = val; tr.appendChild(td); });
        const quote = document.createElement('td'); quote.appendChild(badge(record.quote_status || 'UNKNOWN', record.quote_status === 'TWO_SIDED' ? 'badge-good' : 'badge-warn')); tr.appendChild(quote);
        body.appendChild(tr);
      }
    } catch (error) {
      if (requestId !== state.historyRequestId || error.name === 'AbortError') return;
      $('history-message').textContent = error.message;
    } finally {
      if (requestId === state.historyRequestId) state.historyAbortController = null;
    }
  }

  init();
})();
