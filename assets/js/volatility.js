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
      $('fit-message').textContent = 'Chưa có QQQ daily close đồng bộ nên SVI/SSVI chưa được chạy.';
      const d=document.createElement('div'); d.className='fit-empty'; d.textContent='SVI/SSVI calibration requires exact-date QQQ underlying and forward-moneyness.'; root.appendChild(d); return;
    }
    const hasAny = fitted || ssvi?.status === 'FIT_OK';
    const calendarOk = ssvi?.calendar_monotone_grid === true;
    const butterflyOk = ssvi?.ssvi_butterfly_sufficient_conditions_grid === true;
    const needsReview = (ssvi?.status === 'FIT_OK' && (!calendarOk || !butterflyOk)) || (expiry?.svi?.status === 'FIT_FAILED');
    $('fit-status').textContent = needsReview ? 'FIT COMPLETE · ARBITRAGE REVIEW' : (hasAny ? 'CALIBRATION FITTED' : 'INSUFFICIENT DATA');
    $('fit-status').className = `status ${needsReview?'warn':(hasAny?'pass':'pending')}`;
    $('fit-message').textContent = 'Raw SVI is fitted independently for each expiration. SSVI is fitted snapshot-wide. FIT_OK means numerical optimizer convergence only; inspect butterfly/calendar diagnostics and data conventions before interpreting the surface.';
    const cards=[];
    if (fitted) cards.push({title:'RAW SVI · SELECTED EXPIRY', text:`N: ${fitted.n_points}
RMSE total variance: ${Number(fitted.rmse_total_variance).toExponential(3)}
MAE total variance: ${Number(fitted.mae_total_variance).toExponential(3)}
RMSE IV: ${Number(fitted.rmse_iv_decimal*100).toFixed(3)} pp
(a,b,ρ,m,σ): ${[fitted.a,fitted.b,fitted.rho,fitted.m,fitted.sigma].map(v=>Number(v).toFixed(4)).join(', ')}
Min g(k): ${Number(fitted.min_butterfly_g_grid).toFixed(5)}
Grid: ${fitted.arbitrage_grid_status}`});
    else cards.push({title:'RAW SVI · SELECTED EXPIRY', text:expiry?.svi?.status || 'No fit for selected expiration.'});
    cards.push({title:'SSVI · SNAPSHOT-WIDE', text:ssvi ? `Status: ${ssvi.status}
Usable expiries: ${ssvi.usable_expiries ?? 0}
RMSE total variance: ${ssvi.rmse_total_variance?.toExponential(3) ?? '—'}
ρ / η / γ: ${[ssvi.rho,ssvi.eta,ssvi.gamma].map(v=>v==null?'—':Number(v).toFixed(4)).join(' / ')}
Butterfly sufficient conditions: ${butterflyOk?'PASS':'REVIEW'}
Calendar monotonic grid: ${calendarOk?'PASS':'REVIEW'}` : 'No SSVI report.'});
    const carry = dayPayload?.carry || {};
    cards.push({title:'FORWARD · MODEL CONVENTION', text:`F = S·exp((r−q)T)
k = ln(K/F)
r: ${((carry.risk_free_rate_annual_decimal ?? manifest.method.risk_free_rate_annual_decimal ?? 0)*100).toFixed(3)}% · 3M T-bill
q: ${((carry.dividend_yield_annual_decimal ?? manifest.method.dividend_yield_annual_decimal ?? 0)*100).toFixed(3)}% · QQQ dividend yield
Source: ${carry.source || manifest.method.carry_status || 'NOT REPORTED'}
IV scale: decimal assumption; vendor convention unverified`});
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
    if (expiry.svi?.status === 'FIT_OK' && useMoneyness) {
      const f=expiry.svi, T=Number(expiry.dte)/365;
      const lo=Math.min(-0.8,...traces.flatMap(t=>t.x.filter(Number.isFinite)));
      const hi=Math.max(0.8,...traces.flatMap(t=>t.x.filter(Number.isFinite)));
      const grid=Array.from({length:181},(_,i)=>lo+(hi-lo)*i/180);
      const w=grid.map(k=>f.a+f.b*(f.rho*(k-f.m)+Math.sqrt((k-f.m)**2+f.sigma**2)));
      traces.push({type:'scatter',mode:'lines',name:'Raw SVI fit',x:grid,y:w.map(v=>Math.sqrt(Math.max(v,0)/T)*100),line:{width:2,dash:'solid'},hovertemplate:'k %{x:.4f}<br>Fitted IV %{y:.2f}%<extra>Raw SVI</extra>'});
    }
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
    const ss=dayPayload.ssvi;
    if (mode && ss?.status==='FIT_OK' && Array.isArray(ss.expiry_diagnostics) && ss.expiry_diagnostics.length>=3) {
      const kGrid=Array.from({length:41},(_,i)=>-0.6+i*1.2/40);
      const ordered=[...ss.expiry_diagnostics].sort((a,b)=>a.T-b.T);
      const zGrid=ordered.map(d=>kGrid.map(k=>{
        const theta=Number(d.theta), phi=Number(d.phi), rho=Number(ss.rho), T=Number(d.T);
        const w=.5*theta*(1+rho*phi*k+Math.sqrt((phi*k+rho)**2+1-rho*rho));
        return Math.sqrt(Math.max(w,0)/T)*100;
      }));
      surfaces.push({type:'surface',name:'SSVI fitted surface',x:kGrid,y:ordered.map(d=>Number(d.T)*365),z:zGrid,opacity:.48,showscale:false,colorscale:'Viridis',hovertemplate:'k %{x:.3f}<br>DTE %{y:.0f}<br>SSVI IV %{z:.2f}%<extra>SSVI</extra>'});
    }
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
