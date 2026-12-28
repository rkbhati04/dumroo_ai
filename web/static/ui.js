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
    document.querySelectorAll('dialog[open]').forEach(dialog=>dialog.close());
    $('profiles').replaceChildren();
    directoryMarkup='';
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
    const interactive=a.skills?' tabindex="0" role="button" aria-label="Open profile for '+esc(a.name)+'" data-node="'+esc(a.id)+'"':'';
    return '<g'+interactive+' transform="translate('+x+' '+y+')" opacity="'+(a.active?1:.45)+'"><title>'+esc(a.name)+'</title>'+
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
$('graph').addEventListener('click',event=>{
  const node=event.target.closest('[data-node]');
  if(node)openProfile(node.dataset.node);
});
$('graph').addEventListener('keydown',event=>{
  const node=event.target.closest('[data-node]');
  if(node&&['Enter',' '].includes(event.key)){
    event.preventDefault();
    openProfile(node.dataset.node);
  }
});

const directoryControls=['search','skillFilter','scopeFilter','statusFilter','evidenceFilter','sortAgents'];
const normalizeSearch=value=>String(value).normalize('NFKC').trim().toLowerCase();
const skillLabels={coordinate:'Coordination',audit:'Audit',reconcile:'Reconciliation'};
const countWork=agent=>Object.values(agent.ratings).reduce((sum,r)=>sum+r.busy,0);
const extraLabels=(agent,skill)=>agent.extras.filter(key=>state.catalog[key]?.[0]===skill)
  .map(key=>state.catalog[key][1]);

function scorePanel(agent,skill){
  const rating=agent.ratings[skill];
  const count=rating.successes+rating.failures;
  const tools=[agent.tools[skill],...extraLabels(agent,skill)];
  const rated=skill!=='coordinate';
  const evidence=count?rating.successes+' credited · '+rating.failures+' failed':'Untested · neutral starting score';
  const confidence=count && rating.confidence?' · '+esc(rating.confidence)+' evidence':'';
  const score=rated?'<strong>'+rating.score.toFixed(2)+'<span> / 100</span></strong>':'';
  return '<section class="rating"><div class="row"><b>'+esc(skillLabels[skill]||skill)+'</b>'+score+'</div>'+
    '<small>'+tools.map(esc).join(' · ')+'</small>'+
    (rated?'<meter min="0" max="100" aria-label="'+esc(skill)+' trust" value="'+rating.score+
      '" class="'+(count?'measured':'neutral')+'"></meter><small>'+evidence+confidence+'</small>':'')+'</section>';
}

function profileEvidence(agent){
  const scores=agent.skills.filter(skill=>skill!=='coordinate').map(skill=>{
    const r=agent.ratings[skill];
    const range=Number.isFinite(r.lower_bound)&&Number.isFinite(r.upper_bound)&&r.successes+r.failures?
      '<small>Success rate interval (Wilson) · '+r.lower_bound.toFixed(1)+'–'+r.upper_bound.toFixed(1)+'%</small>':'';
    const requests=Number.isInteger(r.requesters)?
      '<small>Requesting owners · '+r.requesters+'<br>Repeated passes · '+r.repeat_passes+
      '<br>Passes beyond the owner limit · '+r.capped_passes+'</small>':'';
    return '<section>'+scorePanel(agent,skill)+requests+range+'</section>';
  }).join('');
  if(!scores)return '<small>Coordination does not receive a specialist trust score.</small>';
  return '<details class="trustDetails"><summary>Trust evidence by skill</summary>'+scores+
    '<p>Each skill starts at 50. Verified results determine the score. Repeated work may earn no additional credit. A failure stays on record after a correction.</p></details>';
}

function agentCard(agent,skill){
  const busy=countWork(agent);
  const status=!agent.active?'Disabled':busy?'Working · '+busy:'Active';
  const badge=!agent.active?'disabled':busy?'working':'active';
  const ordered=skill?[skill,...agent.skills.filter(s=>s!==skill)]:agent.skills;
  const id=esc(agent.id);
  const actions=agent.mine?
    '<button data-profile="'+id+'">Memory and inbox</button><button data-access="'+id+'">Manage tools</button>'+
    '<button class="toggleAgent" data-toggle="'+id+'">'+(agent.active?'Disable':'Enable')+'</button>':
    '<button data-profile="'+id+'">View profile →</button>';
  return '<article class="panel" data-card="'+id+'"><div class="row"><small class="owner">'+
    (agent.mine?'Your agent':'Peer')+' · '+(agent.public?'Shared':'Workspace')+'</small>'+
    '<span class="availability '+badge+'">'+status+'</span></div>'+
    '<div><h2><button class="agentName" data-profile="'+id+'">'+esc(agent.name)+'</button></h2>'+
    '<small class="identifier">'+id+'</small></div><p>'+esc(agent.purpose)+'</p>'+
    '<div>'+ordered.map(s=>scorePanel(agent,s)).join('')+'</div>'+
    '<div class="agentActions">'+actions+'</div></article>';
}

