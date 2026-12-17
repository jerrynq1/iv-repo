const fmt = n => Number(n).toLocaleString('en-US');
const el = id => document.getElementById(id);
function setMetric(index, value) {
  const node = el('metrics').children[index];
  if (node) node.querySelector('strong').textContent = value;
}
function renderChecks(checks=[]) {
  const root = el('checks-list');
  root.replaceChildren();
  if (!checks.length) {
    const p = document.createElement('p'); p.className = 'muted';
    p.textContent = 'No audit report loaded.'; root.appendChild(p); return;
  }
  const allowedStatuses = new Set(['PASS', 'WARN', 'FAIL', 'REVIEW', 'INFO']);
  for (const check of checks) {
    const row = document.createElement('div'); row.className = 'check-row';
    const label = document.createElement('span'); label.textContent = String(check.label ?? '');
    const count = document.createElement('small'); count.textContent = fmt(check.count);
    const status = document.createElement('span');
    const statusText = String(check.status ?? 'UNKNOWN').toUpperCase();
    status.className = `pill ${allowedStatuses.has(statusText) ? statusText.toLowerCase() : 'unknown'}`;
    status.textContent = statusText;
    row.append(label, count, status); root.appendChild(row);
  }
}
function renderMonthly(monthly={}) {
  const root = el('monthly-chart');
  root.replaceChildren();
  const entries = Object.entries(monthly);
  if (!entries.length) {
    const p = document.createElement('p'); p.className = 'muted';
    p.textContent = 'Monthly profile appears after audit.'; root.appendChild(p); return;
  }
  const numeric = entries.map(([month, count]) => [month, Number(count)]).filter(([, count]) => Number.isFinite(count) && count >= 0);
  const max = Math.max(...numeric.map(([, count]) => count), 1);
  for (const [month, count] of numeric) {
    const row = document.createElement('div'); row.className = 'month-row';
    const label = document.createElement('span'); label.textContent = month;
    const track = document.createElement('div'); track.className = 'bar-track';
    const fill = document.createElement('div'); fill.className = 'bar-fill';
    fill.style.width = `${Math.min(100, Math.max(1, count / max * 100))}%`;
    track.appendChild(fill);
    const value = document.createElement('span'); value.className = 'month-count'; value.textContent = fmt(count);
    row.append(label, track, value); root.appendChild(row);
  }
}

async function loadAudit() {
  try {
    const response = await fetch('assets/data/audit_summary.json', {cache:'no-store'});
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const report = await response.json();
    if (report.status !== 'completed') return;
    const status = report.overall_status || 'WARN';
    el('audit-status').textContent = `AUDIT ${status}`;
    el('audit-status').className = `status ${status.toLowerCase()}`;
    el('audit-message').textContent = `${report.source?.file_name || 'Parquet source'} · SHA-256 ${report.source?.sha256 ? report.source.sha256.slice(0,16)+'…' : 'not recorded'}. Zero OI/Volume and other diagnostics are reported, not automatically cleaned.`;
    const ds = report.dataset || {};
    setMetric(0, fmt(ds.row_count || 0));
    setMetric(1, fmt(ds.column_count || 0));
    setMetric(2, fmt(ds.trading_date_count || 0));
    setMetric(3, fmt(ds.expiration_count || 0));
    el('date-range').textContent = `${ds.date_min || '—'} → ${ds.date_max || '—'}`;
    renderChecks(report.quality?.checks || []);
    renderMonthly(ds.monthly_rows || {});
    renderRowDiagnostics(report.row_diagnostics || null);
  } catch (err) {
    console.warn('Audit summary not available yet:', err);
  }
}
loadAudit();


function renderCountList(targetId, counts) {
  const root = el(targetId);
  if (!root) return;
  root.replaceChildren();
  const entries = Object.entries(counts || {});
  if (!entries.length) {
    const p = document.createElement('p'); p.className = 'muted';
    p.textContent = 'Awaiting row-level audit.'; root.appendChild(p); return;
  }
  for (const [label, count] of entries) {
    const row = document.createElement('div'); row.className = 'check-row';
    const name = document.createElement('span'); name.textContent = label;
    const value = document.createElement('small'); value.textContent = fmt(count);
    row.append(name, value); root.appendChild(row);
  }
}
function renderRowDiagnostics(diag) {
  const status = el('diag-version');
  if (!diag) {
    if (status) { status.textContent = 'v0.2 NOT RUN'; status.className = 'status pending'; }
    return;
  }
  if (status) {
    const artifactsReady = diag.parquet_artifacts_generated === true;
    status.textContent = artifactsReady ? `DIAGNOSTICS ${diag.method_version || 'v0.2'}` : 'PREFLIGHT · ARTIFACTS PENDING';
    status.className = artifactsReady ? 'status pass' : 'status pending';
  }
  const exceptionRows = Number(diag.exception_row_count || 0);
  const metricValues = [
    fmt(exceptionRows), fmt(diag.surface_candidate_preliminary_count || 0),
    fmt(diag.exposure_candidate_preliminary_count || 0),
    fmt(diag.contract_id_identity_conflict_count || 0)
  ];
  const metrics = el('diag-metrics');
  if (metrics) [...metrics.children].forEach((node, i) => {
    const strong = node.querySelector('strong'); if (strong) strong.textContent = metricValues[i] || '—';
  });
  renderCountList('quote-status-list', diag.quote_status_counts || {});
  renderCountList('quality-class-list', diag.row_quality_class_counts || {});
  const iv = diag.iv_interpretation_review || {};
  const note = el('iv-convention-note');
  if (note) note.textContent = `IV convention: ${iv.conclusion || 'not confirmed'}. Values below 5% / above 100% are review flags under the decimal assumption, not automatic exclusions.`;
  const msg = el('diag-message');
  if (msg) {
    msg.textContent = diag.parquet_artifacts_generated === true
      ? 'Row-level review outputs are available as Parquet. Preliminary Surface/Exposure candidate sets still require underlying/forward, rate, dividend and contract-convention validation.'
      : 'Preflight row-level counts are available and aggregate-checked against the earlier Parquet audit. Run the v0.2 Colab notebook directly on Parquet to generate the authoritative row-level Parquet artifacts.';
  }
}
