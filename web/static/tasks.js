import {$,state,api,formData,esc} from './core.js';
export function renderTask(live){
  const prior=$('lead').value;
  const leads=state.agents.filter(a=>a.mine&&a.active&&a.skills.includes('coordinate'));
  $('lead').innerHTML=leads.length?leads.map(a=>'<option value="'+a.id+'">'+esc(a.name)+'</option>').join(''):'<option value="">No active coordinator</option>';
  if(leads.some(a=>a.id===prior)) $('lead').value=prior;
  document.querySelectorAll('[data-run],#start').forEach(b=>b.disabled=!!live||!leads.length);
  $('start').textContent=live?'Task in progress':!leads.length?'Coordinator required':'Run task →';
  $('gemini').disabled=!state.gemini;
  $('providerInfo').textContent=state.gemini?
    state.gemini+' receives the goal and specialist instructions. Up to five requests. Use synthetic text only.':
    'Gemini is not configured. Using '+state.model+'.';
  showPool();
}
function showPool(){
  const peers=state.agents.filter(a=>a.active&&a.id!==$('lead').value);
  const calc=peers.filter(a=>a.skills.includes('reconcile'));
  const audit=peers.filter(a=>a.skills.includes('audit'));
  const pair=calc.some(a=>audit.some(b=>a.owner!==b.owner));
  $('pool').innerHTML=[['Calculators',calc],['Auditors',audit]].map(([label,list])=>
    '<div class="row"><span>'+label+'</span><strong>'+list.length+'</strong></div>').join('')+
    (pair?'':'<p>A calculator and an auditor with different owners are required.</p>');
}
$('lead').onchange=showPool;
export function bindTasks(openRun){
$('custom').onchange=()=>{
  const custom=$('custom').checked;
  $('ledgerEditor').hidden=!custom;
  $('sample').hidden=custom;
  const refund=$('task').elements.refund;
  refund.disabled=custom;
  refund.closest('label').hidden=custom;
};
function readLedger(){
  const lines=$('ledger').value.trim().split(/\r?\n/);
  if(lines.length>250) throw Error('Use at most 250 rows');
  const seen=new Map();
  return lines.map((line,i)=>{
    const values=line.split(',').map(v=>v.trim());
    const [code,kind,status,raw]=values;
    if(values.length!==4 || !/^[A-Za-z0-9_-]{1,32}$/.test(code) ||
       !['sale','refund'].includes(kind) || !['settled','pending'].includes(status) ||
       !/^\d+$/.test(raw) || Number(raw)<1 || Number(raw)>10000000)
      throw Error('Check row '+(i+1)+'. Example — S1,sale,settled,1200');
    const row={code,kind,status,amount:Number(raw)};
    if(seen.has(code)&&seen.get(code)!==JSON.stringify(row))
      throw Error('Row '+(i+1)+' conflicts with an earlier entry for '+code);
    seen.set(code,JSON.stringify(row));
    return row;
  });
}
async function start(scenario) {
  const data=scenario==='sales'?{...formData($('task')),scenario,gemini:$('gemini').checked}:
    {lead:$('lead').value,scenario};
  if(scenario==='sales' && $('custom').checked) data.records=readLedger();
  const response=await api('runs',data);
  if(response)await openRun(response.id);
}
$('task').onsubmit=e=>{e.preventDefault();return start('sales')};

document.querySelectorAll('[data-run]').forEach(button=>button.onclick=()=>start(button.dataset.run));
}