// A sort by trust always selects one skill. A high score in another role cannot affect it.
let directoryMarkup='', directoryRequest=0, directoryTimer;
let directoryRows=[], nextOffset=null, directoryKey='';
function renderDirectory(append=false){
  if(!state||tab!=='agents')return;
  const skill=$('skillFilter').value, order=$('sortAgents').value;
  const ranked=order==='audit'||order==='reconcile';
  const params=new URLSearchParams({q:$('search').value.trim(),scope:$('scopeFilter').value||'all',
    status:$('statusFilter').value||'all',evidence:$('evidenceFilter').value||'all',
    sort:ranked?'trust':order||'relevance'});
  if(ranked||skill)params.set('skill',ranked?order:skill);
  const key=params.toString(), seq=++directoryRequest;
  clearTimeout(directoryTimer);
  const more=$('moreAgents');
  if(key!==directoryKey){
    nextOffset=null;
    directoryRows=[];
    directoryKey=key;
    more.hidden=true;
  }
  if(append && nextOffset!==null)params.set('offset',nextOffset);
  more.disabled=true;
  $('profiles').setAttribute('aria-busy','true');
  directoryTimer=setTimeout(async()=>{
    try{
      const page=await api('directory?'+params);
      if(!page||seq!==directoryRequest||tab!=='agents')return;
      const rows=append?directoryRows.concat(page.agents):page.agents;
      directoryRows=[...new Map(rows.map(a=>[a.id,a])).values()];
      nextOffset=page.next_offset;
      more.hidden=nextOffset===null;
      $('matches').textContent=directoryRows.length+' of '+page.total+' matching agents';
      $('directoryHint').textContent=ranked?skillLabels[order]+' trust · highest first, then lightest workload':
        page.facets.active+' active · '+page.facets.mine+' yours';
      $('noResults').hidden=page.total!==0;
      const html=directoryRows.map(agent=>agentCard(agent,ranked?order:skill)).join('');
      if(html!==directoryMarkup){
        $('profiles').innerHTML=html;
        directoryMarkup=html;
      }
    }catch(error){
      if(seq===directoryRequest)showError(error);
    }finally{
      if(seq===directoryRequest){
        more.disabled=false;
        $('profiles').removeAttribute('aria-busy');
      }
    }
  },append?0:120);
}
$('moreAgents').onclick=()=>renderDirectory(true);
function clearFilters(){
  for(const id of directoryControls)$(id).value='';
  $('evidenceFilter').disabled=false;
  renderDirectory();
}
for(const id of directoryControls)$(id).oninput=()=>{
  const skill=$('skillFilter'), sort=$('sortAgents'), evidence=$('evidenceFilter');
  if(id==='sortAgents'&&['audit','reconcile'].includes(sort.value))skill.value=sort.value;
  if(id==='skillFilter'&&['audit','reconcile'].includes(sort.value)&&sort.value!==skill.value)sort.value='';
  evidence.disabled=skill.value==='coordinate';
  if(evidence.disabled)evidence.value='';
  renderDirectory();
};
$('clearSearch').onclick=$('showAllAgents').onclick=()=>{clearFilters();$('search').focus()};

function toolChoices(form, selected=[]){
  const skills=new FormData(form).getAll('skill');
  const choices=Object.entries(state.catalog).filter(([, [role]])=>skills.includes(role));
  form.querySelector('.optionalTools').innerHTML=choices.length?'<small>Optional tools</small>'+
    choices.map(([key,[role,label]])=>'<label class="check"><input type="checkbox" name="extra" value="'+
      esc(key)+'" '+(selected.includes(key)?'checked':'')+'>'+esc(label)+'</label>').join(''):'';
}
for(const form of [$('permissions'),$('agentForm')]){
  form.onchange=e=>{
    if(e.target.name==='skill')toolChoices(form,new FormData(form).getAll('extra'));
  };
}
function grants(form){
  const data=new FormData(form), skills=data.getAll('skill');
  if(!skills.length)throw Error('Select at least one skill');
  return {skills,extras:data.getAll('extra')};
}

