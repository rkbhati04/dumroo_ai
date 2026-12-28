import {$,esc,state,current,clock} from './core.js';
const names={sales:'Sales reconciliation',impersonation:'Impersonation',reviews:'Fake reviews','bad-work':'Bad work'};
export function runRows(runs,empty){
  if(!runs.length)return '<p class="empty">'+empty+'</p>';
  return runs.map(r=>'<button class="runRow '+(current?.id===r.id?'selected':'')+'" data-open="'+r.id+'">'+
    '<span><b>'+esc(names[r.scenario])+'</b><small>'+esc(new Date(r.created*1000).toLocaleString([],{
      month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'}))+' · '+r.id.slice(0,8)+'</small></span>'+
    '<span class="chip '+r.state+'">'+r.state+'</span></button>').join('');
}
export function renderHistory(){
  $('history').innerHTML=runRows(state.runs,'No runs yet.');
  const lab=state.runs.filter(r=>r.scenario!=='sales').slice(0,5);
  $('labHistory').hidden=!lab.length;
  $('labHistory').innerHTML='<h2>Recent checks</h2>'+runRows(lab,'');
  $('runName').textContent=names[current?.scenario]||'No task selected';
  $('runGoal').textContent=current?(current.scenario==='sales'?current.goal:'Isolated security check'):'Run a task to see its results here.';
  $('team').innerHTML=current?.jobs.map(j=>'<div class="row"><b>'+esc(j.name)+'</b><span>'+(j.skill==='audit'?'Auditor':'Calculator')+
    '</span><span class="chip '+j.state+'">'+esc(j.state)+'</span></div>').join('')||'';
  $('status').hidden=$('activityLabel').hidden=!current;
  $('status').className='chip '+(current?.state||'');
  $('status').textContent=current?.state||'Idle';
  const feed=$('feed');
  const expanded=new Set([...feed.querySelectorAll('details[open]')].map(el=>el.firstChild.textContent));
  const sameRun=feed.dataset.run===current?.id;
  feed.dataset.run=current?.id||'';
  feed.innerHTML=current?[...current.events].reverse().map(e=>'<details class="entry '+e.kind+'"><summary><time>'+clock(e.at)+'</time>'+esc(e.title)+'</summary><p>'+esc(e.detail)+'</p></details>').join(''):
    '';
  if(sameRun)for(const item of feed.querySelectorAll('details')){
    item.open=expanded.has(item.firstChild.textContent);
  }
  if(current&&['failed','cancelled'].includes(current.state)&&feed.firstElementChild)feed.firstElementChild.open=true;
  const result=current?.report;
  $('result').innerHTML=result?(result.net!==undefined?'<small>Verified net sales</small><strong>₹'+result.net.toLocaleString('en-IN')+'</strong>':'')+esc(result.summary):'';
  if(result?.details) {
    const skipped=new Map(result.details.skipped);
    const rows=current.records.map(([id,kind,status,amount],index)=>{
      const value=skipped.get(index) || '₹'+result.details.items[id].toLocaleString('en-IN');
      return '<tr><td>'+esc(id)+'</td><td>'+esc(kind)+'</td><td>'+esc(value)+'</td></tr>';
    });
    $('result').innerHTML+='<details><summary>View calculation · '+rows.length+' rows</summary>'+
      '<table><thead><tr><th>ID</th><th>Type</th><th>Net effect</th></tr></thead><tbody>'+rows.join('')+'</tbody></table></details>';
  }
  $('evidence').hidden=!current;
  if(current) {
    const evidence={report:result,goal:current.goal,reported:current.reported,ledger:current.records,assignments:current.jobs.map(j=>({
      name:j.name,skill:j.skill,state:j.state,assignment:j.id,inputVersion:j.version,evidence:JSON.parse(j.evidence)
    }))};
    const open=$('evidence').querySelector('details')?.open;
    $('evidence').innerHTML='<details '+(open?'open':'')+'><summary>Inspect run evidence · '+current.id.slice(0,8)+'</summary><pre>'+esc(JSON.stringify(evidence,null,2))+'</pre></details>';
  }

}
