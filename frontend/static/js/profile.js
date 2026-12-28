import {$,api,esc,formData,state,showError} from './core.js';

const dialog=$('private');
const tabs=[...$('profileTabs').querySelectorAll('[role=tab]')];
const skillDescriptions={
  coordinate:'Finds specialists and assigns the work.',
  reconcile:'Subtracts settled refunds from sales to find net sales.',
  audit:'Checks the result with a separate calculation.'
};
let session;

function select(tab,focus=false){
  if(!session||tab.hidden)return;
  for(const item of tabs){
    const active=item===tab;
    item.setAttribute('aria-selected',String(active));
    item.tabIndex=active?0:-1;
    $(item.getAttribute('aria-controls')).hidden=!active;
  }
  if(focus)tab.focus();
  dialog.querySelector('.profileBody').scrollTop=0;
  if(session.agent.mine && [ $('memoryTab'), $('inboxTab') ].includes(tab)&&!session.loaded&&!session.loading)loadPrivate();
}
tabs.forEach(tab=>{
  tab.onclick=()=>select(tab);
  tab.onkeydown=e=>{
    const visible=tabs.filter(item=>!item.hidden);
    const i=visible.indexOf(tab), n=visible.length;
    const next={ArrowLeft:(i+n-1)%n,ArrowRight:(i+1)%n,Home:0,End:n-1}[e.key];
    if(next!==undefined){e.preventDefault();select(visible[next],true)}
  };
});

const timeLabel=value=>new Date(value*1000).toLocaleString([],{
  month:'short',day:'numeric',year:'numeric',hour:'2-digit',minute:'2-digit'
});

function renderMemory(){
  const query=$('memorySearch').value.trim().toLowerCase();
  const category=$('category').value;
  const records=session.notes.filter(m=>(!category||m.category===category)&&
    [m.note,m.category,m.run].join(' ').toLowerCase().includes(query));
  $('memories').innerHTML=records.map(m=>
    '<article class="note"><div class="row"><b>'+esc(m.category)+'</b>'+
    (m.created?'<small>'+esc(timeLabel(m.created))+'</small>':'')+'</div><p>'+esc(m.note)+'</p>'+
    (m.run?'<small>Run '+esc(m.run.slice(0,8))+'</small>':'')+'</article>'
  ).join('')||'<p class="blank">'+(query||category?'No matching notes':'No memories yet')+'</p>';
}
$('category').onchange=renderMemory;
$('memorySearch').oninput=renderMemory;
$('older').onclick=()=>loadPrivate(session.notes.at(-1)?.id);

function renderInbox(messages){
  const labels={ping:'Message',assignment:'Assignment',compare:'Comparison',result:'Result',
    baseline:'Audit baseline',verdict:'Verdict',request_refunds:'Refund request',refunds:'Refund details'};
  $('messages').innerHTML=messages.map(m=>{
    const sender=state.agents.find(a=>a.id===m.sender);
    const name=sender?.name||m.sender.slice(0,8);
    const body=typeof m.payload==='string'?'<p>'+esc(m.payload)+'</p>':
      '<pre>'+esc(JSON.stringify(m.payload,null,2))+'</pre>';
    return '<details><summary>'+esc(name)+'<small>'+esc(labels[m.action]||m.action)+'</small></summary>'+
      body+'<small>Sender ID · '+esc(m.sender)+'</small></details>';
  }).join('')||'<p class="blank">No messages yet</p>';
}

async function loadPrivate(before){
  const active=session;
  if(!active?.agent.mine||active.loading)return;
  active.loading=true;
  $('older').disabled=true;
  try{
    const data=await api('agents/'+active.agent.id+'/private'+(before?'?before='+before:''));
    if(!data||session!==active||!dialog.open)return;
    active.notes=before?active.notes.concat(data.memory):data.memory;
    active.loaded=true;
    $('older').hidden=data.memory.length<50;
    renderMemory();
    if(!before)renderInbox(data.messages);
  }catch(error){
    if(active===session){
      if(!before)$('memories').textContent=$('messages').textContent='Unable to load. Reopen to retry.';
      showError(error);
    }
  }finally{
    active.loading=false;
    if(active===session)$('older').disabled=false;
  }
}

