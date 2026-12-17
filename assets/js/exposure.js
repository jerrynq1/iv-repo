(() => {
  const $ = id => document.getElementById(id);
  const fmt = (v, d=0) => v == null || !Number.isFinite(Number(v)) ? '—' : Number(v).toLocaleString('en-US',{maximumFractionDigits:d});
  const esc = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  let manifest, current = {}, exportRows = {}, historical = null, research = null;
  const base='assets/data/exposure/';
  const COLORS={call:'#55a7e8',put:'#e2a65b',text:'#d7e2f0',muted:'#8fa1ba',grid:'#24344a'};
  const plotConfig={responsive:true,displaylogo:false,displayModeBar:'hover',scrollZoom:true,modeBarButtonsToRemove:['lasso2d','select2d'],toImageButtonOptions:{format:'png',filename:'qqq-module4-chart',height:900,width:1600,scale:2}};
  const plotLayout=(yTitle)=>({
    autosize:true,paper_bgcolor:'rgba(0,0,0,0)',plot_bgcolor:'rgba(0,0,0,0)',
    margin:{l:72,r:24,t:24,b:58},font:{family:'Inter,Arial,sans-serif',color:COLORS.text,size:11},
    xaxis:{title:{text:'Strike',font:{color:COLORS.muted}},gridcolor:COLORS.grid,zerolinecolor:COLORS.grid,tickfont:{color:COLORS.muted},automargin:true},
    yaxis:{title:{text:yTitle,font:{color:COLORS.muted}},gridcolor:COLORS.grid,zerolinecolor:COLORS.grid,tickfont:{color:COLORS.muted},automargin:true,exponentformat:'SI'},
    legend:{orientation:'h',y:1.12,x:0,font:{color:COLORS.muted}},hovermode:'x unified',
    hoverlabel:{bgcolor:'#111d2e',bordercolor:'#344862',font:{color:'#edf4ff',size:12}}
  });
  async function get(path){const r=await fetch(base+path,{cache:'no-store'});if(!r.ok)throw Error(`HTTP ${r.status}: ${path}`);return r.json()}
  function metricCard(label,value){return `<div class="metric"><span>${label}</span><strong>${value}</strong></div>`}
  function downloadCSV(name,rows){
    if(!rows||!rows.length)return;
    const keys=[...new Set(rows.flatMap(r=>Object.keys(r)))];
    const quote=v=>{if(v==null)return '';const s=String(v);return /[",\n]/.test(s)?`"${s.replaceAll('"','""')}"`:s};
    const csv=[keys.map(quote).join(','),...rows.map(r=>keys.map(k=>quote(r[k])).join(','))].join('\r\n');
    const blob=new Blob([csv],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');
    a.href=url;a.download=`qqq-module4-${name}-${$('snapshot-date').value}.csv`;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  function emptyPlot(target,message){const el=$(target);if(window.Plotly&&el.data)Plotly.purge(el);el.innerHTML=`<div class="empty-state">${esc(message)}</div>`}
  function plotBars(target,rows,fields,key,yTitle,compact=false){
    const el=$(target);el.classList.add('plot-host');
    const data=rows.filter(x=>x[key]!=null && fields.some(f=>x[f]!=null && Number.isFinite(Number(x[f])))).slice().sort((a,b)=>Number(a[key])-Number(b[key]));
    if(!data.length){emptyPlot(target,'No eligible observations for this selection.');return}
    const palette=fields.length===1?[COLORS.call]:[COLORS.call,COLORS.put];
    const traces=fields.map((field,i)=>({type:'bar',name:field.replaceAll('_',' ').replace(/\b(call|put)\b/i,m=>m[0].toUpperCase()+m.slice(1)),x:data.map(x=>x[key]),y:data.map(x=>x[field]==null?null:Number(x[field])),marker:{color:palette[i]},customdata:data.map(x=>[x.contract_count??null,x.expiration??'Selected expirations']),hovertemplate:`Strike %{x}<br>${field.replaceAll('_',' ')}: %{y:,.5g}<br>Contracts: %{customdata[0]}<br>Expiry: %{customdata[1]}<extra></extra>`}));
    const layout=plotLayout(yTitle);layout.barmode='group';layout.bargap=compact?.12:.18;layout.margin={l:compact?62:72,r:18,t:20,b:52};layout.height=compact?285:350;layout.xaxis.tickformat=',.2f';layout.uirevision=`${target}-${$('snapshot-date').value}-${$('expiry-filter').value}-${$('side-filter').value}`;
    el.style.height=`${layout.height}px`;
    Plotly.react(el,traces,layout,plotConfig).then(()=>{if(el.isConnected)Plotly.Plots.resize(el)});
  }
  function heatColor(value,max,signed){
    if(value==null||!Number.isFinite(value))return '#142033';
    const t=max>0?Math.sqrt(Math.min(1,Math.abs(value)/max)):0;
    const mix=(a,b,t)=>Math.round(a+(b-a)*t);
    const rgb=(a,b,t)=>`rgb(${mix(a[0],b[0],t)},${mix(a[1],b[1],t)},${mix(a[2],b[2],t)})`;
    const neutral=[22,37,56],positive=[35,139,120],negative=[155,77,85];
    return rgb(neutral,signed&&value<0?negative:positive,t);
  }
  function plotLines(target,traces,yTitle){
    const el=$(target); if(!traces.length || !traces.some(t=>t.y.some(v=>v!=null&&Number.isFinite(Number(v))))){emptyPlot(target,'No eligible observations for this selection.');return}
    const layout=plotLayout(yTitle);layout.height=340;layout.xaxis.type='category';layout.margin={l:78,r:24,t:24,b:62};
    el.style.height='340px';Plotly.react(el,traces,layout,plotConfig).then(()=>{if(el.isConnected)Plotly.Plots.resize(el)});
  }
  function expirationPass(expiration){const selected=$('expiry-filter').value;if(selected!=='ALL'&&expiration!==selected)return false;const range=$('dte-filter')?.value||'ALL';if(range==='ALL')return true;const snap=new Date($('snapshot-date').value+'T00:00:00Z'),exp=new Date(expiration+'T00:00:00Z');const dte=Math.round((exp-snap)/86400000);if(range==='0-7')return dte>=0&&dte<=7;if(range==='8-30')return dte>=8&&dte<=30;if(range==='31-90')return dte>=31&&dte<=90;return dte>=91}
  function selectedContracts(rows){return (rows||[]).filter(r=>expirationPass(r.expiration))}
  function aggregateContracts(rows,fields){const m=new Map();for(const r of rows){const k=Number(r.strike);if(!Number.isFinite(k))continue;const b=m.get(k)||{};for(const f of fields){const v=r[f];if(v!=null&&Number.isFinite(Number(v)))b[f]=(b[f]||0)+Number(v)}m.set(k,b)}return [...m.entries()].sort((a,b)=>a[0]-b[0]).map(([strike,v])=>({strike,...v}))}
  function renderAdvanced(){
    const metric=$('advanced-metric').value, rows=(current.advanced?.by_strike_expiration||[]).filter(r=>expirationPass(r.expiration));
    const sums=new Map();for(const r of rows){const k=Number(r.strike);sums.set(k,(sums.get(k)||0)+Number(r[metric]||0))}
    const data=[...sums].sort((a,b)=>a[0]-b[0]).map(([strike,value])=>({strike,[metric]:value}));exportRows.advanced=data;plotBars('advanced-chart',data,[metric],'strike',metric.replaceAll('_',' '));
  }
  function renderDex(){
    const side=$('side-filter').value, rows=(current.dex?.by_strike_expiration||[]).filter(r=>expirationPass(r.expiration));
    const fields=side==='C'?['call_dex_spot_notional_usd']:side==='P'?['put_dex_spot_notional_usd']:['call_dex_spot_notional_usd','put_dex_spot_notional_usd'];
    const sums=new Map();for(const r of rows){const k=Number(r.strike),b=sums.get(k)||{};for(const f of fields)b[f]=(b[f]||0)+Number(r[f]||0);sums.set(k,b)}
    const data=[...sums].sort((a,b)=>a[0]-b[0]).map(([strike,v])=>({strike,...v}));exportRows.dex=data;plotBars('dex-chart',data,fields,'strike','DEX spot notional (USD)');
  }
  function renderZeroGamma(){
    const pack=current.zero_gamma;if(!pack)return;const scenario=$('zero-gamma-scenario').value;const z=pack.scenarios?.[scenario]||pack;
    $('zero-gamma-status').textContent=`${z.status} · ${scenario.replaceAll('_',' ')}`;
    const roots=z.roots||[];const nearest=roots.length?roots.map(r=>fmt(r.spot,3)).join(' · '):'No root in supported range';
    $('gamma-regime-metrics').innerHTML=metricCard('Scenario regime at Spot',z.regime_at_spot||'—')+metricCard('Signed GEX at Spot',`$${fmt(z.gex_at_spot_usd,0)}`)+metricCard('Zero Gamma root(s)',nearest)+metricCard('Supported Spot range',z.supported_spot_range?.map(x=>fmt(x,2)).join(' – ')||'—');
    const grid=z.grid||[];exportRows.zero_gamma=grid.map(r=>({...r,scenario}));plotLines('zero-gamma-chart',[{type:'scatter',mode:'lines',name:'Signed GEX · 1% move',x:grid.map(x=>fmt(x.spot,2)),y:grid.map(x=>x.signed_gex_1pct_usd),line:{color:'#55a7e8',width:2},hovertemplate:'Hypothetical Spot %{x}<br>Signed GEX $%{y:,.0f}<extra></extra>'}],'Signed GEX (USD / 1% move)');
    $('zero-gamma-diagnostics').textContent=`Root method: ${z.root_method||'—'} · Grid: ${z.grid_points||0} points · Range: ${z.supported_spot_range?.join('–')||'—'} · Roots found: ${z.diagnostics?.roots_found??roots.length}. ${z.warning||''}`;
  }
  function renderHistorical(){
    if(!historical)return;const days=historical.days||[];const dates=days.map(x=>x.snapshot_date);const spots=days.map(x=>x.spot_close);const scenario=$('zero-gamma-scenario').value;const roots=days.map(x=>x.zero_gamma_first_root_by_scenario?.[scenario]??null);
    plotLines('historical-chart',[{type:'scatter',mode:'lines',name:'QQQ Spot close',x:dates,y:spots,line:{color:'#55a7e8',width:2}},{type:'scatter',mode:'markers',name:'First Zero Gamma root',x:dates,y:roots,marker:{color:'#e2a65b',size:5},connectgaps:false}],'QQQ price (USD)');
  }
  function renderHistoricalResearch(){
    if(!research)return;const h1=research.horizons?.['1'],h5=research.horizons?.['5'];
    const card=(h,label)=>h?.status==='OK'?metricCard(`${label} test n`,fmt(h.test?.n))+metricCard(`${label} test MAE`,fmt(h.test?.mae,4))+metricCard(`${label} test directional accuracy`,h.test?.directional_accuracy==null?'—':`${fmt(h.test.directional_accuracy*100,1)}%`):metricCard(`${label} status`,h?.status||'Unavailable');
    $('research-metrics').innerHTML=card(h1,'1-snapshot')+card(h5,'5-snapshot')+metricCard('Snapshots',fmt(research.snapshot_count))+metricCard('Split','60 / 20 / 20');
    const labels=['1-snapshot','5-snapshot'];const test=[h1?.test?.directional_accuracy??null,h5?.test?.directional_accuracy??null];const zero=[h1?.test_zero_return_baseline?.directional_accuracy??null,h5?.test_zero_return_baseline?.directional_accuracy??null];
    const el=$('research-chart');el.style.height='320px';Plotly.react(el,[{type:'bar',name:'Chronological test model',x:labels,y:test,marker:{color:COLORS.call},hovertemplate:'%{x}<br>Directional accuracy %{y:.1%}<extra></extra>'},{type:'bar',name:'Zero-return baseline',x:labels,y:zero,marker:{color:COLORS.muted},hovertemplate:'%{x}<br>Baseline %{y:.1%}<extra></extra>'}],{...plotLayout('Directional accuracy'),height:320,barmode:'group',yaxis:{...plotLayout('Directional accuracy').yaxis,tickformat:'.0%',range:[0,1]}},plotConfig).then(()=>{if(el.isConnected)Plotly.Plots.resize(el)});
    const regimes=research.event_study_signed_gex_regime||{};$('research-regimes').textContent=`Hypothetical signed-GEX regime counts: positive ${regimes.positive_signed_gex?.snapshot_count??0}; negative ${regimes.negative_signed_gex?.snapshot_count??0}. These are conditional descriptive summaries, not actual dealer positioning. ${ (research.limitations||[]).join(' ')}`;
  }
  function renderScenario(){
    const pack=current.scenarios;if(!pack){emptyPlot('scenario-chart','Scenario data is unavailable for this snapshot.');exportRows.scenario=[];const btn=document.querySelector('[data-export="scenario"]');if(btn)btn.disabled=true;return}
    const px=Number($('scenario-price').value),iv=Number($('scenario-iv').value),days=Number($('scenario-time').value),sign=$('scenario-sign').value,metric=$('scenario-metric').value;
    const rows=pack.scenarios||[],find=(p,v,t)=>rows.find(x=>Number(x.price_shock_pct)===p&&Number(x.iv_shock_points)===v&&Number(x.time_shock_calendar_days)===t);
    const base=find(0,0,0),scenario=find(px,iv,days);if(!base||!scenario||base.status!=='OK'||scenario.status!=='OK'){emptyPlot('scenario-chart','Selected scenario has no valid model results.');exportRows.scenario=[];$('scenario-metrics').innerHTML=metricCard('Scenario status',scenario?.status||'Missing')+metricCard('Valid contracts',fmt(scenario?.contract_count));$('scenario-diagnostics').textContent='Invalid IV, expired contracts or BSM calculation failures are excluded and counted; no values are replaced with zero.';const btn=document.querySelector('[data-export="scenario"]');if(btn)btn.disabled=true;return}
    const signs={ALL_LONG_OPTIONS:[1,1],ALL_SHORT_OPTIONS:[-1,-1],CALLS_SHORT_PUTS_LONG:[-1,1],CALLS_LONG_PUTS_SHORT:[1,-1]}[sign];
    const value=(r)=>metric==='scenario_signed_gex_1pct_usd'?r.metrics.call_gex_1pct_usd*signs[0]+r.metrics.put_gex_1pct_usd*signs[1]:metric==='scenario_signed_dex_spot_notional_usd'?r.metrics.call_dex_spot_notional_usd*signs[0]+r.metrics.put_dex_spot_notional_usd*signs[1]:r.metrics[metric];
    const a=value(base),b=value(scenario),label=metric.replaceAll('_',' '),unit=metric.includes('gex')?'USD / 1% move':metric.includes('dex')?'USD spot-notional':'OI-weighted model sensitivity';
    $('scenario-metrics').innerHTML=metricCard('Base value',fmt(a,2))+metricCard('Scenario value',fmt(b,2))+metricCard('Change',fmt(b-a,2))+metricCard('Valid contracts',fmt(scenario.contract_count))+metricCard('Excluded contracts',fmt(Object.values(scenario.skipped_counts||{}).reduce((x,y)=>x+Number(y||0),0)));
    $('scenario-diagnostics').textContent=`Base ${base.valuation_date} → scenario ${scenario.valuation_date}; Spot ${fmt(scenario.spot_base,2)} → ${fmt(scenario.spot_scenario,2)}; IV shock ${iv} volatility points; time advance ${days} calendar days; sign assumption ${sign}. Excluded: ${JSON.stringify(scenario.skipped_counts||{})}. OI and listed contracts held fixed.`;
    exportRows.scenario=[{snapshot_date:scenario.snapshot_date,valuation_date:scenario.valuation_date,price_shock_pct:px,iv_shock_points:iv,time_shock_calendar_days:days,positioning_scenario:sign,metric:label,base_value:a,scenario_value:b,change:b-a,valid_contracts:scenario.contract_count,...scenario.skipped_counts}];const exportBtn=document.querySelector('[data-export="scenario"]');if(exportBtn)exportBtn.disabled=false;
    const el=$('scenario-chart');el.style.height='330px';const traces=[{type:'bar',name:'Base snapshot',x:['Base', 'Scenario'],y:[a,b],marker:{color:[COLORS.muted,COLORS.call]},hovertemplate:`%{x}<br>${label}: %{y:,.5g}<extra></extra>`}];const layout=plotLayout(unit);layout.height=330;layout.showlegend=false;layout.xaxis={...layout.xaxis,title:{text:'Scenario comparison'}};layout.yaxis={...layout.yaxis,title:{text:unit}};Plotly.react(el,traces,layout,plotConfig).then(()=>{if(el.isConnected)Plotly.Plots.resize(el)});
  }
  function renderHeatmap(rows,metric,side){
    let field=metric;
    if(side==='C')field=({unsigned_total_gex_1pct_usd:'call_gex_1pct_usd',total_oi:'call_oi',total_volume:'call_volume'})[metric]||metric;
    if(side==='P')field=({unsigned_total_gex_1pct_usd:'put_gex_1pct_usd',total_oi:'put_oi',total_volume:'put_volume'})[metric]||metric;
    const expiries=[...new Set(rows.map(x=>x.expiration).filter(Boolean))].sort();
    const strikes=[...new Set(rows.map(x=>Number(x.strike)).filter(Number.isFinite))].sort((a,b)=>a-b);
    $('heatmap-meta').textContent=`${strikes.length} strikes · ${expiries.length} expirations · ${field.replaceAll('_',' ')}`;
    if(!rows.length||!strikes.length||!expiries.length){$('heatmap').innerHTML='<div class="empty-state">No cross-tab data available for this selection.</div>';exportRows.heatmap=[];return}
    const lookup=new Map(rows.map(x=>[`${Number(x.strike)}|${x.expiration}`,x]));
    const values=strikes.map(strike=>expiries.map(exp=>{const cell=lookup.get(`${strike}|${exp}`);return !cell||cell[field]==null?null:Number(cell[field])}));
    const finite=values.flat().filter(v=>v!=null&&Number.isFinite(v));
    if(!finite.length){$('heatmap').innerHTML='<div class="empty-state">No valid values for this heatmap metric.</div>';exportRows.heatmap=[];return}
    const signed=['mean_delta','mean_theta_per_day','mean_rho_per_1_rate_point','dex_spot_notional_usd','vanna_oi_weighted','charm_day_oi_weighted'].includes(metric);
    const max=Math.max(...finite.map(v=>Math.abs(v)));
    exportRows.heatmap=strikes.flatMap((strike,i)=>expiries.map((exp,j)=>({strike,expiration:exp,metric:field,value:values[i][j],missing:values[i][j]==null})));
    let html='<div class="heatmap-scroll"><table class="heatmap"><thead><tr><th>Strike</th>'+expiries.map(e=>`<th>${esc(e)}</th>`).join('')+'</tr></thead><tbody>';
    strikes.forEach((strike,i)=>{html+=`<tr><th scope="row">${fmt(strike,2)}</th>`;expiries.forEach((exp,j)=>{const v=values[i][j],label=v==null?'—':fmt(v,metric.startsWith('mean_')?5:0),bg=heatColor(v,max,signed),title=v==null?'Missing observation':`${field}: ${v}`;html+=`<td style="background:${bg}" title="${esc(title)}" data-value="${v==null?'':v}">${label}</td>`});html+='</tr>'});
    html+='</tbody></table></div>';$('heatmap').innerHTML=html;
  }
  function render(){
    const g=current.gex,o=current.oi_volume,gr=current.greeks;if(!g||!o||!gr)return;
    // Clear all exports first: an empty filter must never leave a previous selection exportable.
    exportRows={gex:[],oi:[],volume:[],greeks:[],heatmap:[],dex:[],advanced:[],zero_gamma:[],scenario:[]};
    document.querySelectorAll('[data-export]').forEach(btn=>{btn.disabled=true;btn.setAttribute('aria-disabled','true')});
    const exp=$('expiry-filter').value,side=$('side-filter').value;
    const allCells=g.by_strike_expiration||[];
    const cells=allCells.filter(x=>expirationPass(x.expiration));
    const greekCells=(gr.by_strike_expiration||[]).filter(x=>expirationPass(x.expiration));
    const greekKey=$('greek-metric').value;
    const aggregate=field=>{const m=new Map();for(const c of cells){if(c[field]!=null){const key=Number(c.strike);m.set(key,(m.get(key)||0)+Number(c[field]))}}return m};
    const callG=aggregate('call_gex_1pct_usd'),putG=aggregate('put_gex_1pct_usd'),callOI=aggregate('call_oi'),putOI=aggregate('put_oi'),callV=aggregate('call_volume'),putV=aggregate('put_volume');
    const strikeBase=(g.by_strike||[]).map(r=>Number(r.strike)).filter(Number.isFinite);
    const strikes=[...new Set(strikeBase.concat(cells.map(c=>Number(c.strike)).filter(Number.isFinite)))].sort((a,b)=>a-b);
    const sideFields={gex:side==='C'?['call_gex_1pct_usd']:side==='P'?['put_gex_1pct_usd']:['call_gex_1pct_usd','put_gex_1pct_usd'],oi:side==='C'?['call_oi']:side==='P'?['put_oi']:['call_oi','put_oi'],volume:side==='C'?['call_volume']:side==='P'?['put_volume']:['call_volume','put_volume']};
    const gMaps={'call_gex_1pct_usd':callG,'put_gex_1pct_usd':putG};
    const oMaps={'call_oi':callOI,'put_oi':putOI,'call_volume':callV,'put_volume':putV};
    const reaggregate=(fields,maps)=>strikes.map(strike=>{const row={strike};fields.forEach(f=>{const v=maps[f].get(strike);row[f]=v===undefined?null:v});return row});
    const allExpFilter=exp==='ALL'&&($('dte-filter').value==='ALL');const gProfile=allExpFilter?(g.by_strike||[]):reaggregate(sideFields.gex,gMaps);
    const oProfile=allExpFilter?(o.by_strike||[]):reaggregate([...sideFields.oi,...sideFields.volume],oMaps);
    const greekAgg=new Map();for(const c of greekCells){const k=Number(c.strike),n=Number(c.greek_count||0),v=c[greekKey];if(v==null||!n)continue;const a=greekAgg.get(k)||{sum:0,n:0};a.sum+=Number(v)*n;a.n+=n;greekAgg.set(k,a)}
    const greekProfile=allExpFilter?(gr.by_strike||[]):strikes.map(strike=>({strike,[greekKey]:greekAgg.has(strike)?greekAgg.get(strike).sum/greekAgg.get(strike).n:null}));
    const gFields=sideFields.gex,oiFields=sideFields.oi,volFields=sideFields.volume;
    exportRows.gex=gProfile.map(r=>({strike:r.strike,...Object.fromEntries(gFields.map(f=>[f,r[f]??null]))}));
    exportRows.oi=oProfile.map(r=>({strike:r.strike,...Object.fromEntries(oiFields.map(f=>[f,r[f]??null]))}));
    exportRows.volume=oProfile.map(r=>({strike:r.strike,...Object.fromEntries(volFields.map(f=>[f,r[f]??null]))}));
    exportRows.greeks=greekProfile.map(r=>({strike:r.strike,[greekKey]:r[greekKey]??null}));
    plotBars('gex-chart',gProfile,gFields,'strike','USD exposure / 1% QQQ move');
    plotBars('oi-chart',oProfile,oiFields,'strike','Open Interest',true);
    plotBars('volume-chart',oProfile,volFields,'strike','Daily contracts traded',true);
    plotBars('greeks-chart',greekProfile,[greekKey],'strike',greekKey.replaceAll('_',' '));
    const heatMetric=$('heat-metric').value;const heatRows=cells.map(c=>({...c}));
    if(['dex_spot_notional_usd','vanna_oi_weighted','charm_day_oi_weighted'].includes(heatMetric)){
      const agg=new Map();const add=(r,field,value)=>{const key=`${Number(r.strike)}|${r.expiration}`;const a=agg.get(key)||0;agg.set(key,a+(Number(value)||0))};
      const dexRows=(current.dex?.by_strike_expiration||[]).filter(r=>expirationPass(r.expiration));
      if(heatMetric==='dex_spot_notional_usd')dexRows.forEach(r=>add(r,heatMetric,side==='C'?r.call_dex_spot_notional_usd:side==='P'?r.put_dex_spot_notional_usd:(Number(r.call_dex_spot_notional_usd||0)+Number(r.put_dex_spot_notional_usd||0))));
      else (current.advanced?.by_strike_expiration||[]).filter(r=>expirationPass(r.expiration)).forEach(r=>add(r,heatMetric,r[heatMetric]));
      heatRows.forEach(c=>{const key=`${Number(c.strike)}|${c.expiration}`;c[heatMetric]=agg.has(key)?agg.get(key):null});
    }
    renderHeatmap(heatRows,heatMetric,side);renderDex();renderAdvanced();renderZeroGamma();renderHistorical();renderScenario();renderHistoricalResearch();
    Object.entries(exportRows).forEach(([name,rows])=>{const btn=document.querySelector(`[data-export="${name}"]`);if(btn){const enabled=Array.isArray(rows)&&rows.length>0;btn.disabled=!enabled;btn.setAttribute('aria-disabled',String(!enabled))}});
    const s=o.summary,gs=g.summary;
    const scenario=$('zero-gamma-scenario').value, sg=g.signed_scenarios?.[scenario]?.net_gex_1pct_usd, sd=current.dex?.signed_scenarios?.[scenario]?.net_dex_spot_notional_usd; $('summary-metrics').innerHTML=metricCard('QQQ close',fmt(g.spot_close,2))+metricCard('Total Call OI',fmt(s.call_oi))+metricCard('Total Put OI',fmt(s.put_oi))+metricCard('Unsigned GEX · 1% move',`$${fmt(gs.unsigned_total_gex_1pct_usd/1e6,2)}M`)+metricCard('Total Volume',fmt(s.call_volume+s.put_volume))+metricCard('DEX spot notional · Call',`$${fmt(current.dex?.summary?.call_dex_spot_notional_usd/1e6,2)}M`)+metricCard('DEX spot notional · Put',`$${fmt(current.dex?.summary?.put_dex_spot_notional_usd/1e6,2)}M`)+metricCard('Hypothetical signed GEX',`$${fmt(sg/1e6,2)}M`)+metricCard('Hypothetical signed DEX',`$${fmt(sd/1e6,2)}M`);
    $('model-notes').textContent=`Snapshot ${g.snapshot_date} · BSM ACT/365 · IV decimal assumption · r=${gr.model_inputs.risk_free_rate_annual} · q=${gr.model_inputs.dividend_yield_annual} · multiplier ${gr.model_inputs.contract_multiplier}.`;
  }
  async function loadDate(date){
    $('load-status').textContent=`Loading ${date}…`;
    const [gex,oi,greeks,dex,advanced,zeroGamma,scenarios]=await Promise.all([get(`gex/days/${date}.json`),get(`oi_volume/days/${date}.json`),get(`greeks/days/${date}.json`),get(`dex/days/${date}.json`),get(`advanced/days/${date}.json`),get(`zero_gamma/days/${date}.json`),get(`scenarios/days/${date}.json`)]);
    current={gex,oi_volume:oi,greeks,dex,advanced,zero_gamma:zeroGamma,scenarios};const exps=[...new Set((gex.by_expiration||[]).map(x=>x.expiration))].sort();const old=$('expiry-filter').value;
    $('expiry-filter').innerHTML='<option value="ALL">All expirations</option>'+exps.map(x=>`<option value="${esc(x)}">${esc(x)}</option>`).join('');if(exps.includes(old))$('expiry-filter').value=old;
    render();$('load-status').textContent=`Loaded ${date} · ${fmt(gex.summary.contract_count)} contracts · ${fmt(greeks.summary.calculated_count)} Greeks calculated`;
  }
  async function init(){
    try{
      if(!window.Plotly)throw Error('Plotly.js failed to load. Check CDN access or network policy.');
      manifest=await get('manifest.json');historical=await get('historical_comparison.json');research=await get('historical_research.json');const dates=(manifest.outputs||[]).filter(x=>x.path.startsWith('gex/days/')).map(x=>x.path.split('/').pop().replace('.json','')).sort();
      if(!dates.length)throw Error('No GEX daily JSON files found in the manifest.');
      $('snapshot-date').innerHTML=dates.map(d=>`<option value="${d}">${d}</option>`).join('');$('snapshot-date').value=dates.at(-1);await loadDate($('snapshot-date').value);
      $('snapshot-date').addEventListener('change',e=>loadDate(e.target.value).catch(err=>$('load-status').textContent=err.message));
      ['expiry-filter','side-filter','dte-filter','heat-metric','greek-metric'].forEach(id=>$(id).addEventListener('change',render));$('advanced-metric').addEventListener('change',renderAdvanced);$('zero-gamma-scenario').addEventListener('change',render);['scenario-price','scenario-iv','scenario-time','scenario-sign','scenario-metric'].forEach(id=>$(id).addEventListener('change',renderScenario));
      document.querySelectorAll('[data-export]').forEach(btn=>btn.addEventListener('click',()=>downloadCSV(btn.dataset.export,exportRows[btn.dataset.export])));
      if(window.ResizeObserver){const ro=new ResizeObserver(entries=>entries.forEach(entry=>{const el=entry.target;if(el.data&&window.Plotly)Plotly.Plots.resize(el)}));['gex-chart','oi-chart','volume-chart','greeks-chart','dex-chart','advanced-chart','zero-gamma-chart','historical-chart','scenario-chart','research-chart'].forEach(id=>ro.observe($(id)));}
      window.addEventListener('resize',()=>{['gex-chart','oi-chart','volume-chart','greeks-chart','dex-chart','advanced-chart','zero-gamma-chart','historical-chart','scenario-chart','research-chart'].forEach(id=>{const el=$(id);if(el.data&&window.Plotly)Plotly.Plots.resize(el)})});
    }catch(e){$('load-status').textContent=`Unable to load Module 4 data: ${e.message}`;}
  }
  init();
})();