let memories=[];
function showMemory(){
  const term=normalizeSearch($('memorySearch').value);
  const records=memories.filter(m=>(!$('category').value||m.category===$('category').value)&&
    normalizeSearch([m.note,m.category,m.run].join(' ')).includes(term));
  $('memories').innerHTML=records.map(m=>{
    const when=m.created?new Date(m.created*1000).toLocaleString():'';
    return '<section class="entry"><small>'+esc(when)+'</small><b>'+esc(m.category)+
      '</b><p>'+esc(m.note)+'</p>'+(m.run?'<small>Run '+esc(m.run.slice(0,8))+'</small>':'')+'</section>';
  }).join('')||'<p>No entries in this view yet.</p>';
}
$('category').onchange=showMemory;
$('memorySearch').oninput=showMemory;
async function loadMemory(id, before){
  const data=await api('agents/'+id+'/private'+(before?'?before='+before:''));
  if(!data||id!==privateId||!$('private').open)return;
  memories=before?memories.concat(data.memory):data.memory;
  $('older').hidden=data.memory.length<50;
  showMemory();
  $('inboxTitle').textContent='Signed inbox · '+data.messages.length+' recent';
  $('messages').innerHTML=data.messages.map(m=>'<details><summary>'+esc(m.action)+' · '+
    esc(m.sender.slice(0,8))+'</summary><pre>'+esc(JSON.stringify(m.payload,null,2))+'</pre></details>').join('')||'Empty';
}
$('older').onclick=async()=>{
  $('older').disabled=true;
  try{await loadMemory(privateId,memories.at(-1).id)}finally{$('older').disabled=false}
};
$('private').onclose=()=>{
  privateId=null;memories=[];$('memories').replaceChildren();$('messages').replaceChildren();
  $('ping').reset();
};
async function openProfile(id){
  const agent=state.agents.find(a=>a.id===id)||directoryRows.find(a=>a.id===id);
  if(!agent)return;
  privateId=id;
  $('agentTitle').textContent=agent.name;
  const tools=[...Object.values(agent.tools),...agent.extras.map(key=>state.catalog[key][1])];
  $('agentSummary').innerHTML='<small class="identifier">Agent · '+esc(id)+'<br>Owner · '+esc(agent.owner)+
    '</small><p>'+esc(agent.purpose)+'</p><small>'+(agent.active?'Active':'Disabled')+' · '+
    (agent.public?'Shared':'Workspace only')+' · Signed messaging</small><p>'+
    '<b>Approved tools</b></p><ul>'+tools.map(t=>'<li>'+esc(t)+'</li>').join('')+'</ul>'+profileEvidence(agent)+
    (agent.mine?'':'<small>Memory and signed messages are private to the owner.</small>');
  const history=document.createElement('details');
  history.innerHTML='<summary>Collaboration history in this workspace</summary>';
  history.ontoggle=async()=>{
    if(!history.open||history.dataset.loaded)return;
    const data=await api('directory/'+id+'/relationships');
    if(!data||privateId!==id||!history.isConnected)return;
    history.dataset.loaded='1';
    const edges=data.relationships.map(edge=>{
      const peer=edge.lead===id?edge.agent:edge.lead;
      const name=state.agents.find(a=>a.id===peer)?.name||peer.slice(0,8);
      return '<div class="entry"><b>'+esc(name)+' · '+esc(edge.skill)+'</b><small>'+
        edge.passed+' passed · '+edge.failed+' failed · '+
        esc(new Date(edge.latest_run_started*1000).toLocaleString())+'</small></div>';
    });
    history.insertAdjacentHTML('beforeend',edges.length?
      '<small>Verified assignments, including repeats</small>'+edges.join(''):'<p>No verified collaborations here yet.</p>');
  };
  $('agentSummary').append(history);
  $('personal').hidden=!agent.mine;
  $('private').showModal();
  if(!agent.mine)return;
  $('category').value='';
  $('memorySearch').value='';
  $('older').hidden=true;
  $('memories').textContent='Loading memory…';
  $('recipient').innerHTML=state.agents.filter(a=>a.active&&a.id!==id).map(a=>'<option value="'+a.id+'">'+esc(a.name)+' · '+a.id.slice(0,8)+'</option>').join('');
  $('ping').hidden=!agent.active||!$('recipient').options.length;
  await loadMemory(id);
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
  renderDirectory();
  $('gemini').disabled=!state.gemini;
  $('providerInfo').textContent=state.gemini?
    state.gemini+' receives the goal and specialist instructions. Up to five requests. Use synthetic text only.':
    'Gemini is not configured. Using '+state.model+'.';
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
$('new').onclick=()=>{
  const form=$('agentForm');
  form.reset();
  form.querySelector('[value="reconcile"]').checked=true;
  toolChoices(form,['refunds']);
  $('editor').showModal();
};
$('agentForm').onsubmit=async e=>{
  e.preventDefault();
  const data=formData(e.target);
  await api('agents',{name:data.name,purpose:data.purpose,public:!!data.public,...grants(e.target)});
  clearFilters();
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
  const data={...formData($('task')),scenario,gemini:scenario==='sales' && $('gemini').checked};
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
  await api('agents/'+e.target.dataset.agent+'/skills',grants(e.target));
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
  if(!b){
    const card=e.target.closest('[data-card]');
    if(card&&!e.target.closest('details')&&!window.getSelection().toString())await openProfile(card.dataset.card);
    return;
  }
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
    for(const box of $('permissions').querySelectorAll('[name=skill]')) box.checked=agent.skills.includes(box.value);
    toolChoices($('permissions'),agent.extras);
    $('access').showModal();
  }
  if(d.profile)await openProfile(d.profile);
});
refresh();
setInterval(()=>{if(state?.runs.some(r=>r.state==='running'))refresh()},650);

