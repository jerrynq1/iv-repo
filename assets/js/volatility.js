(() => {
  const $ = (id) => document.getElementById(id);
  const BASE = 'assets/data/volatility/';
  let manifest = null;
  let dayPayload = null;
  const fmt = (x) => Number(x).toLocaleString('en-US');
  const pct = (x) => x == null || !Number.isFinite(Number(x)) ? '—' : `${Number(x).toFixed(2)}%`;
  const plotLayout = (title, xTitle, yTitle) => ({
    paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(5,12,21,.25)',
    font: {color:'#a9bdd0', family:'DM Mono, monospace', size:10},
    margin:{l:55,r:18,t:18,b:48}, showlegend:true,
    xaxis:{title:xTitle,gridcolor:'#1b3045',zerolinecolor:'#29445c'},
    yaxis:{title:yTitle,gridcolor:'#1b3045',zerolinecolor:'#29445c'},
    legend:{orientation:'h',y:1.12,x:0}
  });
  function status(text, kind='pending') { $('data-status').textContent = text; $('data-status').className = `status ${kind}`; }
  function noPlot(id, message) {
    const el = $(id); if (!el) return;
    if (window.Plotly) Plotly.purge(el);
    el.innerHTML = `<p class="muted">${message}</p>`;
  }
  function renderFits(expiry) {
    const root = $('fit-results'); root.replaceChildren();
    const fitted = (expiry?.svi && expiry.svi.status === 'FIT_OK') ? expiry.svi : null;
    const ssvi = dayPayload?.ssvi;
    if (!manifest?.method?.underlying_available) {
      $('fit-status').textContent = 'DISABLED · NO UNDERLYING'; $('fit-status').className='status pending';
      $('fit-message').textContent = 'Chưa có QQQ daily close đồng bộ nên SVI/SSVI chưa được chạy. Bổ sung CSV underlying để mở calibration theo log-forward-moneyness.';
      const d=document.createElement('div'); d.className='fit-empty'; d.textContent='SVI/SSVI is not run. This is intentional; strike is not a substitute for forward moneyness.'; root.appendChild(d); return;
    }
    const hasAny = fitted || ssvi?.status === 'FIT_OK';
    const staged = expiry?.svi?.status?.startsWith('PENDING') || ssvi?.status?.startsWith('PENDING');
    $('fit-status').textContent = hasAny ? 'FIT REPORT AVAILABLE' : (staged ? 'CALIBRATION STAGED' : 'REVIEW / INSUFFICIENT DATA');
    $('fit-status').className = `status ${hasAny?'warn':'pending'}`;
    $('fit-message').textContent = staged
      ? 'Input data and forward-moneyness preparation are available. Raw SVI is scheduled for v0.7.0 and SSVI for v0.8.0; no fit is claimed in this data-QA release.'
      : 'Fit outputs are diagnostics on this snapshot. Review optimizer status, fit error, butterfly grid and SSVI calendar checks before interpretation.';
    const cards=[];
    if (fitted) cards.push({title:'RAW SVI · SELECTED EXPIRY', text:`RMSE total variance: ${fitted.rmse_total_variance?.toExponential(3) ?? '—'}\nMin g(k): ${Number(fitted.min_butterfly_g_grid).toFixed(5)}\nWing slope: ${Number(fitted.wing_slope_b_1plus_absrho).toFixed(4)}\nGrid diagnostic: ${fitted.arbitrage_grid_status}`});
    else cards.push({title:'RAW SVI · SELECTED EXPIRY', text:expiry?.svi?.status || 'No fit for selected expiration.'});
    cards.push({title:'SSVI · SNAPSHOT-WIDE', text:ssvi ? `Status: ${ssvi.status}\nUsable expiries: ${ssvi.usable_expiries ?? 0}\nRMSE: ${ssvi.rmse_total_variance?.toExponential(3) ?? '—'}\nCalendar grid: ${ssvi.calendar_monotone_grid == null ? '—' : (ssvi.calendar_monotone_grid?'PASS':'REVIEW')}` : 'No SSVI report.'});
    cards.push({title:'MODEL CONVENTION', text:'Stored vendor IV observations\nF = S·exp((r−q)T)\nk = ln(K/F)\nRates/yields from CSV or zero defaults'});
    for (const c of cards) { const el=document.createElement('div'); el.className='fit-card'; const b=document.createElement('b'); b.textContent=c.title; const p=document.createElement('p'); p.style.whiteSpace='pre-line'; p.textContent=c.text; el.append(b,p); root.appendChild(el); }
  }
  function renderExpiry(expiration) {
    const expiry = dayPayload.expirations.find(x => x.expiration === expiration) || dayPayload.expirations[0];
    if (!expiry) return;
    const side = $('right-select').value;
    const traces=[];
    for (const [key,label] of [['C','Calls'],['P','Puts']]) {
      if (side !== 'BOTH' && side !== key) continue;
      const pts=expiry.smile?.[key] || [];
      const useMoneyness = dayPayload.surface_axis === 'log_forward_moneyness' && pts.some(p=>p.log_moneyness!=null);
      traces.push({type:'scatter',mode:'markers',name:label,x:pts.map(p=>useMoneyness?p.log_moneyness:p.strike),y:pts.map(p=>p.iv_pct),
        customdata:pts.map(p=>[p.delta,p.volume,p.open_interest,p.spread_pct_mid,p.review_flag]),
        marker:{size:6,opacity:.78},
        hovertemplate:`${useMoneyness?'ln(K/F)':'Strike'} %{x}<br>IV %{y:.2f}%<br>Delta %{customdata[0]}<br>Volume %{customdata[1]}<br>OI %{customdata[2]}<br>Spread % mid %{customdata[3]}<br>Review flag %{customdata[4]}<extra>%{fullData.name}</extra>`});
    }
    const useMoneyness = dayPayload.surface_axis === 'log_forward_moneyness';
    Plotly.react('smile-chart',traces,plotLayout('', useMoneyness ? 'Log-forward-moneyness · ln(K/F)' : 'Strike ($)', 'Implied volatility (%)'),{responsive:true,displaylogo:false});
    const rr25 = expiry.rr25_call_minus_put_source_delta_proxy_pp ?? null;
    $('smile-meta').textContent=`${expiry.expiration} · ${expiry.dte} DTE · ${fmt(expiry.candidate_count)} rows · RR25 C−P ${rr25==null?'—':Number(rr25).toFixed(2)+'pp'}`;
    $('metric-atm').textContent=pct(expiry.atm_iv_delta_proxy_pct);
    $('metric-rr25').textContent=rr25==null?'—':`${Number(rr25).toFixed(2)} pp`;
    $('metric-bf25').textContent=expiry.bf25_source_delta_proxy_pp==null?'—':`${Number(expiry.bf25_source_delta_proxy_pp).toFixed(2)} pp`;
    renderFits(expiry);
  }
  function renderDay() {
    if (!dayPayload) return;
    const expiries=dayPayload.expirations || [];
    const sel=$('expiration-select'); sel.replaceChildren();
    expiries.forEach(e=>{const o=document.createElement('option');o.value=e.expiration;o.textContent=`${e.expiration} · ${e.dte} DTE`;sel.appendChild(o);});
    $('metric-candidates').textContent=fmt(dayPayload.candidate_count);
    $('metric-expiries').textContent=fmt(expiries.length);
    const mode=dayPayload.surface_axis === 'log_forward_moneyness';
    const firstForward = (dayPayload.surface_points || []).find(p=>p.forward!=null)?.forward;
    const spotClose = dayPayload.underlying?.close;
    $('metric-forward').textContent=mode
      ? `$${Number(spotClose).toFixed(2)} / $${Number(firstForward).toFixed(2)}`
      : 'Not matched';
    $('surface-axis-label').textContent=mode?'LOG-FORWARD-MONEYNESS × DTE':'STRIKE × DTE';
    $('method-warning').querySelector('p').textContent=mode
      ? `QQQ OHLC matched by exact date. Carry status: ${manifest.method.carry_status || 'NOT REPORTED'}. ${manifest.method.rate_dividend_note || 'Review carry assumptions before interpreting fitted outputs.'} Source Delta convention is still unverified.`
      : 'Without a synchronized QQQ underlying series, the 3D view uses Strike × DTE × IV and the ATM measure is only a source-Delta-near-0.50 proxy. SVI/SSVI calibration remains disabled.';
    const term=expiries.filter(e=>e.atm_iv_delta_proxy_pct!=null).sort((a,b)=>a.dte-b.dte);
    Plotly.react('term-chart',[{type:'scatter',mode:'lines+markers',name:'Combined ATM proxy',x:term.map(e=>e.dte),y:term.map(e=>e.atm_iv_delta_proxy_pct),marker:{size:7}},
      {type:'scatter',mode:'lines+markers',name:'Call Δ≈+0.50',x:term.filter(e=>e.call_atm_iv_delta_proxy_pct!=null).map(e=>e.dte),y:term.filter(e=>e.call_atm_iv_delta_proxy_pct!=null).map(e=>e.call_atm_iv_delta_proxy_pct),marker:{size:5}},
      {type:'scatter',mode:'lines+markers',name:'Put Δ≈−0.50',x:term.filter(e=>e.put_atm_iv_delta_proxy_pct!=null).map(e=>e.dte),y:term.filter(e=>e.put_atm_iv_delta_proxy_pct!=null).map(e=>e.put_atm_iv_delta_proxy_pct),marker:{size:5}}],plotLayout('', 'Calendar DTE', 'IV proxy (%)'),{responsive:true,displaylogo:false});
    const points=dayPayload.surface_points || [];
    const x=points.map(p=>mode?p.log_moneyness:p.strike);
    const valid=points.filter(p=>(mode?p.log_moneyness!=null:p.strike!=null)&&p.iv_pct!=null);
    const surfaces=['C','P'].map((right,i)=>{const rows=valid.filter(p=>p.right===right);return {type:'scatter3d',mode:'markers',name:right==='C'?'Calls':'Puts',x:rows.map(p=>mode?p.log_moneyness:p.strike),y:rows.map(p=>p.dte),z:rows.map(p=>p.iv_pct),marker:{size:3,opacity:.72},hovertemplate:`${mode?'k':'Strike'} %{x}<br>DTE %{y}<br>IV %{z:.2f}%<extra>${right}</extra>`};});
    Plotly.react('surface-chart',surfaces,{paper_bgcolor:'rgba(0,0,0,0)',font:{color:'#a9bdd0',family:'DM Mono, monospace',size:10},margin:{l:0,r:0,t:8,b:0},scene:{xaxis:{title:mode?'log(K/F)':'Strike',gridcolor:'#1b3045'},yaxis:{title:'DTE',gridcolor:'#1b3045'},zaxis:{title:'IV (%)',gridcolor:'#1b3045'},bgcolor:'rgba(5,12,21,.25)'},legend:{orientation:'h',y:1.02,x:0}},{responsive:true,displaylogo:false});
    if (expiries.length) {sel.value=expiries[0].expiration;renderExpiry(sel.value);} else {noPlot('smile-chart','No positive-DTE quote candidates for this snapshot.');}
    $('load-message').textContent=`Loaded ${fmt(dayPayload.candidate_count)} candidate observations across ${expiries.length} expirations. Source rows are not overwritten.`;
  }
  async function loadDate(date) {
    const entry=manifest.days.find(d=>d.date===date); if(!entry) return;
    $('load-message').textContent=`Loading ${entry.file}…`;
    const res=await fetch(BASE+entry.file,{cache:'no-cache'}); if(!res.ok) throw new Error(`HTTP ${res.status} loading ${entry.file}`);
    dayPayload=await res.json(); renderDay();
    status(`DATA READY · ${manifest.dataset.date_min} → ${manifest.dataset.date_max}`,'pass');
  }
  async function init() {
    try {
      const res=await fetch(BASE+'manifest.json',{cache:'no-cache'});
      if(!res.ok) throw new Error(`HTTP ${res.status}`);
      manifest=await res.json();
      const dates=$('snapshot-date'); dates.replaceChildren();
      manifest.days.forEach(d=>{const o=document.createElement('option');o.value=d.date;o.textContent=`${d.date} · ${fmt(d.candidate_count)} rows`;dates.appendChild(o);});
      const coverage = manifest.method?.underlying_coverage_pct;
      status(`DATA READY · ${manifest.dataset.date_min} → ${manifest.dataset.date_max}`,'pass');
      if (coverage != null && coverage < 100) $('load-message').textContent = `Underlying matched ${coverage.toFixed(1)}% of snapshots. Unmatched dates remain unfilled.`;
      $('load-message').textContent=`${fmt(manifest.dataset.candidate_rows)} candidate rows · ${manifest.dataset.snapshot_count} snapshots · IV scaling ${manifest.method.iv_scale}.`;
      $('snapshot-date').value=manifest.dataset.date_max;
      $('snapshot-date').addEventListener('change',e=>loadDate(e.target.value).catch(err=>$('load-message').textContent=err.message));
      $('expiration-select').addEventListener('change',e=>renderExpiry(e.target.value));
      $('right-select').addEventListener('change',()=>renderExpiry($('expiration-select').value));
      await loadDate(manifest.dataset.date_max);
    } catch(err) {
      status('MODULE 3 EXPORT NOT FOUND','pending');
      $('load-message').textContent='Chưa tìm thấy assets/data/volatility/manifest.json. Chạy notebook 02_volatility_surface.ipynb rồi đưa thư mục assets/data/volatility lên website. Chi tiết: '+err.message;
      noPlot('smile-chart','Module 3 export has not been generated yet.');
      noPlot('term-chart','Module 3 export has not been generated yet.');
      noPlot('surface-chart','Module 3 export has not been generated yet.');
    }
  }
  document.addEventListener('DOMContentLoaded',init);
})();
