(() => {
  const $ = id => document.getElementById(id);
  const fmt = (v, d=0) => v == null || !Number.isFinite(Number(v)) ? '—' : Number(v).toLocaleString('en-US',{maximumFractionDigits:d});
  const esc = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  let manifest, current = {}, exportRows = {};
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
    const signed=['mean_delta','mean_theta_per_day','mean_rho_per_1_rate_point'].includes(metric);
    const max=Math.max(...finite.map(v=>Math.abs(v)));
    exportRows.heatmap=strikes.flatMap((strike,i)=>expiries.map((exp,j)=>({strike,expiration:exp,metric:field,value:values[i][j],missing:values[i][j]==null})));
    let html='<div class="heatmap-scroll"><table class="heatmap"><thead><tr><th>Strike</th>'+expiries.map(e=>`<th>${esc(e)}</th>`).join('')+'</tr></thead><tbody>';
    strikes.forEach((strike,i)=>{html+=`<tr><th scope="row">${fmt(strike,2)}</th>`;expiries.forEach((exp,j)=>{const v=values[i][j],label=v==null?'—':fmt(v,metric.startsWith('mean_')?5:0),bg=heatColor(v,max,signed),title=v==null?'Missing observation':`${field}: ${v}`;html+=`<td style="background:${bg}" title="${esc(title)}" data-value="${v==null?'':v}">${label}</td>`});html+='</tr>'});
    html+='</tbody></table></div>';$('heatmap').innerHTML=html;
  }
  function render(){
    const g=current.gex,o=current.oi_volume,gr=current.greeks;if(!g||!o||!gr)return;
    // Clear all exports first: an empty filter must never leave a previous selection exportable.
    exportRows={gex:[],oi:[],volume:[],greeks:[],heatmap:[]};
    document.querySelectorAll('[data-export]').forEach(btn=>{btn.disabled=true;btn.setAttribute('aria-disabled','true')});
    const exp=$('expiry-filter').value,side=$('side-filter').value;
    const allCells=g.by_strike_expiration||[];
    const cells=exp==='ALL'?allCells:allCells.filter(x=>x.expiration===exp);
    const greekCells=(gr.by_strike_expiration||[]).filter(x=>exp==='ALL'||x.expiration===exp);
    const greekKey=$('greek-metric').value;
    const aggregate=field=>{const m=new Map();for(const c of cells){if(c[field]!=null){const key=Number(c.strike);m.set(key,(m.get(key)||0)+Number(c[field]))}}return m};
    const callG=aggregate('call_gex_1pct_usd'),putG=aggregate('put_gex_1pct_usd'),callOI=aggregate('call_oi'),putOI=aggregate('put_oi'),callV=aggregate('call_volume'),putV=aggregate('put_volume');
    const strikeBase=(g.by_strike||[]).map(r=>Number(r.strike)).filter(Number.isFinite);
    const strikes=[...new Set(strikeBase.concat(cells.map(c=>Number(c.strike)).filter(Number.isFinite)))].sort((a,b)=>a-b);
    const sideFields={gex:side==='C'?['call_gex_1pct_usd']:side==='P'?['put_gex_1pct_usd']:['call_gex_1pct_usd','put_gex_1pct_usd'],oi:side==='C'?['call_oi']:side==='P'?['put_oi']:['call_oi','put_oi'],volume:side==='C'?['call_volume']:side==='P'?['put_volume']:['call_volume','put_volume']};
    const gMaps={'call_gex_1pct_usd':callG,'put_gex_1pct_usd':putG};
    const oMaps={'call_oi':callOI,'put_oi':putOI,'call_volume':callV,'put_volume':putV};
    const reaggregate=(fields,maps)=>strikes.map(strike=>{const row={strike};fields.forEach(f=>{const v=maps[f].get(strike);row[f]=v===undefined?null:v});return row});
    const gProfile=exp==='ALL'?(g.by_strike||[]):reaggregate(sideFields.gex,gMaps);
    const oProfile=exp==='ALL'?(o.by_strike||[]):reaggregate([...sideFields.oi,...sideFields.volume],oMaps);
    const greekAgg=new Map();for(const c of greekCells){const k=Number(c.strike),n=Number(c.greek_count||0),v=c[greekKey];if(v==null||!n)continue;const a=greekAgg.get(k)||{sum:0,n:0};a.sum+=Number(v)*n;a.n+=n;greekAgg.set(k,a)}
    const greekProfile=exp==='ALL'?(gr.by_strike||[]):strikes.map(strike=>({strike,[greekKey]:greekAgg.has(strike)?greekAgg.get(strike).sum/greekAgg.get(strike).n:null}));
    const gFields=sideFields.gex,oiFields=sideFields.oi,volFields=sideFields.volume;
    exportRows.gex=gProfile.map(r=>({strike:r.strike,...Object.fromEntries(gFields.map(f=>[f,r[f]??null]))}));
    exportRows.oi=oProfile.map(r=>({strike:r.strike,...Object.fromEntries(oiFields.map(f=>[f,r[f]??null]))}));
    exportRows.volume=oProfile.map(r=>({strike:r.strike,...Object.fromEntries(volFields.map(f=>[f,r[f]??null]))}));
    exportRows.greeks=greekProfile.map(r=>({strike:r.strike,[greekKey]:r[greekKey]??null}));
    plotBars('gex-chart',gProfile,gFields,'strike','USD exposure / 1% QQQ move');
    plotBars('oi-chart',oProfile,oiFields,'strike','Open Interest',true);
    plotBars('volume-chart',oProfile,volFields,'strike','Daily contracts traded',true);
    plotBars('greeks-chart',greekProfile,[greekKey],'strike',greekKey.replaceAll('_',' '));
    renderHeatmap(cells,$('heat-metric').value,side);
    Object.entries(exportRows).forEach(([name,rows])=>{const btn=document.querySelector(`[data-export="${name}"]`);if(btn){const enabled=Array.isArray(rows)&&rows.length>0;btn.disabled=!enabled;btn.setAttribute('aria-disabled',String(!enabled))}});
    const s=o.summary,gs=g.summary;
    $('summary-metrics').innerHTML=metricCard('QQQ close',fmt(g.spot_close,2))+metricCard('Total Call OI',fmt(s.call_oi))+metricCard('Total Put OI',fmt(s.put_oi))+metricCard('Unsigned GEX · 1% move',`$${fmt(gs.unsigned_total_gex_1pct_usd/1e6,2)}M`);
    $('model-notes').textContent=`Snapshot ${g.snapshot_date} · BSM ACT/365 · IV decimal assumption · r=${gr.model_inputs.risk_free_rate_annual} · q=${gr.model_inputs.dividend_yield_annual} · multiplier ${gr.model_inputs.contract_multiplier}.`;
  }
  async function loadDate(date){
    $('load-status').textContent=`Loading ${date}…`;
    const [gex,oi,greeks]=await Promise.all([get(`gex/days/${date}.json`),get(`oi_volume/days/${date}.json`),get(`greeks/days/${date}.json`)]);
    current={gex,oi_volume:oi,greeks};const exps=[...new Set((gex.by_expiration||[]).map(x=>x.expiration))].sort();const old=$('expiry-filter').value;
    $('expiry-filter').innerHTML='<option value="ALL">All expirations</option>'+exps.map(x=>`<option value="${esc(x)}">${esc(x)}</option>`).join('');if(exps.includes(old))$('expiry-filter').value=old;
    render();$('load-status').textContent=`Loaded ${date} · ${fmt(gex.summary.contract_count)} contracts · ${fmt(greeks.summary.calculated_count)} Greeks calculated`;
  }
  async function init(){
    try{
      if(!window.Plotly)throw Error('Plotly.js failed to load. Check CDN access or network policy.');
      manifest=await get('manifest.json');const dates=(manifest.outputs||[]).filter(x=>x.path.startsWith('gex/days/')).map(x=>x.path.split('/').pop().replace('.json','')).sort();
      if(!dates.length)throw Error('No GEX daily JSON files found in the manifest.');
      $('snapshot-date').innerHTML=dates.map(d=>`<option value="${d}">${d}</option>`).join('');$('snapshot-date').value=dates.at(-1);await loadDate($('snapshot-date').value);
      $('snapshot-date').addEventListener('change',e=>loadDate(e.target.value).catch(err=>$('load-status').textContent=err.message));
      ['expiry-filter','side-filter','heat-metric','greek-metric'].forEach(id=>$(id).addEventListener('change',render));
      document.querySelectorAll('[data-export]').forEach(btn=>btn.addEventListener('click',()=>downloadCSV(btn.dataset.export,exportRows[btn.dataset.export])));
      if(window.ResizeObserver){const ro=new ResizeObserver(entries=>entries.forEach(entry=>{const el=entry.target;if(el.data&&window.Plotly)Plotly.Plots.resize(el)}));['gex-chart','oi-chart','volume-chart','greeks-chart'].forEach(id=>ro.observe($(id)));}
      window.addEventListener('resize',()=>{['gex-chart','oi-chart','volume-chart','greeks-chart'].forEach(id=>{const el=$(id);if(el.data&&window.Plotly)Plotly.Plots.resize(el)})});
    }catch(e){$('load-status').textContent=`Unable to load Module 4 data: ${e.message}`;}
  }
  init();
})();
