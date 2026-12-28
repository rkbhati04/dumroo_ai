'use strict';
const $ = id => document.getElementById(id);
const esc = value => String(value).replace(/[&<>"']/g, c => ({
  '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
}[c]));
const formData = form => Object.fromEntries(new FormData(form));
const clock = seconds => new Date(seconds*1000).toLocaleTimeString();
let state, current, tab='network', selected='', privateId, timer, generation=0;
function showError(error) {
  const box=$('error');
  (document.querySelector('dialog[open]') || document.body).append(box);
  box.textContent=error.message;
  box.hidden=false;
  clearTimeout(timer);
  timer=setTimeout(()=>box.hidden=true,4500);
}
window.addEventListener('unhandledrejection',e=>showError(e.reason));
async function api(path, body) {
  const response=await fetch('/api/'+path,body===undefined?{}:{
    method:'POST',headers:{'content-type':'application/json','x-mesh':'1'},body:JSON.stringify(body)
  });
  if(response.status===401) {
    $('app').hidden=$('nav').hidden=$('account').hidden=true;
    $('welcome').hidden=false;
    state=null;
    return null;
  }
  const data=await response.json();
  if(!response.ok) throw Error(typeof data.detail==='string'?data.detail:'Check the form values');
  return data;
}
function change(view) {
  tab=view;
  for(const t of ['network','agents','lab']) $(t).hidden=t!==tab;
  $('workspace').hidden=tab==='agents';
  $('task').hidden=tab!=='network';
  $('title').textContent={network:'Network overview',agents:'Agent directory',lab:'Attack lab'}[tab];
  document.querySelectorAll('[data-tab]').forEach(b=>b.classList.toggle('chosen',b.dataset.tab===tab));
  if(state) render();
}
function draw() {
  const lead=state.agents.find(a=>a.id===(current?.lead||$('lead').value));
  const jobs=current?.jobs||[];
  const peers=current && current.scenario!=='sales'?[]:state.agents.filter(a=>a.id!==lead?.id && a.active && a.skills.some(s=>s!=='coordinate'));
  const participants=jobs.map(j=>state.agents.find(a=>a.id===j.agent)||{id:j.agent,name:j.name,skill:j.skill,active:true});
  const unique=[...new Map([...participants,...peers].map(a=>[a.id,a])).values()].slice(0,6);
  const colors={pass:'#a4f4cc',fail:'#ff9284',open:'#f6cd88'};
  function node(a,x,y,color){
    const short=a.name.length>14?a.name.slice(0,12)+'…':a.name;
    return '<g transform="translate('+x+' '+y+')" opacity="'+(a.active?1:.45)+'"><title>'+esc(a.name)+'</title>'+
      '<rect x="-88" y="-37" width="176" height="74" rx="12" fill="#193d40" stroke="'+color+'"/>'+
      '<text y="-4">'+esc(short)+'</text><text class="sub" y="18">'+esc(a.active?a.skill:'offline')+'</text></g>';
  }
  let lines='',nodes='';
  unique.forEach((a,i)=>{
    const many=unique.length>3;
    const count=many?(i<3?3:unique.length-3):unique.length;
    const x=320+((i%3)-(count-1)/2)*210, y=many?(i<3?143:245):214;
    const job=jobs.filter(j=>j.agent===a.id).at(-1);
    const color=colors[job?.state]||'#729997';
    lines+='<path d="M320 50 V94 H'+x+' V'+y+'" stroke="'+color+'" stroke-width="2" fill="none" '+(job?'':'stroke-dasharray="6 6"')+'/>';
    nodes+=node({...a,skill:job?.skill||a.skills?.filter(s=>s!=='coordinate').join(' / ')||a.skill},x,y,color);
  });
  $('graph').innerHTML=lead?lines+nodes+node({...lead,skill:'coordinate'},320,46,'#a4f4cc'):'<text x="320" y="138">Create or enable a coordinator</text>';
  $('online').textContent=state.agents.filter(a=>a.active).length+' active';
}
function render() {
  const live=state.runs.find(r=>r.state==='running');
  $('stop').hidden=!live;
  if(live) $('stop').textContent='Stop '+live.scenario+' · '+live.id.slice(0,8);
  $('username').textContent=state.name;
  $('model').textContent='Local workspace / '+state.model;
  const prior=$('lead').value;
  const leads=state.agents.filter(a=>a.mine&&a.active&&a.skills.includes('coordinate'));
  $('lead').innerHTML=leads.map(a=>'<option value="'+a.id+'">'+esc(a.name)+'</option>').join('');
  if(leads.some(a=>a.id===prior)) $('lead').value=prior;
  document.querySelectorAll('[data-run],#start').forEach(b=>b.disabled=!!live||!leads.length);
  $('profiles').innerHTML=state.agents.map(a=>{
    const scores=a.skills.map(skill=>{
      const r=a.ratings[skill];
      const score=skill==='coordinate'?'':('<strong>'+r.score.toFixed(2)+'</strong>');
      const evidence=skill==='coordinate'?'Delegates work':r.successes+r.failures?
        r.successes+' credited · '+r.failures+' failed':'Untested';
      return '<section class="rating"><div class="row"><b>'+esc(skill)+'</b>'+score+'</div><small>'+
        esc(a.tools[skill])+' · '+evidence+'</small></section>';
    }).join('');
    return '<article class="panel"><b>'+(a.mine?'Your agent':'Peer')+' / '+(a.active?'Active':'Disabled')+'</b>'+
      '<h2>'+esc(a.name)+'</h2><p>'+esc(a.purpose)+'</p>'+scores+
      '<details><summary>Identity and scoring</summary><small>Agent '+a.id+'<br>Owner '+esc(a.owner)+
      '<br>Signed messaging · '+(a.public?'Shared':'Workspace only')+
      '</small><p>100 × (credited passes + 1) / (credited passes + failures + 2). Repeated passes for the same coordinator and ledger count once per skill.</p></details>'+
      (a.mine?'<button data-access="'+a.id+'">Manage skills</button><button data-private="'+a.id+'">Memory and inbox</button><button data-toggle="'+a.id+'">'+(a.active?'Disable':'Enable')+'</button>':'')+'</article>';
  }).join('');
  $('history').innerHTML=state.runs.map(r=>'<option value="'+r.id+'">'+clock(r.created)+' · '+r.id.slice(0,8)+' · '+esc(r.scenario)+' · '+r.state+'</option>').join('');
  $('history').hidden=!state.runs.length;
  $('history').value=selected;
  $('status').textContent=current?.state||'Idle';
  $('feed').innerHTML=current?[...current.events].reverse().map(e=>'<div class="entry '+e.kind+'"><time>'+clock(e.at)+'</time><b>'+esc(e.title)+'</b><p>'+esc(e.detail)+'</p></div>').join(''):
    '<p>Start a task to see which agents qualify, why they were selected and how the result is checked.</p>';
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
  draw();
}
async function refresh() {
  const seq=++generation;
  const next=await api('state');
  if(!next||seq!==generation)return;
  if(!next.runs.some(r=>r.id===selected)) selected=next.runs[0]?.id||'';
  const detail=selected?await api('runs/'+selected):null;
  if(seq!==generation)return;
  state=next;current=detail;
  $('welcome').hidden=true;
  $('app').hidden=$('nav').hidden=$('account').hidden=false;
  render();
}
$('demo').onclick=async()=>{await api('demo',{});await refresh()};
$('login').onsubmit=async e=>{
  e.preventDefault();
  await api('login',{...formData(e.target),signup:e.submitter.name==='create'});
  e.target.reset();await refresh();
};
$('logout').onclick=async()=>{await api('logout',{});location.reload()};
$('new').onclick=()=>$('editor').showModal();
$('agentForm').onsubmit=async e=>{
  e.preventDefault();
  const data=formData(e.target);
  await api('agents',{...data,public:!!data.public});
  e.target.reset();$('editor').close();change('agents');await refresh();
};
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
  const data={...formData($('task')),scenario};
  if(scenario==='sales' && $('custom').checked) data.records=readLedger();
  selected=(await api('runs',data)).id;
  await refresh();
}
$('task').onsubmit=e=>{e.preventDefault();return start('sales')};
$('stop').onclick=async()=>{
  const run=state.runs.find(r=>r.state==='running');
  if(run) {await api('runs/'+run.id+'/stop',{});selected=run.id;await refresh()}
};
$('history').onchange=async e=>{selected=e.target.value;await refresh()};
$('lead').onchange=()=>{current=null;draw()};
$('permissions').onsubmit=async e=>{
  e.preventDefault();
  const skills=new FormData(e.target).getAll('skill');
  if(!skills.length) throw Error('Select at least one skill');
  await api('agents/'+e.target.dataset.agent+'/skills',{skills});
  $('access').close();
  await refresh();
};
$('ping').onsubmit=async e=>{
  e.preventDefault();
  await api('agents/'+privateId+'/ping',formData(e.target));
  e.target.reset();$('private').close();
};
document.addEventListener('click',async e=>{
  const b=e.target.closest('button');
  if(!b)return;
  const d=b.dataset;
  if('close' in d)b.closest('dialog').close();
  if(d.tab){change(d.tab);await refresh()}
  if(d.run)await start(d.run);
  if(d.toggle){
    await api('agents/'+d.toggle+'/status',{active:!state.agents.find(a=>a.id===d.toggle).active});
    await refresh();
  }
  if(d.access){
    const agent=state.agents.find(a=>a.id===d.access);
    $('permissions').dataset.agent=agent.id;
    $('accessTitle').textContent='Skills · '+agent.name;
    for(const box of $('permissions').querySelectorAll('input')) box.checked=agent.skills.includes(box.value);
    $('access').showModal();
  }
  if(d.private){
    privateId=d.private;
    const data=await api('agents/'+privateId+'/private');
    $('recipient').innerHTML=state.agents.filter(a=>a.active&&a.id!==privateId).map(a=>'<option value="'+a.id+'">'+esc(a.name)+'</option>').join('');
    $('messages').innerHTML='<b>Recent memory</b><pre>'+esc(data.memory.map(m=>m.note).join('\n')||'Empty')+'</pre><b>Signed inbox</b><pre>'+
      esc(data.messages.map(m=>m.sender.slice(0,8)+' · '+m.action+' · '+JSON.stringify(m.payload)).join('\n')||'Empty')+'</pre>';
    $('private').showModal();
  }
});
refresh();
setInterval(()=>{if(state?.runs.some(r=>r.state==='running'))refresh()},650);

