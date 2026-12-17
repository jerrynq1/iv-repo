(() => {
  const $ = id => document.getElementById(id);
  const fmt = (v, d=0) => v == null || !Number.isFinite(Number(v)) ? '—' : Number(v).toLocaleString('en-US',{maximumFractionDigits:d});
  const esc = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  let manifest, current = {};
  const base='assets/data/exposure/';
  async function get(path){const r=await fetch(base+path);if(!r.ok)throw Error(`HTTP ${r.status}: ${path}`);return r.json()}
  function selected(rows){const expiry=$('expiry-filter').value;return expiry==='ALL'?rows:rows.filter(x=>x.expiration===expiry)}
  function metricCard(label,value){return `<div class="metric"><span>${label}</span><strong>${value}</strong></div>`}
  function chartBars(target, rows, fields, key, spot, compact=false){
    const data=rows.filter(x=>Number.isFinite(Number(x[key]))).slice();if(!data.length){$(target).innerHTML='<div class="empty-state">No eligible observations for this selection.</div>';return}
    const W=900,H=compact?255:300,L=48,R=15,T=14,B=34,iw=W-L-R,ih=H-T-B;const max=Math.max(1,...data.flatMap(x=>fields.map(f=>Number(x[f]||0))));const step=iw/data.length,bw=Math.max(2,step/(fields.length+1));
    let svg=`<svg viewBox="0 0 ${W} ${H}" role="img"><line x1="${L}" y1="${T+ih}" x2="${W-R}" y2="${T+ih}" class="chart-grid"/>`;
    for(let j=0;j<4;j++){let y=T+ih-j*ih/3;svg+=`<line x1="${L}" y1="${y}" x2="${W-R}" y2="${y}" class="chart-grid"/><text x="${L-8}" y="${y+4}" text-anchor="end" class="chart-label">${fmt(max*j/3,0)}</text>`}
    data.forEach((x,i)=>fields.forEach((f,k)=>{let v=Number(x[f]||0),h=v/max*ih,xp=L+i*step+(step-fields.length*bw)/2+k*bw,yp=T+ih-h;svg+=`<rect x="${xp}" y="${yp}" width="${Math.max(1,bw-1)}" height="${Math.max(0,h)}" rx="1" fill="${k?'#e2a65b':'#55a7e8'}"><title>${esc(x[key])} · ${f}: ${fmt(v,2)}</title></rect>`}));
    const stride=Math.max(1,Math.ceil(data.length/18));data.forEach((x,i)=>{if(i%stride===0)svg+=`<text x="${L+i*step+step/2}" y="${H-9}" text-anchor="middle" class="chart-label">${esc(String(x[key]).replace(/^20\d\d-/,'').replace(/\.0$/,''))}</text>`});svg+='</svg>';
    $(target).innerHTML=svg+`<div class="chart-legend">${fields.map((f,i)=>`<span><i class="legend-dot" style="background:${i?'#e2a65b':'#55a7e8'}"></i>${f.replaceAll('_',' ')}</span>`).join('')}</div>`;
  }
  function heatmap(rows,metric,side){
    if(side==='C') metric=({unsigned_total_gex_1pct_usd:'call_gex_1pct_usd',total_oi:'call_oi',total_volume:'call_volume'})[metric]||metric;
    if(side==='P') metric=({unsigned_total_gex_1pct_usd:'put_gex_1pct_usd',total_oi:'put_oi',total_volume:'put_volume'})[metric]||metric;
    const expiries=[...new Set(rows.map(x=>x.expiration))].sort(),strikes=[...new Set(rows.map(x=>Number(x.strike)))].sort((a,b)=>a-b);$('heatmap-meta').textContent=`${strikes.length} strikes · ${expiries.length} expirations`;
    if(!rows.length){$('heatmap').innerHTML='<div class="empty-state">No cross-tab data available. Rebuild Module 4 outputs with the updated Python pipeline.</div>';return}
    const lookup=new Map(rows.map(x=>[`${x.strike}|${x.expiration}`,x]));const vals=rows.map(x=>Number(x[metric])).filter(Number.isFinite);const max=Math.max(1,...vals.map(Math.abs));
    let html='<table class="heatmap"><thead><tr><th>Strike</th>'+expiries.map(e=>`<th>${esc(e)}</th>`).join('')+'</tr></thead><tbody>';
    for(const strike of strikes){html+=`<tr><td>${fmt(strike,2)}</td>`;for(const exp of expiries){const cell=lookup.get(`${strike}|${exp}`);if(!cell||cell[metric]==null){html+='<td title="Missing combination" style="background:#172235;color:#62748c">·</td>';continue}const v=Number(cell[metric]),a=Math.min(.88,.12+.76*Math.abs(v)/max);const bg=v>=0?`rgba(48,151,124,${a})`:`rgba(192,91,79,${a})`;html+=`<td style="background:${bg}" title="Strike ${strike} · ${exp} · ${metric}: ${fmt(v,2)}">${fmt(v,metric==='mean_gamma'?5:0)}</td>`}html+='</tr>'}html+='</tbody></table>';$('heatmap').innerHTML=html;
  }
  function render(){const g=current.gex,o=current.oi_volume,gr=current.greeks;if(!g||!o||!gr)return;const exp=$('expiry-filter').value,side=$('side-filter').value;
    const gRows=selected(g.by_strike);const oRows=selected(o.by_strike);const grRows=selected(gr.by_strike);
    const greekCells=selected(g.by_strike_expiration||[]);
    const greekKey=$('greek-metric').value;
    const greekByStrike=new Map();for(const c of greekCells){const a=greekByStrike.get(c.strike)||{sum:0,n:0};if(c[greekKey]!=null&&c.greek_count){a.sum+=Number(c[greekKey])*Number(c.greek_count);a.n+=Number(c.greek_count)}greekByStrike.set(c.strike,a)}
    const greekProfile=exp==='ALL'?grRows:grRows.map(r=>({strike:r.strike,[greekKey]:greekByStrike.get(r.strike)?.n?greekByStrike.get(r.strike).sum/greekByStrike.get(r.strike).n:null}));
    const gFields=side==='C'?['call_gex_1pct_usd']:side==='P'?['put_gex_1pct_usd']:['call_gex_1pct_usd','put_gex_1pct_usd'];
    const oiFields=side==='C'?['call_oi']:side==='P'?['put_oi']:['call_oi','put_oi'];const volFields=side==='C'?['call_volume']:side==='P'?['put_volume']:['call_volume','put_volume'];
    // by-strike data is not expiration-filtered; cross-tab cells provide exact filtered strike aggregation.
    const cells=selected(g.by_strike_expiration||[]);const aggregate=(field)=>{const m=new Map();for(const c of cells){m.set(c.strike,(m.get(c.strike)||0)+Number(c[field]||0))}return [...m].map(([strike,v])=>({strike,[field]:v})).sort((a,b)=>a.strike-b.strike)};
    const gProfile=exp==='ALL'?gRows:gRows.map(r=>({strike:r.strike,call_gex_1pct_usd:aggregate('call_gex_1pct_usd').find(x=>x.strike===r.strike)?.call_gex_1pct_usd||0,put_gex_1pct_usd:aggregate('put_gex_1pct_usd').find(x=>x.strike===r.strike)?.put_gex_1pct_usd||0}));
    const oProfile=exp==='ALL'?oRows:oRows.map(r=>({strike:r.strike,call_oi:aggregate('call_oi').find(x=>x.strike===r.strike)?.call_oi||0,put_oi:aggregate('put_oi').find(x=>x.strike===r.strike)?.put_oi||0,call_volume:aggregate('call_volume').find(x=>x.strike===r.strike)?.call_volume||0,put_volume:aggregate('put_volume').find(x=>x.strike===r.strike)?.put_volume||0}));
    chartBars('gex-chart',gProfile,gFields,'strike',g.spot_close);chartBars('oi-chart',oProfile,oiFields,'strike',null,true);chartBars('volume-chart',oProfile,volFields,'strike',null,true);chartBars('greeks-chart',greekProfile,[$('greek-metric').value],'strike',null);
    const hmMetric=$('heat-metric').value;heatmap(selected(g.by_strike_expiration||[]),hmMetric,side);
    const s=o.summary,gs=g.summary;$('summary-metrics').innerHTML=metricCard('QQQ close',fmt(g.spot_close,2))+metricCard('Total Call OI',fmt(s.call_oi))+metricCard('Total Put OI',fmt(s.put_oi))+metricCard('Unsigned GEX · 1% move',`$${fmt(gs.unsigned_total_gex_1pct_usd/1e6,2)}M`);
    $('model-notes').textContent=`Snapshot ${g.snapshot_date} · BSM ACT/365 · IV decimal assumption · r=${gr.model_inputs.risk_free_rate_annual} · q=${gr.model_inputs.dividend_yield_annual} · multiplier ${gr.model_inputs.contract_multiplier}.`;
  }
  async function loadDate(date){$('load-status').textContent=`Loading ${date}…`;const [gex,oi,greeks]=await Promise.all([get(`gex/days/${date}.json`),get(`oi_volume/days/${date}.json`),get(`greeks/days/${date}.json`)]);current={gex,oi_volume:oi,greeks};const exps=[...new Set((gex.by_expiration||[]).map(x=>x.expiration))].sort();const old=$('expiry-filter').value;$('expiry-filter').innerHTML='<option value="ALL">All expirations</option>'+exps.map(x=>`<option value="${x}">${x}</option>`).join('');if(exps.includes(old))$('expiry-filter').value=old;render();$('load-status').textContent=`Loaded ${date} · ${fmt(gex.summary.contract_count)} contracts · ${fmt(greeks.summary.calculated_count)} Greeks calculated`}
  async function init(){try{manifest=await get('manifest.json');const dates=(manifest.outputs||[]).filter(x=>x.path.startsWith('gex/days/')).map(x=>x.path.split('/').pop().replace('.json','')).sort();$('snapshot-date').innerHTML=dates.map(d=>`<option value="${d}">${d}</option>`).join('');$('snapshot-date').value=dates.at(-1);await loadDate($('snapshot-date').value);$('snapshot-date').addEventListener('change',e=>loadDate(e.target.value).catch(err=>$('load-status').textContent=err.message));['expiry-filter','side-filter','heat-metric','greek-metric'].forEach(id=>$(id).addEventListener('change',render));}catch(e){$('load-status').textContent=`Unable to load Module 4 data: ${e.message}`;}}
  init();
})();
