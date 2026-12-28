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
const statuses={
  waiting:'Needs input',open:'Working',running:'Working',pass:'Verified',fail:'Rejected',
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
  const cards=new Map([[run.lead,{
    id:run.lead,name:run.lead_name||'Coordinator',role:'Coordinator',status:run.state,
    work:coordinating?(active?'Monitoring specialist assignments':planned?'Finding eligible specialists':'Interpreting the task goal'):statuses[run.state],
    tool:active?'Assignment coordination':planned?'Specialist discovery':'Goal classifier',
    steps:[],events:[],lead:true
  }]]);
  const attempts=new Map();
  for(const job of run.jobs){
    const delivered=deliveries.get(job.id)||[];
    const card=cards.get(job.agent)||{id:job.agent,name:job.name,steps:[],events:[]};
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
  // Assignments are recorded in pairs. Use their role and attempt to distinguish
  // participants even when agents share a display name.
  const workers=run.jobs.filter(job=>job.skill==='reconcile');
  const auditors=run.jobs.filter(job=>job.skill==='audit');
  let attempt=-1;
  for(const event of run.events){
    if(event.title==='Selected · reconcile' && workers[attempt+1]){
      cards.get(workers[attempt+1].agent).events.push(event);
      continue;
    }
    if(event.title==='Selected · audit' && auditors[attempt+1]){
      cards.get(auditors[attempt+1].agent).events.push(event);
      continue;
    }
    if(event.title==='Signed assignments')attempt++;
    const worker=workers[attempt];
    const auditor=auditors[attempt];
    let actor=run.lead;
    if(auditor&&(event.title==='Independent baseline'||event.title==='Pending entries checked'||
       (event.title===auditor.name+' · trust'&&event.detail.startsWith('audit ')))){
      actor=auditor.agent;
    }else if(worker&&(event.title===worker.name+' submitted'||
       (event.title===worker.name+' · trust'&&event.detail.startsWith('reconcile ')))){
      actor=worker.agent;
    }
    cards.get(actor).events.push(event);
  }
  return [...cards.values()];
}

function cardMarkup(card){
  const name=esc(card.name);
  const count=card.steps.length+card.events.length;
  return '<article class="collaborationCard'+(card.lead?' coordinatorCard':'')+'" data-participant="'+esc(card.id)+'">'+
    '<details class="agentWork"><summary class="collaborationAgent">'+
    '<span class="collaborationAvatar" aria-hidden="true">'+esc(Array.from(card.name)[0]||'?')+'</span>'+
    '<span><strong>'+name+'</strong><small>'+esc(card.role)+'</small></span>'+
    '<span class="chip '+esc(card.status)+'">'+esc(statuses[card.status]||card.status)+'</span>'+
    '<span class="cardChevron" aria-hidden="true"></span></summary>'+
    '<div class="collaborationLog"><h4>Work log <small>'+count+'</small></h4>'+
    (card.steps.length?'<ol>'+card.steps.map(step=>'<li>'+esc(step)+'</li>').join('')+'</ol>':'')+
    (card.events.length?'<ul>'+card.events.map(event=>'<li><div><strong>'+esc(event.title)+'</strong>'+
      '<time>'+clock(event.at)+'</time></div><p>'+esc(event.detail)+'</p></li>').join('')+'</ul>':'')+
    (!count?'<p>No recorded steps yet.</p>':'')+'</div></details>'+
    '<div class="collaborationPreview"><p>'+esc(card.work)+'</p><small>'+esc(card.tool)+'</small></div></article>';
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
  const existing=new Map([...team.querySelectorAll('[data-participant]')].map(el=>[el.dataset.participant,el]));
  for(const [index,card] of cards.entries()){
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
      const stackIndex=Math.floor(index/4);
      if(!team.children[stackIndex]){
        const stack=document.createElement('div');
        stack.className='collaborationStack';
        team.append(stack);
      }
      team.children[stackIndex].append(next);
    }
  }
}
