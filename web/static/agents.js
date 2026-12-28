import {showProfile} from './profile.js';
import {$,esc,api,state,tab,showError,formData} from './core.js';
export {renderDirectory,openProfile,skillLabels};
const filterLayout=window.matchMedia('(min-width:651px)');
filterLayout.addEventListener('change',()=>{$('filters').open=filterLayout.matches});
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
  if(!scores)return '';
  return '<details class="trustDetails"><summary>Trust evidence</summary>'+scores+
    '<p>Each skill starts at 50. Verified results determine the score. Repeated work may earn no additional credit. A failure stays on record after a correction.</p></details>';
}

function agentCard(agent,skill){
  const busy=countWork(agent);
  const status=!agent.active?'Disabled':busy?'Working · '+busy:'Active';
  const badge=!agent.active?'disabled':busy?'working':'active';
  const ordered=skill?[skill,...agent.skills.filter(s=>s!==skill)]:agent.skills;
  const id=esc(agent.id);
  const actions=agent.mine?
    '<button data-profile="'+id+'" data-memory>Memory</button><button data-access="'+id+'">Manage tools</button>'+
    '<button class="toggleAgent" data-toggle="'+id+'">'+(agent.active?'Disable':'Enable')+'</button>':
    '<button data-profile="'+id+'">View profile →</button>';
  return '<article class="panel" data-card="'+id+'"><div class="row"><small class="owner">'+
    (agent.mine?'Your agent':'Peer')+' · '+(agent.public?'Shared':'Workspace')+'</small>'+
    '<span class="availability '+badge+'">'+status+'</span></div>'+
    '<div><h2><button class="agentName" data-profile="'+id+'">'+esc(agent.name)+'</button></h2>'+
    '<small class="identifier">'+id.slice(0,8)+'</small></div><p>'+esc(agent.purpose)+'</p>'+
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

function openProfile(id,section='overviewTab'){
  const agent=directoryRows.find(a=>a.id===id)||state.agents.find(a=>a.id===id);
  if(agent)showProfile(agent,section,profileEvidence(agent),skillLabels);
}

window.addEventListener('sessionend',()=>{
  directoryRequest++;directoryMarkup='';directoryKey='';directoryRows=[];
});
export function bindAgents(change,refresh){
$('addPeer').onclick=()=>$('new').click();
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
$('permissions').onsubmit=async e=>{
  e.preventDefault();
  await api('agents/'+e.target.dataset.agent+'/skills',grants(e.target));
  $('access').close();
  await refresh();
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
  if(d.profile)openProfile(d.profile,'memory' in d?'memoryTab':'overviewTab');
});
}
