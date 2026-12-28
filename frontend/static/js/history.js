import {renderCollaboration} from './collaboration.js';
import {$,esc,state,current} from './core.js';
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
  $('clarify').hidden=current?.state!=='waiting';
  const failure=current?.state==='failed'?current.events.at(-1)?.detail:'';
  $('runProblem').hidden=!failure;
  $('runProblem').textContent=failure||'';
  const plan=current?.events.find(event=>event.title.startsWith('Plan · '));
  $('runPlan').hidden=!plan;
  if($('runPlan').dataset.run!==current?.id){
    $('runPlan').open=false;
    $('runPlan').dataset.run=current?.id||'';
  }
  $('runPlan').querySelector('ol').innerHTML=plan?plan.detail.split(' → ').map(step=>'<li>'+esc(step)+'</li>').join(''):'';
  renderCollaboration(current);
  $('status').hidden=!current;
  $('status').className='chip '+(current?.state||'');
  $('status').textContent=current?.state||'Idle';
  const result=current?.report;
  $('result').innerHTML=result?(result.net!==undefined?'<small>Verified net sales</small><strong>₹'+result.net.toLocaleString('en-IN')+'</strong>':'')+esc(result.summary):'';
  if(result?.breakdown){
    const refunds=Object.entries(result.breakdown.refunds);
    $('result').innerHTML+='<details><summary>Settled refunds · '+refunds.length+'</summary>'+
      refunds.map(([id,amount])=>'<p>'+esc(id)+' · ₹'+esc(amount)+'</p>').join('')+'</details>';
  }
  if(result?.pending){
    const pending=Object.entries(result.pending);
    $('result').innerHTML+='<details><summary>Pending entries · '+pending.length+'</summary>'+
      pending.map(([id,amount])=>'<p>'+esc(id)+' · ₹'+esc(amount)+'</p>').join('')+'</details>';
  }
  if(result?.previous){
    $('result').innerHTML+='<p>Reported sales · ₹'+esc(result.previous.reported)+' previously → ₹'+esc(current.reported)+' now</p>';
  }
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
