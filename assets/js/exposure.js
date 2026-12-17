(() => {
  const $ = id => document.getElementById(id);
  const fmt = (v, d=0) => v == null || !Number.isFinite(Number(v)) ? '—' : Number(v).toLocaleString('en-US',{maximumFractionDigits:d});
  const esc = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  let manifest, current = {}, exportRows = {};
  const base='assets/data/exposure/';
  const COLORS={call:'#55a7e8',put:'#e2a65b',green:'#36b37e',red:'#d66b70',text:'#d7e2f0',muted:'#8fa1ba',grid:'#24344a',paper:'#0b1422'};
  const plotConfig={responsive:true,displaylogo:false,displayModeBar:'hover',scrollZoom:true,modeBarButtonsToRemove:['lasso2d','select2d'],toImageButtonOptions:{format:'png',filename:'qqq-module4-chart',height:900,width:1600,scale:2}};
  const plotLayout=(title,yTitle)=>({
    autosize:true,paper_bgcolor:'rgba(0,0,0,0)',plot_bgcolor:'rgba(0,0,0,0)',
    margin:{l:72,r:24,t:24,b:58},font:{family:'Inter,Arial,sans-serif',color:COLORS.text,size:11},
    title:title?{text:title,font:{size:13,color:COLORS.text},x:0.01,xanchor:'left'}:undefined,
    xaxis:{title:{text:'Strike',font:{color:COLORS.muted}},gridcolor:COLORS.grid,zerolinecolor:COLORS.grid,tickfont:{color:COLORS.muted},automargin:true},
    yaxis:{title:{text:yTitle,font:{color:COLORS.muted}},gridcolor:COLORS.grid,zerolinecolor:COLORS.grid,tickfont:{color:COLORS.muted},automargin:true,exponentformat:'SI'},
    legend:{orientation:'h',y:1.12,x:0,font:{color:COLORS.muted}},hovermode:'x unified',
    hoverlabel:{bgcolor:'#111d2e',bordercolor:'#344862',font:{color:'#edf4ff',size:12}}
  });
  async function get(path){const r=await fetch(base+path);if(!r.ok)throw Error(`HTTP ${r.status}: ${path}`);return r.json()}
  function selected(rows){const expiry=$('expiry-filter').value;return expiry==='ALL'?rows:rows.filter(x=>x.expiration===expiry)}
  function metricCard(label,value){return `<div class="metric"><span>${label}</span><strong>${value}</strong></div>`}
  function downloadCSV(name,rows){
    if(!rows||!rows.length)return;
    const keys=[...new Set(rows.flatMap(r=>Object.keys(r)))];
    const quote=v=>{if(v==null)return '';const s=String(v);return /[",\n]/.test(s)?`"${s.replaceAll('"','""')}"`:s};
    const csv=[keys.map(quote).join(','),...rows.map(r=>keys.map(k=>quote(r[k])).join(','))].join('\r\n');
    const blob=new Blob([csv],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');
    a.href=url;a.download=`qqq-module4-${name}-${$('snapshot-date').value}.csv`;document.body.appendChild(a);a.click();a.remove();URL.revokeObjectURL(url);
  }
  function emptyPlot(target,message){const el=$(target);if(window.Plotly&&el.data)Plotly.purge(el);el.innerHTML=`<div class="empty-state">${esc(message)}</div>`}
  function plotBars(target,rows,fields,key,yTitle,compact=false){
    const data=rows.filter(x=>x[key]!=null && fields.some(f=>x[f]!=null && Number.isFinite(Number(x[f])))).slice().sort((a,b)=>Number(a[key])-Number(b[key]));
    if(!data.length){emptyPlot(target,'No eligible observations for this selection.');return}
    const palette=fields.length===1?[COLORS.call]:[COLORS.call,COLORS.put];
    const traces=fields.map((field,i)=>({type:'bar',name:field.replaceAll('_',' ').replace(/\b(call|put)\b/i,m=>m[0].toUpperCase()+m.slice(1)),x:data.map(x=>x[key]),y:data.map(x=>x[field]==null?null:Number(x[field])),marker:{color:palette[i]},customdata:data.map(x=>[x.contract_count??null,x.expiration??'All expirations']),hovertemplate:`Strike %{x}<br>${field.replaceAll('_',' ')}: %{y:,.5g}<br>Contracts: %{customdata[0]}<br>Expiry: %{customdata[1]}<extra></extra>`}));
    const layout=plotLayout('',yTitle);layout.barmode='group';layout.bargap=compact?.12:.18;layout.margin={l:compact?62:72,r:18,t:20,b:52};layout.height=compact?285:350;layout.xaxis.tickformat=',.2f';layout.uirevision=`${target}-${$('snapshot-date').value}-${$('expiry-filter').value}`;
    Plotly.react($(target),traces,layout,plotConfig);
  }
  // Heatmap intentionally uses the previously proven HTML table renderer.
  // Plotly remains the renderer for GEX/OI/Volume/Greeks profiles.
  function heatmap(rows,metric,side){
    if(side==='C') metric=({'unsigned_total_gex_1pct_usd':'call_gex_1pct_usd','total_oi':'call_oi','total_volume':'call_volume'})[metric]||metric;
    if(side==='P') metric=({'unsigned_total_gex_1pct_usd':'put_gex_1pct_usd','total_oi':'put_oi','total_volume':'put_volume'})[metric]||metric;
    const expiries=[...new Set(rows.map(x=>x.expiration))].sort();
    const strikes=[...new Set(rows.map(x=>Number(x.strike)))].sort((a,b)=>a-b);
    $('heatmap-meta').textContent=`${strikes.length} strikes · ${expiries.length} expirations · ${metric.replaceAll('_',' ')}`;
    if(!rows.length){$('heatmap').innerHTML='<div class="empty-state">No cross-tab data available for this selection.</div>';exportRows.heatmap=[];return}
    const lookup=new Map(rows.map(x=>[`${Number(x.strike)}|${x.expiration}`,x]));
    const values=rows.map(x=>x[metric]).filter(v=>v!=null&&Number.isFinite(Number(v))).map(Number);
    if(!values.length){$('heatmap').innerHTML='<div class="empty-state">No valid values for this heatmap metric.</div>';exportRows.heatmap=[];return}
    const max=Math.max(...values.map(Math.abs),1e-12);
    let html='<table class="heatmap"><thead><tr><th>Strike</th>'+expiries.map(e=>`<th>${esc(e)}</th>`).join('')+'</tr></thead><tbody>';
    for(const strike of strikes){
      html+=`<tr><td>${fmt(strike,2)}</td>`;
      for(const exp of expiries){
        const cell=lookup.get(`${strike}|${exp}`),v=cell?.[metric];
        if(!cell||v==null||!Number.isFinite(Number(v))){html+='<td title="Missing combination" class="heatmap-missing">·</td>';continue}
        const n=Number(v),alpha=Math.min(.88,.12+.76*Math.sqrt(Math.abs(n)/max));
        const bg=n>=0?`rgba(48,151,124,${alpha})`:`rgba(192,91,79,${alpha})`;
        html+=`<td style="background:${bg}" title="Strike ${strike} · ${esc(exp)} · ${esc(metric)}: ${fmt(n,6)}">${fmt(n,metric.includes('gex')?0:metric.includes('gamma')?5:2)}</td>`;
      }
      html+='</tr>';
    }
    html+='</tbody></table>';$('heatmap').innerHTML=html;
    exportRows.heatmap=strikes.flatMap(strike=>expiries.map(exp=>{const c=lookup.get(`${strike}|${exp}`),v=c?.[metric];return {strike,expiration:exp,metric,value:v??null,missing:!c||v==null}}));
  }
  function render(){
    exportRows={gex:[],oi:[],volume:[],greeks:[],heatmap:[]};
    const g=current.gex,o=current.oi_volume,gr=current.greeks;if(!g||!o||!gr)return;
    const exp=$('expiry-filter').value,side=$('side-filter').value;
    // by_strike datasets are already aggregated across expirations and have no expiration field.
    // Always start from the complete strike universe; apply expiry through the cross-tab below.
    const gRows=g.by_strike||[],oRows=o.by_strike||[],grRows=gr.by_strike||[];
    const greekCells=selected(g.by_strike_expiration||[]),greekKey=$('greek-metric').value;
    const greekByStrike=new Map();for(const c of greekCells){const a=greekByStrike.get(c.strike)||{sum:0,n:0};if(c[greekKey]!=null&&c.greek_count){a.sum+=Number(c[greekKey])*Number(c.greek_count);a.n+=Number(c.greek_count)}greekByStrike.set(c.strike,a)}
    const greekProfile=exp==='ALL'?grRows:grRows.map(r=>({strike:r.strike,[greekKey]:greekByStrike.get(r.strike)?.n?greekByStrike.get(r.strike).sum/greekByStrike.get(r.strike).n:null}));
    const gFields=side==='C'?['call_gex_1pct_usd']:side==='P'?['put_gex_1pct_usd']:['call_gex_1pct_usd','put_gex_1pct_usd'];
    const oiFields=side==='C'?['call_oi']:side==='P'?['put_oi']:['call_oi','put_oi'];
    const volFields=side==='C'?['call_volume']:side==='P'?['put_volume']:['call_volume','put_volume'];
    const cells=selected(g.by_strike_expiration||[]);
    const aggregate=field=>{const m=new Map();for(const c of cells){if(c[field]!=null)m.set(c.strike,(m.get(c.strike)||0)+Number(c[field]))}return m};
    const callG=aggregate('call_gex_1pct_usd'),putG=aggregate('put_gex_1pct_usd'),callOI=aggregate('call_oi'),putOI=aggregate('put_oi'),callV=aggregate('call_volume'),putV=aggregate('put_volume');
    const reaggregate=(baseRows,fields,maps)=>exp==='ALL'?baseRows:baseRows.map(r=>{const out={strike:r.strike};fields.forEach((f,i)=>{const v=maps[i].get(r.strike);out[f]=v===undefined?null:v});return out});
    const gProfile=reaggregate(gRows,gFields,gFields.map(f=>f.startsWith('call')?callG:putG));
    const oFields=[...new Set([...oiFields,...volFields])];const oMaps={call_oi:callOI,put_oi:putOI,call_volume:callV,put_volume:putV};const oProfile=exp==='ALL'?oRows:oRows.map(r=>{const out={strike:r.strike};oFields.forEach(f=>{const v=oMaps[f].get(r.strike);out[f]=v===undefined?null:v});return out});
    exportRows.gex=gProfile.filter(r=>gFields.some(f=>r[f]!=null&&Number.isFinite(Number(r[f])))).map(r=>({strike:r.strike,...Object.fromEntries(gFields.map(f=>[f,r[f]]))}));
    exportRows.oi=oProfile.filter(r=>oiFields.some(f=>r[f]!=null&&Number.isFinite(Number(r[f])))).map(r=>({strike:r.strike,...Object.fromEntries(oiFields.map(f=>[f,r[f]]))}));
    exportRows.volume=oProfile.filter(r=>volFields.some(f=>r[f]!=null&&Number.isFinite(Number(r[f])))).map(r=>({strike:r.strike,...Object.fromEntries(volFields.map(f=>[f,r[f]]))}));
    exportRows.greeks=greekProfile.filter(r=>r[greekKey]!=null&&Number.isFinite(Number(r[greekKey]))).map(r=>({strike:r.strike,[greekKey]:r[greekKey]}));
    plotBars('gex-chart',gProfile,gFields,'strike','USD exposure / 1% QQQ move');
    plotBars('oi-chart',oProfile,oiFields,'strike','Open Interest',true);
    plotBars('volume-chart',oProfile,volFields,'strike','Daily contracts traded',true);
    plotBars('greeks-chart',greekProfile,[greekKey],'strike',greekKey.replaceAll('_',' '));
    heatmap(cells,$('heat-metric').value,side);
    const s=o.summary,gs=g.summary;
    $('summary-metrics').innerHTML=metricCard('QQQ close',fmt(g.spot_close,2))+metricCard('Total Call OI',fmt(s.call_oi))+metricCard('Total Put OI',fmt(s.put_oi))+metricCard('Unsigned GEX · 1% move',`$${fmt(gs.unsigned_total_gex_1pct_usd/1e6,2)}M`);
    document.querySelectorAll('[data-export]').forEach(btn=>{const rows=exportRows[btn.dataset.export]||[];btn.disabled=!rows.length;btn.title=rows.length?'Export current filtered data':'No data available for the current filters';});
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
    }catch(e){$('load-status').textContent=`Unable to load Module 4 data: ${e.message}`;}
  }
  init();
})();
