(() => {
  const $ = (id) => document.getElementById(id);
  const BASE = 'assets/data/volatility/';
  let manifest = null;
  let dayPayload = null;
  let historySummary = null;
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
    el.dataset.plotted = '';
    el.innerHTML = `<p class="muted">${message}</p>`;
  }
  function renderPlot(id, traces, layout, config={responsive:true,displaylogo:false}) {
    const el=$(id); if(!el || !window.Plotly) return;
    if(el.dataset.plotted!=='yes') { el.replaceChildren(); el.dataset.plotted='yes'; }
    Plotly.react(el,traces,layout,config);
  }
  function renderFits(expiry) {
    const root = $('fit-results'); root.replaceChildren();
    const svi=expiry?.svi || {};
    const fitted=svi.status==='FIT_OK' ? svi : null;
    const ssvi=dayPayload?.ssvi || {};
    const hasAny=!!fitted || ssvi.status==='FIT_OK';
    $('fit-status').textContent=hasAny ? 'FIT COMPLETE · DIAGNOSTICS' : 'REVIEW / INSUFFICIENT DATA';
    $('fit-status').className=`status ${hasAny?'warn':'pending'}`;
    $('fit-message').textContent='Raw SVI is fitted independently per expiration; SSVI is fitted snapshot-wide. Optimizer convergence is not an arbitrage-free guarantee. Review residuals, butterfly and calendar diagnostics.';
    const cards=[];
    if(fitted) cards.push({title:'RAW SVI · SELECTED EXPIRY',text:`N: ${fitted.n_points}\nRMSE total variance: ${fitted.rmse_total_variance?.toExponential(3)??'—'}\nRMSE IV: ${Number(fitted.rmse_iv_pp).toFixed(3)} pp\nMAE IV: ${Number(fitted.mae_iv_pp).toFixed(3)} pp\n(a,b,ρ,m,σ): ${[fitted.a,fitted.b,fitted.rho,fitted.m,fitted.sigma].map(x=>Number(x).toFixed(5)).join(', ')}\nMin g(k): ${Number(fitted.min_butterfly_g_grid).toFixed(5)}\n${fitted.arbitrage_grid_status}`});
    else cards.push({title:'RAW SVI · SELECTED EXPIRY',text:svi.status||'No fit available.'});
    cards.push({title:'SSVI · SNAPSHOT-WIDE',text:`Status: ${ssvi.status||'NOT_RUN'}\nUsable expiries: ${ssvi.usable_expiries??0}\nRMSE total variance: ${ssvi.rmse_total_variance?.toExponential(3)??'—'}\nButterfly sufficient conditions: ${ssvi.ssvi_butterfly_sufficient_conditions_grid?'PASS':'REVIEW'}\nCalendar monotonicity: ${ssvi.calendar_monotone_grid?'PASS':'REVIEW'}\n(ρ,η,γ): ${[ssvi.rho,ssvi.eta,ssvi.gamma].map(x=>x==null?'—':Number(x).toFixed(5)).join(', ')}`});
    cards.push({title:'FORWARD · MODEL CONVENTION',text:`F = S·exp((r−q)T)\nk = ln(K/F)\nr = 0.05% · 3M T-bill approximation\nq = 0.94% · QQQ dividend approximation\nCarry: user-supplied constant 2011 approximation\nIV vendor convention and source Delta remain unverified`});
    for(const c of cards){const el=document.createElement('div');el.className='fit-card';const b=document.createElement('b');b.textContent=c.title;const p=document.createElement('p');p.style.whiteSpace='pre-line';p.textContent=c.text;el.append(b,p);root.appendChild(el);}
    renderCalibrationCharts(expiry);
  }
  function renderCalibrationCharts(expiry){
    const svi=expiry?.svi||{}; const obs=svi.observations||{}; const curve=svi.curve||{};
    $('raw-svi-meta').textContent=expiry?`${expiry.expiration} · ${expiry.dte} DTE`:'—';
    if(svi.status==='FIT_OK' && curve.k?.length){
      const traces=[{type:'scatter',mode:'markers',name:'Market IV',x:obs.k||[],y:obs.iv_pct||[],marker:{size:6,color:'#4ba8ee'},hovertemplate:'k %{x:.4f}<br>Market %{y:.2f}%<extra></extra>'},{type:'scatter',mode:'lines',name:'Raw SVI fitted',x:curve.k,y:curve.iv_pct,line:{width:3,color:'#45d6a5'},hovertemplate:'k %{x:.4f}<br>Fitted %{y:.2f}%<extra></extra>'}];
      renderPlot('raw-svi-chart',traces,plotLayout('','Log-forward-moneyness · k','Implied volatility (%)'));
      const residual=obs.residual_pp||[];
      renderPlot('svi-residual-chart',[{type:'bar',name:'Residual',x:obs.k||[],y:residual,marker:{color:'#e8a34b'},hovertemplate:'k %{x:.4f}<br>Residual %{y:.3f} pp<extra></extra>'}],plotLayout('','Log-forward-moneyness · k','Residual (IV pp)'));
    }else{
      noPlot('raw-svi-chart',`Raw SVI unavailable: ${svi.status||'NO_FIT'}`);noPlot('svi-residual-chart','Residuals are unavailable until a Raw SVI fit succeeds.');
    }
    const ssvi=dayPayload?.ssvi||{}; const surf=ssvi.surface;
    $('ssvi-meta').textContent=ssvi.status==='FIT_OK'?`${ssvi.usable_expiries} expiries · ρ ${Number(ssvi.rho).toFixed(3)} · η ${Number(ssvi.eta).toFixed(3)} · γ ${Number(ssvi.gamma).toFixed(3)}`:(ssvi.status||'NOT RUN');
    if(surf?.iv_pct_by_T?.length){
      const x=surf.T.map(()=>surf.k); const y=surf.dte.map(d=>surf.k.map(()=>d));
      const market=(dayPayload.surface_points||[]).filter(p=>p.log_moneyness!=null&&p.iv_pct!=null);
      const traces=[{type:'surface',name:'SSVI fitted surface',x,y,z:surf.iv_pct_by_T,colorscale:'Viridis',opacity:.78,showscale:true,hovertemplate:'k %{x:.3f}<br>DTE %{y:.1f}<br>Fitted IV %{z:.2f}%<extra>SSVI</extra>'},{type:'scatter3d',mode:'markers',name:'Market observations',x:market.map(p=>p.log_moneyness),y:market.map(p=>p.dte),z:market.map(p=>p.iv_pct),marker:{size:2,color:'#f39a45',opacity:.35},hovertemplate:'k %{x:.3f}<br>DTE %{y}<br>Market IV %{z:.2f}%<extra></extra>'}];
      renderPlot('ssvi-surface-chart',traces,{paper_bgcolor:'rgba(0,0,0,0)',font:{color:'#a9bdd0',family:'DM Mono, monospace',size:10},margin:{l:0,r:0,t:8,b:0},scene:{xaxis:{title:'Log-forward-moneyness · k',gridcolor:'#1b3045'},yaxis:{title:'DTE',gridcolor:'#1b3045'},zaxis:{title:'Implied volatility (%)',gridcolor:'#1b3045'},bgcolor:'rgba(5,12,21,.25)'},legend:{orientation:'h',y:1.02,x:0}});
    }else noPlot('ssvi-surface-chart',`SSVI surface unavailable: ${ssvi.status||'NO_FIT'}`);
    const history=(dayPayload.expirations||[]).filter(e=>e.svi?.status==='FIT_OK').sort((a,b)=>a.dte-b.dte);
    renderPlot('svi-history-chart',[{type:'bar',name:'RMSE IV',x:history.map(e=>`${e.dte}D`),y:history.map(e=>e.svi.rmse_iv_pp),marker:{color:'#4ba8ee'},customdata:history.map(e=>e.expiration),hovertemplate:'%{customdata}<br>RMSE %{y:.3f} pp<extra></extra>'}],plotLayout('','Expiration · DTE','RMSE (IV pp)'));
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
    if(expiry.svi?.curve?.k?.length) traces.push({type:'scatter',mode:'lines',name:'Raw SVI fit',x:expiry.svi.curve.k,y:expiry.svi.curve.iv_pct,line:{width:3,color:'#45d6a5'},hovertemplate:'k %{x:.4f}<br>Fitted IV %{y:.2f}%<extra>Raw SVI</extra>'});
    renderPlot('smile-chart',traces,plotLayout('', useMoneyness ? 'Log-forward-moneyness · ln(K/F)' : 'Strike ($)', 'Implied volatility (%)'));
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
      : 'No exact-date QQQ underlying close is available for this snapshot. Forward-moneyness calibration is skipped rather than substituting strike for log-forward-moneyness.';
    const term=expiries.filter(e=>e.atm_iv_delta_proxy_pct!=null).sort((a,b)=>a.dte-b.dte);
    renderPlot('term-chart',[{type:'scatter',mode:'lines+markers',name:'Combined ATM proxy',x:term.map(e=>e.dte),y:term.map(e=>e.atm_iv_delta_proxy_pct),marker:{size:7}},
      {type:'scatter',mode:'lines+markers',name:'Call Δ≈+0.50',x:term.filter(e=>e.call_atm_iv_delta_proxy_pct!=null).map(e=>e.dte),y:term.filter(e=>e.call_atm_iv_delta_proxy_pct!=null).map(e=>e.call_atm_iv_delta_proxy_pct),marker:{size:5}},
      {type:'scatter',mode:'lines+markers',name:'Put Δ≈−0.50',x:term.filter(e=>e.put_atm_iv_delta_proxy_pct!=null).map(e=>e.dte),y:term.filter(e=>e.put_atm_iv_delta_proxy_pct!=null).map(e=>e.put_atm_iv_delta_proxy_pct),marker:{size:5}}],plotLayout('', 'Calendar DTE', 'IV proxy (%)'),{responsive:true,displaylogo:false});
    const points=dayPayload.surface_points || [];
    const x=points.map(p=>mode?p.log_moneyness:p.strike);
    const valid=points.filter(p=>(mode?p.log_moneyness!=null:p.strike!=null)&&p.iv_pct!=null);
    const surfaces=['C','P'].map((right,i)=>{const rows=valid.filter(p=>p.right===right);return {type:'scatter3d',mode:'markers',name:right==='C'?'Calls':'Puts',x:rows.map(p=>mode?p.log_moneyness:p.strike),y:rows.map(p=>p.dte),z:rows.map(p=>p.iv_pct),marker:{size:3,opacity:.72},hovertemplate:`${mode?'k':'Strike'} %{x}<br>DTE %{y}<br>IV %{z:.2f}%<extra>${right}</extra>`};});
    renderPlot('surface-chart',surfaces,{paper_bgcolor:'rgba(0,0,0,0)',font:{color:'#a9bdd0',family:'DM Mono, monospace',size:10},margin:{l:0,r:0,t:8,b:0},scene:{xaxis:{title:mode?'log(K/F)':'Strike',gridcolor:'#1b3045'},yaxis:{title:'DTE',gridcolor:'#1b3045'},zaxis:{title:'IV (%)',gridcolor:'#1b3045'},bgcolor:'rgba(5,12,21,.25)'},legend:{orientation:'h',y:1.02,x:0}});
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

  async function loadHistoricalSummary(){
    const statusEl=$('history-status');
    try{
      const r=await fetch(BASE+'reports/historical_surface_summary.json',{cache:'no-cache'});
      if(!r.ok) throw new Error(`HTTP ${r.status}`);
      historySummary=await r.json();
      const dates=historySummary.rows.map(x=>x.date);
      for(const id of ['history-start','history-end']){const el=$(id);el.replaceChildren();dates.forEach(d=>{const o=document.createElement('option');o.value=d;o.textContent=d;el.appendChild(o);});}
      $('history-start').value=dates[0];$('history-end').value=dates[dates.length-1];
      $('history-start').addEventListener('change',renderHistoricalSummary);
      $('history-end').addEventListener('change',renderHistoricalSummary);
      $('history-metric').addEventListener('change',renderHistoricalSummary);
      renderHistoricalSummary();statusEl.textContent=`READY · ${dates.length} SNAPSHOTS`;
    }catch(e){statusEl.textContent='SUMMARY UNAVAILABLE';noPlot('history-chart',`Historical summary unavailable: ${e.message}`);}
  }
  function renderHistoricalSummary(){
    if(!historySummary)return;
    const all=historySummary.rows;let start=$('history-start').value,end=$('history-end').value;
    if(start>end){[start,end]=[end,start];$('history-start').value=start;$('history-end').value=end;}
    const rows=all.filter(x=>x.date>=start&&x.date<=end);const key=$('history-metric').value;
    const labels={atm_iv_median_pct:'Cross-expiration ATM IV proxy (%)',rr25_median_pp:'25Δ Risk Reversal · C−P (pp)',bf25_median_pp:'25Δ Butterfly proxy (pp)',ssvi_rmse_iv_pp:'SSVI RMSE (IV pp)',raw_svi_median_rmse_iv_pp:'Raw SVI median RMSE (IV pp)',underlying_close:'QQQ close ($)'};
    const vals=rows.map(x=>x[key]);const good=vals.filter(x=>x!=null&&Number.isFinite(Number(x)));
    const sortedGood=good.slice().sort((a,b)=>a-b);const median=sortedGood.length?(sortedGood.length%2?sortedGood[(sortedGood.length-1)/2]:(sortedGood[sortedGood.length/2-1]+sortedGood[sortedGood.length/2])/2):null;
    const ss=rows.filter(x=>x.ssvi_calendar_pass&&x.ssvi_butterfly_pass).length;
    const metricStatLabel=({atm_iv_median_pct:'MEDIAN ATM IV PROXY',rr25_median_pp:'MEDIAN RR25 PROXY',bf25_median_pp:'MEDIAN BF25 PROXY',ssvi_rmse_iv_pp:'MEDIAN SSVI RMSE',raw_svi_median_rmse_iv_pp:'MEDIAN RAW SVI RMSE',underlying_close:'MEDIAN QQQ CLOSE'})[key]||'MEDIAN SELECTED METRIC';
    const metrics=[['SNAPSHOTS IN RANGE',rows.length],[metricStatLabel,median==null?'—':`${Number(median).toFixed(2)}${key==='atm_iv_median_pct'?'%':key==='underlying_close'?'':' pp'}`],['MEDIAN SSVI RMSE',(()=>{const a=rows.map(x=>x.ssvi_rmse_iv_pp).filter(x=>x!=null).sort((a,b)=>a-b);return a.length?`${a[Math.floor((a.length-1)/2)].toFixed(2)} pp`:'—';})()],['SSVI DIAGNOSTICS PASS',`${ss}/${rows.filter(x=>x.ssvi_calendar_pass!=null&&x.ssvi_butterfly_pass!=null).length}`]];
    const box=$('history-metrics');box.replaceChildren();metrics.forEach(([label,value])=>{const d=document.createElement('div');d.className='history-stat';const a=document.createElement('span');a.textContent=label;const b=document.createElement('b');b.textContent=value;d.append(a,b);box.append(d);});
    const trace={type:'scatter',mode:'lines+markers',name:labels[key],x:rows.map(x=>x.date),y:rows.map(x=>x[key]),connectgaps:false,marker:{size:5},line:{width:2},customdata:rows.map(x=>[x.candidate_count,x.expiration_count,x.ssvi_rmse_iv_pp]),hovertemplate:'%{x}<br>%{y:.3f}<br>Quotes %{customdata[0]}<br>Expiries %{customdata[1]}<br>SSVI RMSE %{customdata[2]:.3f} pp<extra></extra>'};
    renderPlot('history-chart',[trace],{...plotLayout('', 'Snapshot date',labels[key]),xaxis:{title:'Snapshot date',type:'date',gridcolor:'#1b3045'},yaxis:{title:labels[key],gridcolor:'#1b3045'},hovermode:'x unified'});
    const chart=$('history-chart');if(chart.removeAllListeners)chart.removeAllListeners('plotly_click');
    if(chart.on)chart.on('plotly_click',ev=>{const date=ev?.points?.[0]?.x;if(date&&manifest?.days?.some(d=>d.date===date)){$('snapshot-date').value=date;loadDate(date).catch(err=>$('load-message').textContent=err.message);window.scrollTo({top:0,behavior:'smooth'});}});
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
      await Promise.all([loadDate(manifest.dataset.date_max),loadHistoricalSummary()]);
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
