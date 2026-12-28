import {$,state,esc} from './core.js';
import {openProfile,skillLabels} from './agents.js';
import {runRows} from './history.js';

const hues={coordinate:'#ac90ff',audit:'#ffb76f',reconcile:'#47dbc2'};
const symbols={
  coordinate:'M12 2 2 8l10 6 10-6z M2 12l10 6 10-6 M2 16l10 6 10-6',
  reconcile:'M3 7h17l-4-4 M21 17H4l4 4 M6 12h12',
  audit:'M12 2 3 6v6q1 7 9 10 8-3 9-10V6z M8 12l3 3 5-6',
  tasks:'M5 3h14v18H5z M8 8h8 M8 12h8 M8 16h4',
  active:'M2 12h5l3-7 4 14 3-7h5',
  agents:'M15 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M3 21v-2a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2 M18 5q6 3 0 6 M20 14q3 1 3 5'
};
function icon(key){
  return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+symbols[key]+'"/></svg>';
}
function role(agent){
  return agent.skills.includes('reconcile')?'reconcile':agent.skills.includes('audit')?'audit':'coordinate';
}
function node(agent,x,y,skill,hub=false){
  const color=hues[skill],radius=hub?35:25;
  const name=agent.name.length>13?agent.name.slice(0,11)+'…':agent.name;
  return '<g transform="translate('+x+' '+y+')" data-node="'+esc(agent.id)+'" tabindex="0" role="button" aria-label="'+
    esc(agent.name)+' · '+skillLabels[skill]+'"><title>'+esc(agent.name)+'</title>'+
    '<circle r="'+(radius+7)+'" fill="'+color+'" fill-opacity=".09"/>'+
    '<circle class="face" r="'+radius+'" fill="#242530" stroke="'+color+'" stroke-width="1.8"/>'+
    '<g transform="translate(-12 -12)" stroke="'+color+'" fill="none" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"><path d="'+symbols[skill]+'"/></g>'+
    '<text y="'+(radius+24)+'">'+esc(name)+'</text></g>';
}
function draw(){
  const lead=state.agents.find(a=>a.id===$('mapLead').value);
  const graph=$('graph');
  if(!lead){graph.innerHTML='<text x="320" y="158">No active coordinator</text>';return}
  const peers=state.agents.filter(a=>a.id!==lead.id&&a.active&&role(a)!=='coordinate');
  const shown=peers.slice(0,6);
  const points=[
    [],[[526,138]],[[107,138],[533,138]],
    [[105,101],[535,101],[320,253]],
    [[105,70],[535,70],[105,234],[535,234]],
    [[105,70],[535,70],[105,234],[535,234],[320,253]],
    [[168,54],[472,54],[94,167],[546,167],[200,252],[440,252]]
  ][shown.length];
  const cy=shown.length===3?107:shown.length===6?145:132;
  let links='',nodes='';
  shown.forEach((agent,i)=>{
    const [x,y]=points[i], skill=role(agent);
    const d=x===320?'M320 '+cy+' V'+y:'M320 '+cy+' C'+(320+(x-320)*.55)+' '+cy+' '+(x+(320-x)*.5)+' '+y+' '+x+' '+y;
    links+='<path d="'+d+'" stroke="'+hues[skill]+'" stroke-width="2" stroke-opacity=".65" stroke-dasharray="5 5" fill="none"/>';
    nodes+=node(agent,x,y,skill);
  });
  graph.innerHTML='<g fill="none" stroke="#9981ff" stroke-opacity=".12">'+
    [76,126,180,237].map(r=>'<circle cx="320" cy="'+cy+'" r="'+r+'"/>').join('')+
    '</g>'+links+nodes+node(lead,320,cy,'coordinate',true);
  $('mapNote').textContent=peers.length>6?'Showing 6 of '+peers.length+' available peers':'Available peers';
}
$('mapLead').onchange=draw;
function selectNode(e){
  const item=e.target.closest('[data-node]');
  if(item){e.preventDefault();openProfile(item.dataset.node)}
}
$('graph').onclick=selectNode;
$('graph').onkeydown=e=>{if(['Enter',' '].includes(e.key))selectNode(e)};
function metric(key,label,value,caption,fraction){
  const ring=fraction===null?'':'<svg class="ring" viewBox="0 0 44 44" aria-hidden="true"><circle cx="22" cy="22" r="17"/>'+
    '<circle cx="22" cy="22" r="17" pathLength="100" stroke-dasharray="'+fraction*100+' 100"/></svg>';
  return '<div class="metric panel '+key+'"><div class="row"><span class="symbol">'+icon(key)+'</span>'+label+'</div>'+
    '<div class="metricValue"><strong>'+value+'</strong><small>'+caption+'</small>'+ring+'</div></div>';
}
export function renderOverview(){
  const agents=state.agents, active=agents.filter(a=>a.active);
  const tasks=state.runs.filter(r=>r.scenario==='sales');
  const done=tasks.filter(r=>r.state==='completed').length;
  const roles=new Set(active.flatMap(a=>a.skills));
  $('metrics').innerHTML=metric('agents','Active agents',active.length,'of '+agents.length,agents.length?active.length/agents.length:0)+
    metric('active','Skills available',roles.size,'of 3',roles.size/3)+
    metric('tasks','Completed tasks',done,tasks.length?'of '+tasks.length+' recent':'',tasks.length?done/tasks.length:null);
  const prior=$('mapLead').value;
  const leads=active.filter(a=>a.mine&&a.skills.includes('coordinate'));
  $('mapLead').innerHTML=leads.map(a=>'<option value="'+a.id+'">'+esc(a.name)+'</option>').join('');
  $('mapLead').hidden=!leads.length;
  if(leads.some(a=>a.id===prior))$('mapLead').value=prior;
  draw();
  $('roster').innerHTML=agents.slice(0,5).map(a=>{
    const skill=a.skills.includes('coordinate')?'coordinate':role(a);
    const busy=Object.values(a.ratings).some(r=>r.busy);
    return '<button class="peer '+skill+'" data-profile="'+a.id+'"><span class="symbol">'+icon(skill)+
      '</span><span><b>'+esc(a.name)+'</b><small>'+skillLabels[skill]+(a.skills.length>1?' +'+(a.skills.length-1):'')+
      '</small></span><span class="peerState">'+(!a.active?'Offline':busy?'Working':'Active')+'</span></button>';
  }).join('')||'<p>No agents yet.</p>';
  $('recent').innerHTML=runRows(tasks.slice(0,4),'No tasks yet. Choose New task to run a reconciliation.');
}
