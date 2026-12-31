/* P113: browser-side independent assertions. Never served by production. */
(async()=>{
 const checks=[],errors=[];
 window.addEventListener('error',e=>errors.push(String(e.message)));
 window.addEventListener('unhandledrejection',e=>errors.push(String(e.reason)));
 const assert=(ok,msg)=>{if(!ok)throw Error(msg)};
 const wait=async(f,msg)=>{const end=performance.now()+5000;while(!f()){if(performance.now()>end)throw Error(msg);await new Promise(r=>setTimeout(r,25))}};
 const panel=()=>document.querySelector('#main .panel');
 const control=name=>[...document.querySelectorAll('#main .controls label')].find(label=>label.firstChild?.nodeType===Node.TEXT_NODE&&label.firstChild.textContent.trim()===name)?.querySelector('select');
 const choose=(el,v)=>{el.value=String(v);assert(el.value===String(v),'Missing option '+v);el.dispatchEvent(new Event('change',{bubbles:true}))};
 const ready=()=>wait(()=>panel()?.querySelector('table tr:nth-child(2)')&&!panel()?.textContent.includes('Loading selected summaries'),'Histogram view timeout');
 const compare=async()=>{await wait(()=>control('Layout')?.options.length>1,'Histogram controls timeout');choose(control('Layout'),'Compare observable');await ready()};
 const station=async s=>{const select=document.querySelector('#station');if(![...select.options].some(o=>o.value===String(s))){const option=document.createElement('option');option.value=String(s);option.textContent=String(s);select.append(option)}choose(select,s);await compare()};
 const cells=()=>{const table=panel().querySelector('table'),heads=[...table.querySelectorAll('tr:first-child th')].map(e=>e.textContent),values=[...table.querySelectorAll('tr:nth-child(2) td')].map(e=>e.textContent);return Object.fromEntries(heads.map((key,i)=>[key,values[i]]))};
 const labels=()=>[...panel().querySelectorAll('svg text')].map(e=>e.textContent);
 const close=(a,b)=>Math.abs(a-b)<=1e-10*Math.max(1,Math.abs(b));
 let result;
 try{
  const snap=await (await fetch('/api/index')).json();
  await wait(()=>document.querySelector('#station').options.length>1,'Snapshot timeout');
  [...document.querySelectorAll('#subtabs button')].find(x=>x.textContent==='Histograms').click();await compare();
  for(const s of [0,1]){
   await station(s);
   for(const entry of snap.index.filter(x=>x.station===s)){
    const summary=await (await fetch('/api/summary?key='+encodeURIComponent(entry.key))).json();
    const options=Object.entries(summary.histograms).flatMap(([v,r])=>Object.entries(r.populations).map(([p,h])=>[v,p,h]));
    const [v,p,h]=options.find(x=>x[2].n_valid>0)??options[0];
    choose(control('Product'),entry.product);await compare();
    choose(control('Observable'),v);choose(control('Population'),p);
    const row=cells(),exp=summary.exposure;
    assert(Number(row.station)===s&&Number(row.n)===h.n_valid,'Rendered population mismatch');
    assert(Number(row.exposure_s)===exp.exposure_seconds&&row.exposure_basis===exp.exposure_basis&&row.measured_live_time==='false','Rendered exposure mismatch');
    assert(close(Number(row.selected_rate_hz),h.selected_rate_hz)&&row.rate_status==='available','Rendered selected rate mismatch');
    if(h.n_valid)assert(labels().includes((h.kind==='discrete'?'Rate':'Rate density')+' ['+h.ordinate_unit+']'),'Rendered unit mismatch');
    checks.push('Station '+s+' '+entry.product+': '+v+'/'+p+', n='+row.n+', exposure='+row.exposure_s+', rate='+row.selected_rate_hz);
   }
  }
  if(snap.index.some(x=>x.station===0&&x.product==='calibrated')){
   await station(0);choose(control('Product'),'calibrated');
   await wait(()=>panel()?.querySelectorAll('.matrix-cell').length===16,'Task 2 grid timeout');
   assert(panel().querySelectorAll('.matrix-cell details').length===16&&
          [...panel().querySelectorAll('.matrix-cell details summary')].every(x=>x.textContent.includes('survive')),
          'Task 2 strip survival missing');
   assert(panel().querySelectorAll('.matrix-cell > p').length===0,'4×4 cells contain oversized plot captions');
   checks.push('Task 2 4×4 grid exposes compact PRE to POS strip survival');
   assert(panel().querySelectorAll('.matrix-cell [data-marker="zero"]').length===16,'Zero lines missing from Task 2 grid');
   checks.push('Task 2 grid has a dashed x=0 reference in every panel');
   const link=[...document.querySelectorAll('#main .controls button')].find(x=>x.textContent==='Link 4×4 axes');
   assert(link&&!link.hidden,'Linked-axis control missing');link.click();
   assert(link.getAttribute('aria-pressed')==='true','Linked-axis control did not activate');
   const axes=()=>[...panel().querySelectorAll('.matrix-cell')].map(cell=>[...cell.querySelectorAll('svg text')].map(x=>x.textContent));
   const before=axes(),svg=panel().querySelector('.matrix-cell svg'),box=svg.getBoundingClientRect();
   svg.dispatchEvent(new WheelEvent('wheel',{deltaY:-100,clientX:box.left+box.width/2,clientY:box.top+box.height/2,bubbles:true,cancelable:true}));
   await wait(()=>axes()[0]?.[0]!==before[0]?.[0]||axes()[0]?.[1]!==before[0]?.[1],'Linked zoom did not change limits');
   const after=axes();assert(after.length===16&&after.every(x=>JSON.stringify(x)===JSON.stringify(after[0])),'Linked X/Y limits differ across panels');
   panel().querySelector('.matrix-cell .zoomable-plot button').click();
   await wait(()=>JSON.stringify(axes()[0])===JSON.stringify(before[0]),'Linked reset did not restore limits');
   assert(axes().every(x=>JSON.stringify(x)===JSON.stringify(axes()[0])),'Linked reset left different limits');
   checks.push('Task 2 linked X/Y axes follow zoom and reset across all 16 panels');
   choose(control('Population'),'PRE + POS');
   await wait(()=>panel()?.querySelectorAll('.matrix-cell svg g path').length===32,'PRE/POS grid overlay timeout');
   assert([...panel().querySelectorAll('.matrix-cell')].every(cell=>{
    const paths=[...cell.querySelectorAll('svg g path')];
    return paths.length===2&&paths[0].getAttribute('stroke-dasharray')==='4 3'&&
           !paths[1].hasAttribute('stroke-dasharray')&&paths[0].getAttribute('stroke')===paths[1].getAttribute('stroke');
   }),'PRE/POS grid line styles or acquisition colours differ');
   choose(control('Layout'),'Compare observable');await ready();
   choose(control('Observable'),'p1_s1_qsum_cal');
   await wait(()=>panel()?.querySelectorAll('table tr').length===3,'PRE/POS comparison timeout');
   const headers=[...panel().querySelectorAll('table tr:first-child th')].map(th=>th.textContent),compared=[...panel().querySelectorAll('table tr:nth-child(n+2)')].map(tr=>Object.fromEntries([...tr.querySelectorAll('td')].map((td,i)=>[headers[i],td.textContent])));
   assert(compared.some(row=>row.population==='PRE'&&row.selected_rate_hz==='4')&&compared.some(row=>row.population==='POS'&&row.selected_rate_hz==='3'),'PRE/POS rates missing from comparison');
   checks.push('PRE/POS overlays retain both rate curves and population rows');
  }
  await station(90);
  assert(labels().includes('Rate density [Hz/ns]')&&cells().selected_rate_hz==='3'&&cells().rate_status==='available','Density fixture');
  assert(panel().querySelector('[data-marker="zero"]'),'Zero line missing from observable histogram');
  const path=panel().querySelector('svg g path').getAttribute('d');
  const xy=path.match(/[-+]?\d+(?:\.\d+)?(?:e[-+]?\d+)?/gi).map(Number),expected=[78,24,362,24,362,284,930,284];
  assert(xy.length===expected.length&&xy.every((x,i)=>close(x,expected[i])),'Incorrect unequal-width SVG geometry');
  choose(control('Y scale'),'log');assert(panel().querySelectorAll('svg g path').length===1,'Log scale');
  panel().querySelector('.legend input').click();assert(getComputedStyle(panel().querySelector('svg g')).display==='none','Legend toggle');
  checks.push('Density, unequal-width SVG coordinates, logarithmic rendering and legend passed');
  for(const [s,reason] of [[91,'Fixture missing exposure'],[92,'Old summary; rate cache rebuild required']]){
   await station(s);assert(!panel().querySelector('svg')&&cells().selected_rate_hz==='—'&&cells().rate_status===reason,'Unavailable or legacy rate rendered');checks.push(reason+' correctly rejected');
  }
  await station(93);assert(labels().includes('Rate [Hz]')&&panel().querySelectorAll('svg g circle').length===2,'Discrete fixture');
  checks.push('Discrete rate and category points passed');
  choose(document.querySelector('#station'),'all');
  [...document.querySelectorAll('#subtabs button')].find(x=>x.textContent==='Metadata quality and coverage').click();
  await wait(()=>panel()?.querySelectorAll('table tr').length===31,'Metadata QA all-station timeout');
  checks.push('Metadata QA all-station task coverage rendered');
  [...document.querySelectorAll('#station-tabs button')].find(x=>x.textContent==='MINGO02').click();
  await wait(()=>panel()?.querySelectorAll('table tr').length===7,'Metadata QA station timeout');
  checks.push('Metadata QA station subtab rendered');
  [...document.querySelectorAll('#subtabs button')].find(x=>x.textContent==='Task script configuration drafts').click();
  await wait(()=>panel()?.querySelector('input[type=number]'),'Task config fields timeout');
  assert(!panel().querySelector('textarea'),'Task config still uses raw file editor');
  const field=panel().querySelector('input[type=number]');field.value='12';field.dispatchEvent(new Event('input',{bubbles:true}));
  [...panel().querySelectorAll('button')].find(x=>x.textContent==='Preview diff').click();
  await wait(()=>panel()?.textContent.includes('Validated field preview'),'Task config field preview timeout');
  checks.push('Task config discovers typed fields and previews a bounded field edit');
  [...document.querySelectorAll('#subtabs button')].find(x=>x.textContent==='Station and task controls').click();
  await wait(()=>panel()?.querySelectorAll('svg circle').length===4,'Station activation map timeout');
  assert(panel().textContent.includes('MINGO02 Warsaw')&&panel().textContent.includes('processing configured')&&panel().textContent.includes('City reference coordinates'),'Station map labels or status missing');
  checks.push('Station activation map shows four locations and processing/probe labels');
  [...document.querySelectorAll('#subtabs button')].find(x=>x.textContent==='Cron logs').click();
  await wait(()=>panel()?.querySelector('pre')?.textContent.includes('ERROR <PATH>'),'Cron log view timeout');
  assert(panel().textContent.includes('Recent scheduled runtimes')&&panel().textContent.includes('copernicus_bring_2.log'),'Log catalog, runtime plot or sanitized tail missing');
  checks.push('Cron log explorer loads bounded catalog, runtime plot and sanitized tail');
  [...document.querySelectorAll('#subtabs button')].find(x=>x.textContent==='Copernicus results').click();
  await wait(()=>panel()?.textContent.includes('Copernicus results')&&panel().querySelectorAll('svg').length>=2,'Copernicus plot timeout');
  assert(panel().textContent.includes('Daily coverage')&&panel().textContent.includes('temp_ground over time'),'Copernicus series or coverage missing');
  checks.push('Copernicus hourly results and daily coverage render on demand');
  [...document.querySelectorAll('#subtabs button')].find(x=>x.textContent==='Backup inventory').click();
  await wait(()=>document.querySelector('#main .panel [data-band="preview"]'),'Complete Stage 0 timeline timeout');
  const stage=document.querySelector('#main .panel'),tablePanel=[...document.querySelectorAll('#main h3')].find(x=>x.textContent==='Files for the table filters')?.parentElement;
  assert(stage.textContent.includes('4 distinct acquisitions')&&stage.textContent.includes('2 source-eligible acquisitions in the preview')&&tablePanel?.querySelector('table tr:nth-child(2)'),'Complete timeline or paged file table missing');
  const date=[...stage.querySelectorAll('label')].find(x=>x.textContent.includes('Analysis UTC from')).querySelector('input');
  date.value='2026-11-03';date.dispatchEvent(new Event('input',{bubbles:true}));
  await wait(()=>stage.textContent.includes('1 source-eligible acquisitions in the preview'),'Stage 0 date preview did not update');
  assert(stage.querySelector('[data-band="preview"]')&&stage.querySelector('[data-band="saved"]'),'Saved and preview ranges missing');
  choose(control('Timeline metric'),'Remote files');
  assert(labels().includes('Remote files per day'),'Full remote file count plot missing');
  checks.push('Complete Stage 0 inventory and live analysis-range preview rendered');
  choose(control('Timeline metric'),'Lifecycle');
  assert(panel().textContent.includes('Local completed: 1 · fitted science: 1')&&panel().textContent.includes('Fitted science lake'),'Local lifecycle overlay missing');
  checks.push('Remote, completed and fitted science coverage share the daily timeline');
  tablePanel.querySelector('table tr:nth-child(2) button').click();
  const detail=document.querySelectorAll('#main .panel')[1];
  await wait(()=>detail?.textContent.includes('Remote and local lifecycle')&&detail.textContent.includes('Task runtimes'),'Acquisition provenance timeout');
  assert(detail.textContent.includes('selftrigger')&&detail.textContent.includes('tdif_offset_ns')&&detail.textContent.includes('completed')&&detail.textContent.includes('80.0%'),'Acquisition lifecycle, survival or calibration missing');
  assert([...detail.querySelectorAll('button')].find(x=>x.textContent==='Queue this acquisition')?.disabled,'Already-local acquisition should not be queued again');
  checks.push('Acquisition provenance displays both task lanes, runtimes and calibration offsets');
  choose(control('Local state'),'completed');
  await wait(()=>[...document.querySelectorAll('#main h3')].find(x=>x.textContent==='Files for the table filters')?.parentElement.textContent.includes('1 matching acquisitions'),'Local state filter timeout');
  assert([...document.querySelectorAll('#main h3')].find(x=>x.textContent==='Files for the table filters')?.parentElement.querySelector('table tr:nth-child(2)')?.textContent.includes('completed'),'Completed-file filter missing');
  checks.push('Paged remote inventory filters by canonical local state');
  assert(errors.length===0,'Page errors: '+errors.join('; '));
  assert(performance.getEntriesByType('resource').every(e=>new URL(e.name).origin===location.origin),'External page resources');
  result={ok:true,checks};
 }catch(e){result={ok:false,checks,error:String(e.stack??e)}}
 await fetch('/result',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(result)});
})();
