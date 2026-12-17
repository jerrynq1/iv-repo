(() => {
  const $ = (id) => document.getElementById(id);
  const BASE = 'assets/data/volatility/';
  let manifest = null;
  let dayPayload = null;
  let dayLoadRequestId = 0;
  let dayLoadAbortController = null;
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
  const validIv = p => p && p.iv_pct != null && Number.isFinite(Number(p.iv_pct)) && Number(p.iv_pct) > 0;
  function deltaBandCount(expiry, side) {
    const rows=(expiry?.smile?.[side]||[]).filter(p=>validIv(p)&&p.delta!=null&&Number.isFinite(Number(p.delta)));
    return rows.filter(p=>Math.abs(Math.abs(Number(p.delta))-.50)<=.10).length;
  }
  function hasDeltaBracket(expiry, side, target) {
    const ds=(expiry?.smile?.[side]||[]).filter(p=>validIv(p)&&p.delta!=null&&Number.isFinite(Number(p.delta))).map(p=>Number(p.delta)).sort((a,b)=>a-b);
    return ds.some((v,i)=>i>0&&ds[i-1]<=target&&v>=target);
  }
  function metricAvailability(expiry, kind) {
    const value=kind==='rr25'?expiry.rr25_call_minus_put_source_delta_proxy_pp:expiry.bf25_source_delta_proxy_pp;
    if(value!=null&&Number.isFinite(Number(value))) return 'Source-Delta proxy · convention unverified';
    const c=hasDeltaBracket(expiry,'C',.25), p=hasDeltaBracket(expiry,'P',-.25);
    return c&&p?'N/A · metric unavailable in export':'N/A · no valid 25Δ interpolation bracket';
  }
  function renderCalibrationReport(expiries) {
    const body=$('calibration-report-body'); if(!body)return; body.replaceChildren();
    const rows=[];
    const supportByDte = new Map((dayPayload?.ssvi?.surface?.support_by_expiry||[]).map(x=>[Number(x.dte),x]));
    for(const e of expiries||[]){
      const f=e.svi||{}, support=supportByDte.get(Number(e.dte));
      const status=f.status||'NOT_RUN', arb=f.arbitrage_grid_status||'NOT_CHECKED';
      const ksupport=support?.status==='OBSERVED_SUPPORT'?`${Number(support.k_min).toFixed(3)} to ${Number(support.k_max).toFixed(3)} (${support.n_strikes} strikes)`:'No support metadata';
      const row={expiration:e.expiration,dte:e.dte,n:f.n_points??0,status,rmse:f.rmse_iv_pp??null,mae:f.mae_iv_pp??null,butterfly:arb,support:ksupport}; rows.push(row);
      const tr=document.createElement('tr');
      const vals=[row.expiration,row.dte,row.n,row.status,row.rmse==null?'—':Number(row.rmse).toFixed(3),row.mae==null?'—':Number(row.mae).toFixed(3),row.butterfly,row.support];
      vals.forEach((v,i)=>{const td=document.createElement('td');td.textContent=v; if(i===3)td.className=status==='FIT_OK'?'status-pass':status==='FIT_FAILED'?'status-fail':'status-review'; if(i===6)td.className=String(arb).includes('PASS')?'status-pass':String(arb).includes('REVIEW')?'status-review':''; tr.appendChild(td);}); body.appendChild(tr);
    }
    $('calibration-report-note').textContent=`${rows.length} expirations · selected snapshot ${dayPayload?.date||'—'}. RMSE/MAE are measured in IV percentage points on screened calibration observations. Observed k support is separate from the full SSVI model grid; outside support is extrapolation.`;
    $('calibration-export-csv').onclick=()=>{const cols=['expiration','dte','n','status','rmse_iv_pp','mae_iv_pp','butterfly_diagnostic','observed_k_support'];const esc=v=>v==null?'':/[",\n]/.test(String(v))?'"'+String(v).replace(/"/g,'""')+'"':String(v);const csv=[cols.join(','),...rows.map(r=>[r.expiration,r.dte,r.n,r.status,r.rmse,r.mae,r.butterfly,r.support].map(esc).join(','))].join('\r\n');const blob=new Blob([csv],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=`QQQ_Module_03_Calibration_${dayPayload.date}.csv`;document.body.appendChild(a);a.click();a.remove();URL.revokeObjectURL(url);};
  }
  function noPlot(id, message) {
    const el = $(id); if (!el) return;
    if (window.Plotly) Plotly.purge(el);
    el.dataset.plotted = '';
    const note = document.createElement('p');
    note.className = 'muted'; note.textContent = message;
    el.replaceChildren(note);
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
    $('fit-message').textContent='Raw SVI is fitted independently per expiration; SSVI is fitted snapshot-wide. Surface cells outside observed calibration support are masked. Optimizer convergence and grid diagnostics are not a global arbitrage-free proof.';
    const cards=[];
    if(fitted) cards.push({title:'RAW SVI · SELECTED EXPIRY',text:`N: ${fitted.n_points}\nRMSE total variance: ${fitted.rmse_total_variance?.toExponential(3)??'—'}\nRMSE IV: ${Number(fitted.rmse_iv_pp).toFixed(3)} pp\nMAE IV: ${Number(fitted.mae_iv_pp).toFixed(3)} pp\n(a,b,ρ,m,σ): ${[fitted.a,fitted.b,fitted.rho,fitted.m,fitted.sigma].map(x=>Number(x).toFixed(5)).join(', ')}\nMin g(k): ${Number(fitted.min_butterfly_g_grid).toFixed(5)}\n${fitted.arbitrage_grid_status}`});
    else cards.push({title:'RAW SVI · SELECTED EXPIRY',text:svi.status||'No fit available.'});
    cards.push({title:'SSVI · SNAPSHOT-WIDE',text:`Optimizer: ${ssvi.status||'NOT_RUN'}\nUsable expiries: ${ssvi.usable_expiries??0}\nRMSE IV: ${ssvi.rmse_iv_pp==null?'—':Number(ssvi.rmse_iv_pp).toFixed(3)+' pp'}\nButterfly sufficient conditions: ${ssvi.ssvi_butterfly_sufficient_conditions_grid===true?'PASS':ssvi.ssvi_butterfly_sufficient_conditions_grid===false?'REVIEW':'NOT CHECKED'}\nCalendar monotonicity: ${ssvi.calendar_monotone_grid===true?'PASS':ssvi.calendar_monotone_grid===false?'REVIEW':'NOT CHECKED'}\nNote: grid/sufficient-condition diagnostics are not a global proof.\n(ρ,η,γ): ${[ssvi.rho,ssvi.eta,ssvi.gamma].map(x=>x==null?'—':Number(x).toFixed(5)).join(', ')}`});
    cards.push({title:'FORWARD · MODEL CONVENTION',text:`F = S·exp((r−q)T)\nk = ln(K/F)\nr = 0.05% · 3M T-bill approximation\nq = 0.94% · QQQ dividend approximation\nCarry: user-supplied constant 2011 approximation\nIV vendor convention and source Delta remain unverified`});
    for(const c of cards){const el=document.createElement('div');el.className='fit-card';const b=document.createElement('b');b.textContent=c.title;const p=document.createElement('p');p.style.whiteSpace='pre-line';p.textContent=c.text;el.append(b,p);root.appendChild(el);}
    renderSelectedExpiryCharts(expiry);
  }
  function renderSelectedExpiryCharts(expiry){
    const svi=expiry?.svi||{}; const obs=svi.observations||{}; const curve=svi.curve||{};
    $('raw-svi-meta').textContent=expiry?`${expiry.expiration} · ${expiry.dte} DTE`:'—';
    if(svi.status==='FIT_OK' && curve.k?.length){
      const obsRows=(obs.k||[]).map((k,i)=>({k,iv:obs.iv_pct?.[i],res:obs.residual_pp?.[i]})).filter(p=>Number.isFinite(p.k)&&Number.isFinite(p.iv)&&p.iv>0&&Number.isFinite(p.res));
      const curveRows=(curve.k||[]).map((k,i)=>({k,iv:curve.iv_pct?.[i]})).filter(p=>Number.isFinite(p.k)&&Number.isFinite(p.iv)&&p.iv>0);
      const traces=[{type:'scatter',mode:'markers',name:'Market IV · screened',x:obsRows.map(p=>p.k),y:obsRows.map(p=>p.iv),marker:{size:6,color:'#4ba8ee'},hovertemplate:'k %{x:.4f}<br>Market %{y:.2f}%<extra></extra>'},{type:'scatter',mode:'lines',name:'Raw SVI fitted',x:curveRows.map(p=>p.k),y:curveRows.map(p=>p.iv),line:{width:3,color:'#45d6a5'},hovertemplate:'k %{x:.4f}<br>Fitted %{y:.2f}%<extra></extra>'}];
      renderPlot('raw-svi-chart',traces,plotLayout('','Log-forward-moneyness · k','Implied volatility (%)'));
      renderPlot('svi-residual-chart',[{type:'bar',name:'Residual',x:obsRows.map(p=>p.k),y:obsRows.map(p=>p.res),marker:{color:'#e8a34b'},hovertemplate:'k %{x:.4f}<br>Residual %{y:.3f} pp<extra></extra>'}],plotLayout('','Log-forward-moneyness · k','Residual (IV pp)'));
    }else{
      noPlot('raw-svi-chart',`Raw SVI unavailable: ${svi.status||'NO_FIT'}`);noPlot('svi-residual-chart','Residuals are unavailable until a Raw SVI fit succeeds.');
    }
  }
  function renderSnapshotCalibrationCharts(){
    const ssvi=dayPayload?.ssvi||{}; const surf=ssvi.surface;
    $('ssvi-meta').textContent=ssvi.status==='FIT_OK'?`${ssvi.usable_expiries} expiries · ρ ${Number(ssvi.rho).toFixed(3)} · η ${Number(ssvi.eta).toFixed(3)} · γ ${Number(ssvi.gamma).toFixed(3)}`:(ssvi.status||'NOT RUN');
    if(surf?.iv_pct_by_T?.length){
      const x=surf.T.map(()=>surf.k); const y=surf.dte.map(d=>surf.k.map(()=>d));
      const market=(dayPayload.surface_points||[]).filter(p=>p.log_moneyness!=null&&validIv(p)&&Number.isFinite(Number(p.dte)));
      const supportByDte=new Map((surf.support_by_expiry||[]).map(row=>[Math.round(Number(row.dte)),row]));
      const supportFor=d=>supportByDte.get(Math.round(Number(d)));
      const inScreen=p=>Number(p.dte)>=7&&Number(p.iv_pct)>=3&&Number(p.iv_pct)<=200&&p.review_flag!==true&&p.spread_pct_mid!=null&&Number.isFinite(Number(p.spread_pct_mid))&&Number(p.spread_pct_mid)<=.25;
      const supported=market.filter(inScreen),review=market.filter(p=>!inScreen(p));
      const supportLabel=p=>{const r=supportFor(p.dte);return r?.status==='OBSERVED_SUPPORT'&&Number(p.log_moneyness)>=Number(r.k_min)&&Number(p.log_moneyness)<=Number(r.k_max)?'inside observed k-support':'outside observed k-support / extrapolation';};
      const traces=[{type:'surface',name:'SSVI fitted surface · full grid',x,y,z:surf.iv_pct_by_T,colorscale:'Viridis',opacity:.78,showscale:true,hovertemplate:'k %{x:.3f}<br>DTE %{y:.1f}<br>Fitted IV %{z:.2f}%<extra>SSVI model</extra>'},
        {type:'scatter3d',mode:'markers',name:'Market observations · calibration screen',x:supported.map(p=>p.log_moneyness),y:supported.map(p=>p.dte),z:supported.map(p=>p.iv_pct),marker:{size:3,color:'#f39a45',opacity:.58},customdata:supported.map(supportLabel),hovertemplate:'k %{x:.3f}<br>DTE %{y:.1f}<br>Market IV %{z:.2f}%<br>%{customdata}<extra>Screened market observation</extra>'},
        {type:'scatter3d',mode:'markers',name:'Market observations · review / outside screen',x:review.map(p=>p.log_moneyness),y:review.map(p=>p.dte),z:review.map(p=>p.iv_pct),marker:{size:4,color:'#ff5c8a',opacity:.82,symbol:'diamond'},customdata:review.map(p=>`${supportLabel(p)} · review flag ${p.review_flag===true?'yes':'no'} · spread/mid ${p.spread_pct_mid==null?'n/a':Number(p.spread_pct_mid).toFixed(3)}`),hovertemplate:'k %{x:.3f}<br>DTE %{y:.1f}<br>Market IV %{z:.2f}%<br>%{customdata}<extra>Review / outside calibration screen</extra>'}];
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
      const rawPts=expiry.smile?.[key] || [];
      const pts=rawPts.filter(p=>Number.isFinite(Number(p.iv_pct))&&Number(p.iv_pct)>0&&Number.isFinite(Number(p.strike))&&Number(p.strike)>0);
      const useMoneyness = dayPayload.surface_axis === 'log_forward_moneyness' && pts.some(p=>Number.isFinite(Number(p.log_moneyness)));
      const plotPts=pts.filter(p=>!useMoneyness||Number.isFinite(Number(p.log_moneyness)));
      traces.push({type:'scatter',mode:'markers',name:label,x:plotPts.map(p=>useMoneyness?p.log_moneyness:p.strike),y:plotPts.map(p=>p.iv_pct),
        customdata:plotPts.map(p=>[p.delta,p.volume,p.open_interest,p.spread_pct_mid,p.review_flag]),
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
    $('metric-rr25-status').textContent=metricAvailability(expiry,'rr25');
    $('metric-bf25-status').textContent=metricAvailability(expiry,'bf25');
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
    const termTrace=(field,name,side)=>{const rows=term.filter(e=>e[field]!=null);return {type:'scatter',mode:'lines+markers',connectgaps:false,name,x:rows.map(e=>e.dte),y:rows.map(e=>e[field]),customdata:rows.map(e=>[e.expiration,side==='BOTH'?deltaBandCount(e,'C')+deltaBandCount(e,'P'):deltaBandCount(e,side)]),marker:{size:6},hovertemplate:'%{customdata[0]}<br>DTE %{x}<br>IV %{y:.2f}%<br>Valid observations in ±0.10 Delta band: %{customdata[1]}<extra>'+name+'</extra>'};};
    renderPlot('term-chart',[termTrace('atm_iv_delta_proxy_pct','Combined ATM proxy','BOTH'),termTrace('call_atm_iv_delta_proxy_pct','Call +0.50 Delta proxy','C'),termTrace('put_atm_iv_delta_proxy_pct','Put −0.50 Delta proxy','P')],plotLayout('', 'Calendar DTE', 'IV proxy (%)'),{responsive:true,displaylogo:false});
    const points=dayPayload.surface_points || [];
    const valid=points.filter(p=>(mode?Number.isFinite(Number(p.log_moneyness)):Number.isFinite(Number(p.strike)))&&Number.isFinite(Number(p.iv_pct))&&Number(p.iv_pct)>0&&Number(p.dte)>0);
    const surfaces=['C','P'].map((right,i)=>{const rows=valid.filter(p=>p.right===right);return {type:'scatter3d',mode:'markers',name:right==='C'?'Calls':'Puts',x:rows.map(p=>mode?p.log_moneyness:p.strike),y:rows.map(p=>p.dte),z:rows.map(p=>p.iv_pct),marker:{size:3,opacity:.72},hovertemplate:`${mode?'k':'Strike'} %{x}<br>DTE %{y}<br>IV %{z:.2f}%<extra>${right}</extra>`};});
    renderPlot('surface-chart',surfaces,{paper_bgcolor:'rgba(0,0,0,0)',font:{color:'#a9bdd0',family:'DM Mono, monospace',size:10},margin:{l:0,r:0,t:8,b:0},scene:{xaxis:{title:mode?'log(K/F)':'Strike',gridcolor:'#1b3045'},yaxis:{title:'DTE',gridcolor:'#1b3045'},zaxis:{title:'IV (%)',gridcolor:'#1b3045'},bgcolor:'rgba(5,12,21,.25)'},legend:{orientation:'h',y:1.02,x:0}});
    renderCalibrationReport(expiries);
    renderSnapshotCalibrationCharts();
    if (expiries.length) {sel.value=expiries[0].expiration;renderExpiry(sel.value);} else {noPlot('smile-chart','No positive-DTE quote candidates for this snapshot.');}
    $('load-message').textContent=`Loaded ${fmt(dayPayload.candidate_count)} candidate observations across ${expiries.length} expirations. Source rows are not overwritten.`;
  }
  async function loadDate(date) {
    const entry = manifest.days.find(d => d.date === date);
    if (!entry) return;
    const requestId = ++dayLoadRequestId;
    dayLoadAbortController?.abort();
    const controller = new AbortController();
    dayLoadAbortController = controller;
    $('load-message').textContent = `Loading ${entry.file}…`;
    try {
      const res = await fetch(BASE + entry.file, {cache:'no-cache', signal:controller.signal});
      if (!res.ok) throw new Error(`HTTP ${res.status} loading ${entry.file}`);
      const payload = await res.json();
      if (requestId !== dayLoadRequestId || $('snapshot-date').value !== date) return;
      dayPayload = payload;
      renderDay();
      status(`DATA READY · ${manifest.dataset.date_min} → ${manifest.dataset.date_max}`, 'pass');
    } catch (error) {
      if (requestId !== dayLoadRequestId || error.name === 'AbortError') return;
      throw error;
    } finally {
      if (requestId === dayLoadRequestId) dayLoadAbortController = null;
    }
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