function compose(open){
  $('ping').hidden=!open;
  $('composeMessage').hidden=open||!session.agent.active||!$('recipient').options.length;
  $('messages').hidden=open;
  if(open){$('deliveryStatus').textContent='';$('recipient').focus()}
  else $('ping').reset();
}
$('composeMessage').onclick=()=>compose(true);
$('cancelMessage').onclick=()=>compose(false);
$('ping').onsubmit=async e=>{
  e.preventDefault();
  const active=session;
  const submit=e.target.querySelector('[type=submit],.primary');
  submit.disabled=true;
  try{
    const sent=await api('agents/'+active.agent.id+'/ping',formData(e.target));
    if(sent&&active===session){
      compose(false);
      $('deliveryStatus').textContent='Message sent';
    }
  }finally{submit.disabled=false}
};

function collaborations(agent){
  const details=document.createElement('details');
  details.innerHTML='<summary>Collaborations</summary>';
  details.ontoggle=async()=>{
    if(!details.open||details.dataset.loaded)return;
    details.dataset.loaded='1';
    try{
      const data=await api('directory/'+agent.id+'/relationships');
      if(!data||!details.isConnected)return;
      const entries=data.relationships.map(edge=>{
        const partner=edge.lead===agent.id?edge.agent:edge.lead;
        const name=state.agents.find(a=>a.id===partner)?.name||partner.slice(0,8);
        return '<div class="note"><b>'+esc(name)+' · '+esc(edge.skill)+'</b><small>'+
          edge.passed+' passed · '+edge.failed+' failed · '+esc(timeLabel(edge.latest_run_started))+'</small></div>';
      });
      details.insertAdjacentHTML('beforeend',entries.join('')||'<p>No shared work yet.</p>');
    }catch(error){delete details.dataset.loaded;showError(error)}
  };
  return details;
}

dialog.onclose=()=>{
  if(dialog.open)return;
  session=null;
  for(const id of ['agentSummary','profileSkills','memories','messages','recipient'])$(id).replaceChildren();
  $('ping').reset();
  $('memorySearch').value='';
};

export function showProfile(agent,section,evidence,labels){
  session={agent,notes:[],loading:false,loaded:false};
  $('agentAvatar').textContent=Array.from(agent.name)[0].toUpperCase();
  $('agentTitle').textContent=agent.name;
  $('agentStatus').textContent=agent.active?'Active':'Disabled';
  $('agentStatus').classList.toggle('disabled',!agent.active);
  $('agentScope').textContent=(agent.mine?'Your agent':'Peer')+' · '+(agent.public?'Shared':'Workspace only');
  $('memoryTab').hidden=$('inboxTab').hidden=!agent.mine;
  const groups=agent.skills.map(skill=>{
    const extras=agent.extras.filter(key=>state.catalog[key]?.[0]===skill).map(key=>state.catalog[key][1]);
    return '<section class="capability"><h3>'+esc(labels[skill]||skill)+'</h3>'+
      (skillDescriptions[skill]?'<small>'+esc(skillDescriptions[skill])+'</small>':'')+
      [agent.tools[skill],...extras].map(t=>'<span>'+esc(t)+'</span>').join('')+'</section>';
  });
  $('agentSummary').innerHTML='<p class="purpose">'+esc(agent.purpose)+'</p>'+evidence;
  $('profileSkills').innerHTML=groups.join('');
  if(agent.mine){
    $('profileSkills').insertAdjacentHTML('beforeend','<button data-access="'+esc(agent.id)+'">Manage tools</button>');
    $('agentSummary').insertAdjacentHTML('beforeend','<div class="agentActions"><button data-access="'+esc(agent.id)+'">Manage tools</button>'+
      '<button class="toggleAgent" data-toggle="'+esc(agent.id)+'">'+(agent.active?'Disable':'Enable')+'</button></div>');
  }
  $('agentSummary').append(collaborations(agent));
  $('agentSummary').insertAdjacentHTML('beforeend','<details><summary>Identity</summary><dl>'+
    '<dt>Agent ID</dt><dd>'+esc(agent.id)+'</dd><dt>Owner ID</dt><dd>'+esc(agent.owner)+
    '</dd><dt>Messaging</dt><dd>Signed</dd></dl></details>');
  $('category').value=$('memorySearch').value=$('deliveryStatus').textContent='';
  $('older').hidden=true;
  $('memories').textContent=$('messages').textContent='Loading…';
  $('recipient').innerHTML=agent.mine?state.agents.filter(a=>a.active&&a.id!==agent.id).map(a=>
    '<option value="'+esc(a.id)+'">'+esc(a.name)+' · '+a.id.slice(0,8)+'</option>').join(''):'';
  compose(false);
  select(agent.mine?$(section):$('overviewTab'));
  dialog.showModal();
}
