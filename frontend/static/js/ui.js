import {$,api,state,current,tab,route,update,formData} from './core.js';
import {renderDirectory,bindAgents} from './agents.js';
import {renderOverview} from './overview.js';
import {renderHistory} from './history.js';
import {renderTask,bindTasks} from './tasks.js';

const titles={network:'Overview',agents:'Agents',compose:'New task',runs:'Run history',lab:'Attack lab'};
let selected='',generation=0;
function navigate(){
  const key=location.hash.replace(/^#\/?/,'');
  route(Object.hasOwn(titles,key)?key:'network');
  for(const id of Object.keys(titles))$(id).hidden=id!==tab;
  $('title').textContent=titles[tab];
  document.title=titles[tab]+' · Relay';
  $('new').hidden=tab!=='agents';
  $('createTask').hidden=!['network','runs'].includes(tab);
  document.querySelectorAll('nav a').forEach(a=>{
    if(a.dataset.tab===tab)a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
  });
  window.scrollTo(0,0);
  $('filters').open=window.matchMedia('(min-width:651px)').matches;
  if(state)render();
}
function change(view){
  if(location.hash==='#/'+view)navigate();
  else location.hash='/'+view;
}
function render(){
  const live=state.runs.find(r=>r.state==='running');
  $('stop').hidden=!live;
  if(live)$('stop').textContent='Stop · '+live.id.slice(0,8);
  $('username').textContent=state.name;
  $('initial').textContent=state.name[0].toUpperCase();
  $('model').textContent=state.model;
  if(tab==='network')renderOverview();
  if(tab==='agents')renderDirectory();
  if(tab==='compose'||tab==='lab')renderTask(live);
  if(tab==='runs'||tab==='lab')renderHistory();
}
async function refresh(){
  const seq=++generation;
  const next=await api('state');
  if(!next||seq!==generation)return;
  if(!next.runs.some(r=>r.id===selected))selected=next.runs[0]?.id||'';
  const detail=selected?await api('runs/'+selected):null;
  if(seq!==generation||!detail&&selected)return;
  update(next,detail);
  $('welcome').hidden=true;
  $('app').hidden=$('nav').hidden=$('account').hidden=false;
  render();
}
async function openRun(id){
  selected=id;
  await refresh();
  change('runs');
}
$('demo').onclick=async()=>{await api('demo',{});await refresh()};
$('login').onsubmit=async e=>{
  e.preventDefault();
  await api('login',{...formData(e.target),signup:e.submitter.name==='create'});
  e.target.reset();await refresh();
};
$('logout').onclick=async()=>{await api('logout',{});location.reload()};

$('stop').onclick=async()=>{
  const run=state.runs.find(r=>r.state==='running');
  if(run){await api('runs/'+run.id+'/stop',{});await openRun(run.id)}
};
document.addEventListener('click',e=>{
  const b=e.target.closest('button');
  if(b?.dataset.tab)change(b.dataset.tab);
  if(b?.dataset.open)openRun(b.dataset.open);
});
$('clarify').onclick=async event=>{
  const choice=event.target.closest('[data-clarify]')?.dataset.clarify;
  if(!choice||current?.state!=='waiting')return;
  const response=await api('runs/'+current.id+'/clarify/'+choice,{});
  if(response)await openRun(response.id);
};
bindAgents(change,refresh);
bindTasks(openRun);
window.addEventListener('hashchange',navigate);
window.addEventListener('sessionend',()=>{selected='';generation++});
navigate();
refresh();
setInterval(()=>{if(state?.runs.some(r=>r.state==='running'))refresh()},850);
