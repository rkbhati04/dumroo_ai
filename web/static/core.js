const $ = id => document.getElementById(id);
const esc = value => String(value).replace(/[&<>"']/g, c => ({
  '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
}[c]));
const formData = form => Object.fromEntries(new FormData(form));
const clock = seconds => new Date(seconds*1000).toLocaleTimeString();
let state, current, tab='network', timer;
function update(data,run){state=data;current=run}
function route(view){tab=view}
export {$,esc,clock,formData,showError,api,state,current,tab,update,route};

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
    window.dispatchEvent(new Event('sessionend'));
    state=null;
    return null;
  }
  const data=await response.json();
  if(!response.ok) throw Error(typeof data.detail==='string'?data.detail:'Check the form values');
  return data;
}
