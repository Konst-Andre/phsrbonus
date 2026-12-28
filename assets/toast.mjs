// Feedback is presentation only: the calculator remains the sole authority.
// One notification, no queue, no restart for repeated equivalent keystrokes.
const READ_MS = 6000, SETTLE_MS = 1100, PLAN_RANGE_SETTLE_MS = 350, TRANSITION_MS = 800;
const ns = 'http://www.w3.org/2000/svg';
const node = (name, cls) => Object.assign(document.createElement(name),{className:cls});
function symbol(cls, path) {
  const svg=document.createElementNS(ns,'svg');
  svg.setAttribute('class',cls);svg.setAttribute('viewBox','0 0 24 24');
  svg.setAttribute('aria-hidden','true');svg.setAttribute('focusable','false');
  svg.setAttribute('fill','none');svg.setAttribute('stroke','currentColor');
  svg.setAttribute('stroke-width','1.6');svg.setAttribute('stroke-linecap','round');
  svg.setAttribute('stroke-linejoin','round');
  const wire=document.createElementNS(ns,'path');wire.setAttribute('d',path);svg.append(wire);
  return {svg,wire};
}
export function createToastFeedback(fields) {
  const stack=node('div','toast-stack'), card=node('div','phsr-toast');
  const {svg:badge,wire}=symbol('toast-symbol','M12 7v.2M12 11v6');
  const message=node('div','toast-message'), title=node('span','toast-title'), detail=node('span','toast-description');
  message.append(title,detail);
  const close=node('button','toast-close');close.type='button';close.setAttribute('aria-label','Закрити повідомлення');
  close.append(symbol('toast-close-icon','m8 8 8 8m0-8-8 8').svg);
  const track=node('div','toast-timer'),ring=document.createElementNS(ns,'svg');
  ring.setAttribute('viewBox','0 0 42 42');ring.setAttribute('aria-hidden','true');
  const circle=cls=>{const c=document.createElementNS(ns,'circle');for(const [k,v] of Object.entries({class:cls,cx:21,cy:21,r:18,pathLength:100}))c.setAttribute(k,v);return c;};
  const progress=circle('toast-progress');
  ring.append(circle('toast-track'),progress);track.setAttribute('aria-hidden','true');track.append(ring);
  const announcer=node('div','toast-announcer');
  announcer.setAttribute('role','status');announcer.setAttribute('aria-live','polite');announcer.setAttribute('aria-atomic','true');
  // The dedicated status region avoids announcing the same content twice.
  message.setAttribute('aria-hidden','true');
  card.style.setProperty('--toast-duration',READ_MS+'ms');
  stack.hidden=card.hidden=true;card.append(badge,message,close,track);stack.append(card);
  document.body.append(stack,announcer);
  let issues={}, current=null, waiting=null, expiry=0, remaining=READ_MS, serial=0, lifetime=0, leave=0, entrance=0, frame=0, pause=false, reading=false, ringMotion=null;
  const seen=new Map(), settle=new Map();
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  const scheduleExpiry=()=>{
    clearTimeout(lifetime);
    if(pause || !current || !reading)return;
    expiry=performance.now()+remaining;
    lifetime=setTimeout(()=>dismiss(),remaining);
  };
  function cancelLifecycle(){
    clearTimeout(lifetime);clearTimeout(leave);clearTimeout(entrance);cancelAnimationFrame(frame);
    lifetime=leave=entrance=frame=0;ringMotion?.cancel();ringMotion=null;reading=false;
  }
  const isPlanRange=issue=>Boolean(issue && (issue.field==='otc'||issue.field==='iw') && issue.key===issue.field+':range');
  function safePosition(issue=current) {
    const v=window.visualViewport;
    const left=v?.offsetLeft??0,top=v?.offsetTop??0,right=left+(v?.width??innerWidth),bottom=top+(v?.height??innerHeight);
    const editor=document.activeElement, f=fields.includes(editor)?(editor.closest('.input-row')||editor).getBoundingClientRect():null;
    const avoid=[f,...[...document.querySelectorAll('.dock,.edit-readout,#clear')].filter(e=>{
      const cs=getComputedStyle(e);return cs.display!=='none'&&Number(cs.opacity)>.05;
    }).map(e=>e.getBoundingClientRect())].filter(r=>r&&r.width>0&&r.height>0);
    const intersects=(box,r)=>box.left<r.right&&box.right>r.left&&box.top<r.bottom+1&&box.bottom+1>r.top;
    const within=box=>box.width>0 && box.left>=left-1 && box.right<=right+1 && box.top>=top+1 && box.bottom+5<=bottom && !avoid.some(r=>intersects(box,r));
    // Start with the existing Folio-relative position, no viewport changes.
    stack.style.removeProperty('top');
    let box=card.getBoundingClientRect();
    if(within(box))return true;
    // A clearly impossible plan entry requires prompt visual feedback even if
    // iOS slid the original top slot offscreen while editing. Move only the
    // transient card into the visual viewport, never the island or document.
    if(!isPlanRange(issue) || (v?.scale??1)!==1)return false;
    let y=top+8;
    for(let pass=0;pass<=avoid.length;pass++){
      const hits=avoid.filter(r=>box.left<r.right&&box.right>r.left&&y<r.bottom+5&&y+box.height+5>r.top);
      if(!hits.length)break;
      y=Math.max(y,...hits.map(r=>r.bottom+6));
    }
    if(y>top+Math.max(140,(bottom-top)*.45))return false;
    stack.style.top=y+'px';
    if(within(card.getBoundingClientRect()))return true;
    stack.style.removeProperty('top');return false;
  }
  function dismiss(immediate=false) {
    if (!current && card.hidden) return;
    const token=++serial;
    progress.style.strokeDashoffset=getComputedStyle(progress).strokeDashoffset;
    cancelLifecycle();
    current=null;pause=false;announcer.textContent='';
    // If the close control had keyboard focus, release it before the card
    // disappears; pointer activation never moved the numeric editor's focus.
    if(document.activeElement===close)close.blur();
    card.dataset.state='leave';delete card.dataset.paused;
    close.disabled=true;
    const finish=()=>{if(serial===token){stack.hidden=card.hidden=true;stack.style.removeProperty('top');title.textContent='';detail.textContent='';}};
    if(immediate || reduced.matches) finish(); else leave=setTimeout(finish,TRANSITION_MS);
  }
  function show(issue) {
    waiting=null;
    if(!card.hidden)dismiss(true);
    cancelLifecycle();
    const token=++serial;
    remaining=READ_MS;pause=false;progress.style.removeProperty('stroke-dashoffset');
    card.dataset.paused='false';card.dataset.kind=issue.kind;card.dataset.state='enter';
    stack.hidden=card.hidden=false;close.disabled=true;
    title.textContent=issue.kind==='info'?issue.title+' '+issue.detail:issue.title;
    detail.textContent=issue.kind==='info'?'':issue.detail;
    wire.setAttribute('d',issue.kind==='error'?'M12 7v6M12 16.8v.2':'M12 7v.2M12 11v6');
    if(!safePosition(issue)) {
      // No stale hidden toast, one pending current issue. It can still be
      // read through the field description; announce once it is presentable.
      stack.hidden=card.hidden=true;waiting=issue;return;
    }
    seen.set(issue.field,issue.key);current=issue;
    announcer.textContent=issue.title+(issue.kind==='info'?' ':'. ')+issue.detail;
    function startReading(){
      if(serial!==token || !current)return;
      reading=true;
      if(!reduced.matches && typeof progress.animate==='function'){
        ringMotion=progress.animate([{strokeDashoffset:0},{strokeDashoffset:100}],
          {duration:READ_MS,easing:'linear',fill:'forwards'});
        if(pause)ringMotion.pause();
      }
      scheduleExpiry();
    }
    frame=requestAnimationFrame(()=>{
      if(serial!==token)return;
      frame=requestAnimationFrame(()=>{
        if(serial!==token)return;
        card.dataset.state='shown';close.disabled=false;
        if(reduced.matches)startReading(); else entrance=setTimeout(startReading,TRANSITION_MS);
      });
    });
  }
  function recheck(){
    if(current&&!safePosition())dismiss(true);
    if(waiting) {
      const issue=waiting;
      if(issues[issue.field]?.key===issue.key)show(issue);
      else waiting=null;
    }
  }
  // An update notice carries no input data. If the person is editing or has
  // an active field message, do not replace their feedback with a system toast.
  window.addEventListener('phsr:updated', () => {
    if(current || waiting || fields.includes(document.activeElement)) return;
    show({field:'__update',key:'shell-updated',kind:'info',
      title:'Застосунок оновлено.',detail:''});
  });
  let queued=0;
  const scheduleCheck=()=>{if(!queued)queued=requestAnimationFrame(()=>{queued=0;recheck();});};
  window.visualViewport?.addEventListener('resize',scheduleCheck);
  window.visualViewport?.addEventListener('scroll',scheduleCheck);
  window.addEventListener('resize',scheduleCheck,{passive:true});
  window.addEventListener('scroll',scheduleCheck,{passive:true});
  document.addEventListener('focusout',scheduleCheck);
  document.addEventListener('focusin',scheduleCheck);
  function commit(field) {
    clearTimeout(settle.get(field)?.timer);settle.delete(field);
    const issue=issues[field];
    if(!issue){seen.delete(field);return;}
    if(seen.get(field)===issue.key)return;
    show(issue);
  }
  function defer(field) {
    const issue=issues[field], pending=settle.get(field);
    // A syntactically valid plan >100 is already impossible, not a transient
    // below-target prefix. Give it prompt feedback without restarting for more
    // digits in the same invalid episode. Other edits keep the 1.1 s settle.
    const planRange=isPlanRange(issue);
    if(planRange && pending?.key===issue.key)return;
    clearTimeout(pending?.timer);
    settle.set(field,{key:issue?.key,timer:setTimeout(()=>commit(field),planRange?PLAN_RANGE_SETTLE_MS:SETTLE_MS)});
  }
  for(const field of fields) {
    field.addEventListener('input',()=>defer(field.id));
    field.addEventListener('blur',()=>commit(field.id));
    field.addEventListener('change',()=>commit(field.id));
  }
  close.addEventListener('pointerdown',e=>e.preventDefault()); // preserve editor/caret
  // WebKit can omit the compatibility click after a prevented touch
  // pointerdown. Complete a real touch release over this same control,
  // leaving mouse clicks and keyboard activation on the native click path.
  close.addEventListener('pointerup',e=>{
    if(e.pointerType==='mouse'||e.button!==0)return;
    if(close.contains(document.elementFromPoint(e.clientX,e.clientY))){
      e.preventDefault();if(current)dismiss();
    }
  });
  close.addEventListener('click',()=>{if(current)dismiss();});
  close.addEventListener('focus',()=>{
    if(!current || pause)return;
    pause=true;if(reading && lifetime)remaining=Math.max(0,expiry-performance.now());
    ringMotion?.pause();clearTimeout(lifetime);lifetime=0;card.dataset.paused='true';
  });
  close.addEventListener('blur',()=>{
    if(!current || !pause)return;
    pause=false;card.dataset.paused='false';ringMotion?.play();scheduleExpiry();
  });
  const reset=()=>{
    for(const pending of settle.values())clearTimeout(pending.timer);
    settle.clear();seen.clear();issues={};waiting=null;cancelAnimationFrame(queued);queued=0;dismiss(true);
  };
  reduced.addEventListener('change',()=>{
    if(reduced.matches && ringMotion){ringMotion.cancel();ringMotion=null;}
  });
  window.addEventListener('pagehide',reset);
  return {
    sync(next) {
      issues=next;
      // Never leave an outdated error or low-plan advisory on-screen. A new
      // notification is still deferred until a deliberate edit settles.
      if(current && current.field!=='__update' && issues[current.field]?.key!==current.key)dismiss();
      if(waiting && issues[waiting.field]?.key!==waiting.key)waiting=null;
    },
    reset
  };
}
