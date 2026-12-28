import {$,esc,clock} from './core.js';

const actions={
  assignment:'Received the signed assignment',
  baseline:'Recorded an independent baseline',
  result:'Submitted the net sales calculation',
  compare:'Received the calculation for comparison',
  verdict:'Submitted an audit verdict',
  request_refunds:'Received a request to itemize refunds',
  refunds:'Submitted a refund breakdown'
};
const coordinatorSteps={
  'Provider skipped':'Looked for an independent specialist team',
  'Goal interpretation':'Interpreted the task goal',
  'Signed assignments':'Sent assignments to both specialists',
  'Report withheld':'Withheld the report pending verification',
  'Refund breakdown verified':'Verified the refund breakdown',
  'Reported figure changed':'Compared the reported figure with the previous run',
  'Totals match':'Confirmed the reported and calculated totals match'
};
const statuses={
  open:'Working',running:'Working',pass:'Verified',fail:'Rejected',
  completed:'Completed',cancelled:'Cancelled',failed:'Failed',interrupted:'Interrupted'
};

function specialistWork(job, delivered){
  if(job.state!=='open'){
    return job.state==='pass'?'Assignment verified':statuses[job.state]||job.state;
  }
  const latest=delivered.at(-1);
  if(latest==='result'||latest==='verdict'||latest==='refunds')return 'Waiting for verification';
  if(latest==='request_refunds')return 'Itemizing settled refunds';
  if(latest==='compare')return 'Comparing the submitted calculation';
  if(latest==='baseline')return 'Waiting for the reconciliation result';
  return job.skill==='audit'?'Preparing the independent ledger check':'Preparing the ledger calculation';
}

function teamCards(run){
  const deliveries=new Map();
  for(const {job,action} of run.deliveries||[]){
    if(!deliveries.has(job))deliveries.set(job,[]);
    deliveries.get(job).push(action);
  }

  const planned=run.events.some(event=>event.title.startsWith('Plan · '));
  const active=run.jobs.some(job=>job.state==='open');
  const coordinating=run.state==='running';
  const leadSteps=['Received the task'];
  for(const event of run.events){
    const label=coordinatorSteps[event.title];
    if(label)leadSteps.push(label+' · '+clock(event.at));
  }
  if(run.state==='completed'&&run.report)leadSteps.push('Published the report');
  const cards=new Map([[run.lead,{
    id:run.lead,name:run.lead_name||'Coordinator',role:'Coordinator',status:run.state,
    work:coordinating?(active?'Monitoring specialist assignments':planned?'Finding eligible specialists':'Interpreting the task goal'):statuses[run.state],
    tool:active?'Assignment coordination':planned?'Specialist discovery':'Goal classifier',
    steps:leadSteps,lead:true
  }]]);
  const attempts=new Map();
  for(const job of run.jobs){
    const delivered=deliveries.get(job.id)||[];
    const card=cards.get(job.agent)||{id:job.agent,name:job.name,steps:[]};
    const attempt=(attempts.get(job.skill)||0)+1;
    attempts.set(job.skill,attempt);
    card.role=job.skill==='audit'?'Auditor':'Reconciler';
    card.tool=job.skill==='audit'?'Independent ledger check':
      delivered.includes('request_refunds')?'Itemize settled refunds':'Ledger calculator';
    card.status=job.state;
    card.work=specialistWork(job,delivered);
    const prefix=attempt>1?'Attempt '+attempt+' · ':'';
    for(const action of delivered){
      if(actions[action])card.steps.push(prefix+actions[action]);
    }
    if(job.state!=='open')card.steps.push(prefix+(statuses[job.state]||job.state));
    cards.set(job.agent,card);
  }
  return [...cards.values()];
}

function cardMarkup(card){
  const name=esc(card.name);
  return '<article class="collaborationCard'+(card.lead?' coordinatorCard':'')+'" data-participant="'+esc(card.id)+'">'+
    '<div class="collaborationAgent"><span class="collaborationAvatar" aria-hidden="true">'+esc(Array.from(card.name)[0]||'?')+'</span>'+
    '<div><h4>'+name+'</h4><small>'+esc(card.role)+'</small></div>'+
    '<span class="chip '+esc(card.status)+'">'+esc(statuses[card.status]||card.status)+'</span></div>'+
    '<p class="collaborationWork">'+esc(card.work)+'</p>'+
    '<details class="agentWork"><summary>Work log <span>'+card.steps.length+'</span></summary><p class="workTool">Tool · '+esc(card.tool)+'</p>'+
    (card.steps.length?'<ol>'+card.steps.map(step=>'<li>'+esc(step)+'</li>').join('')+'</ol>':'<p>No recorded steps yet.</p>')+
    '</details><div class="collaborationPreview" aria-hidden="true"><small>Tool</small><b>'+esc(card.tool)+'</b>'+
    (card.steps.length?'<p>'+esc(card.steps.at(-1))+'</p>':'')+'</div></article>';
}

export function renderCollaboration(run){
  const board=$('collaboration');
  const team=$('team');
  board.hidden=!run;
  if(!run){
    team.replaceChildren();
    delete team.dataset.run;
    return;
  }
  const cards=teamCards(run);
  $('participantCount').textContent=cards.length+' '+(cards.length===1?'agent':'agents');
  if(team.dataset.run!==run.id){
    team.replaceChildren();
    team.dataset.run=run.id;
  }
  const existing=new Map([...team.children].map(el=>[el.dataset.participant,el]));
  for(const card of cards){
    const old=existing.get(card.id);
    const markup=cardMarkup(card);
    if(old?.markup===markup)continue;
    const template=document.createElement('template');
    template.innerHTML=markup;
    const next=template.content.firstElementChild;
    next.markup=markup;
    if(old){
      const focused=old.contains(document.activeElement);
      next.querySelector('details').open=old.querySelector('details').open;
      old.replaceWith(next);
      if(focused)next.querySelector('summary').focus({preventScroll:true});
    }else{
      team.append(next);
    }
  }
}
