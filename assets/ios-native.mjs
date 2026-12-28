// R12 adopts a fixed page scale for the mobile appliance, at the owner's
// request. iOS Safari may disregard the viewport author scale: only cancel
// multi-finger scale/rotation gestures, never a single-finger scroll or tap.
// Leave keyboard/desktop browser zoom and system accessibility Zoom alone.
if (matchMedia('(pointer:coarse)').matches) {
  const noPagePinch = event => {
    if (event.cancelable) event.preventDefault();
  };
  const multiTouchOnly = event => {
    if (event.touches.length > 1) noPagePinch(event);
  };
  const active = {capture:true, passive:false};
  for (const type of ['gesturestart','gesturechange','gestureend'])
    document.addEventListener(type,noPagePinch,active);
  for (const type of ['touchstart','touchmove'])
    document.addEventListener(type,multiTouchOnly,active);

  const interactiveText = 'input,textarea,[contenteditable]:not([contenteditable="false"]),a[href]';
  const isInteractiveText = node => !!(node?.nodeType===1 ? node : node?.parentElement)?.closest(interactiveText);
  for (const type of ['selectstart','contextmenu'])
    document.addEventListener(type,event=>{
      if (event.cancelable && !isInteractiveText(event.target)) event.preventDefault();
    },active);
  document.addEventListener('selectionchange',()=>{
    // Input selection lives in selectionStart/selectionEnd on iOS, not the
    // document range. Never erase an active editor's native selection.
    if (isInteractiveText(document.activeElement)) return;
    const selection=document.getSelection();
    if (selection && !selection.isCollapsed &&
        !isInteractiveText(selection.anchorNode) &&
        !isInteractiveText(selection.focusNode)) selection.removeAllRanges();
  });
}

// The system may pan the visual viewport during focus. Do not counter-scroll
// on taps, field changes, visualViewport-only resize, or keyboard dismissal.
// A single rescue is available for embedded browsers that shrink the *layout*.
const form = document.querySelector('form.inputs');
const fields = [...form.querySelectorAll('input[inputmode="decimal"]')];
const vv = window.visualViewport;
const layout = () => ({
  width: document.documentElement.clientWidth,
  height: document.documentElement.clientHeight
});
let editing = null;
let timer;

function cancelRescue() {
  clearTimeout(timer);
}

function visibleBounds() {
  const top = vv?.offsetTop ?? 0;
  return {top, bottom: top + (vv?.height ?? window.innerHeight)};
}

function layoutContraction() {
  if (!editing || (vv && Math.abs(vv.scale - 1) > .01)) return false;
  const now = layout();
  return Math.abs(now.width - editing.width) <= 2 && editing.height - now.height >= 100;
}

function visualContraction() {
  return !!editing && Math.abs(editing.width-layout().width)<=2 &&
    editing.visualHeight-(vv?.height ?? innerHeight)>100;
}

function rescue() {
  const field = document.activeElement;
  if (!fields.includes(field) || editing?.used || !layoutContraction()) return;
  const {top, bottom} = visibleBounds();
  const rect = field.getBoundingClientRect();
  const delta = rect.bottom > bottom + 2 ? rect.bottom - bottom + 4 :
    rect.top < top - 2 ? rect.top - top - 4 : 0;
  if (Math.abs(delta) <= 2) return;
  editing.used = true;
  window.scrollBy({top: delta, behavior: 'instant'});
}

// Reflect the real, accessible output only within the form's own headroom. No duplicate live region, no
// new tab stop, no storage, no forced repositioning of the document on iOS.
const net = document.getElementById('net');
const formHead = form.querySelector('.form-head');
function miniInstrument(parent, before) {
  const mirror=document.createElement('span');
  mirror.className='edit-readout';
  mirror.setAttribute('aria-hidden','true');
  const art=document.createElement('span');
  art.className='mini-tubes';
  mirror.append(art);
  parent.insertBefore(mirror,before);
  return mirror;
}
const formMirror=miniInstrument(formHead,formHead.querySelector('#clear'));
// This presentation lifetime is independent of focus, native keyboard and data.
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const burnMs = 2500, coolMs = 2300;
let mirroredAmount, mirroredNode, burn, lit = false;
function copyStaticArtwork(mirror,prefix) {
  const art=mirror.querySelector('.mini-tubes');
  const copy=document.createDocumentFragment();
  for(const child of net.children) copy.append(child.cloneNode(true));
  // A second view of the same value, not a second calculator. Remap all
  // paint-server IDs and internal references; never duplicate live SVG IDs.
  const ids=new Map([...copy.querySelectorAll('[id]')].map(e=>[e.id,prefix+e.id]));
  for(const e of copy.querySelectorAll('*')) for(const a of [...e.attributes]) {
    let val=a.value.replace(/url\(#([^)]*)\)/g,(whole,key)=>ids.has(key)?'url(#'+ids.get(key)+')':whole);
    if(a.name==='id') val=ids.get(val)||val;
    if((a.name==='href'||a.name==='xlink:href')&&val.startsWith('#')&&ids.has(val.slice(1)))val='#'+ids.get(val.slice(1));
    if(val!==a.value)e.setAttribute(a.name,val);
  }
  copy.querySelectorAll('.nixie-transient').forEach(node=>node.remove());
  copy.querySelectorAll('[data-ignition-pending],[data-igniting]').forEach(node=>{delete node.dataset.ignitionPending;delete node.dataset.igniting;});
  // Existing static glass/cathode art remains; motion is never duplicated.
  art.replaceChildren(copy);
  art.classList.toggle('empty',net.classList.contains('empty'));
}
function syncAmount() {
  const target=mirroredNode;
  if (!target) return;
  const amount=net.getAttribute('aria-label') || '';
  if (amount===mirroredAmount) return;
  mirroredAmount=amount;
  target.dataset.amount=amount;
  copyStaticArtwork(target,'form-mini-');
}
function detachMirror() {
  if (burn) { burn.onfinish=null; burn.cancel(); burn=null; }
  if (!mirroredNode) return;
  mirroredNode.querySelector('.mini-tubes').replaceChildren();
  delete mirroredNode.dataset.amount;
  mirroredNode.style.removeProperty('opacity');
  mirroredNode=null; mirroredAmount=undefined; lit=false;
  delete document.documentElement.dataset.miniSlot;
}

// A single reversible envelope controls the whole instrument; replacing a
// digit cannot restart the burn. No infinite painter, per-digit blur or timers.
function showMirror(target, immediate=false) {
  // A fresh query also covers WebKit's deferred MediaQueryList change event.
  const reduceNow=reduced.matches||matchMedia('(prefers-reduced-motion: reduce)').matches;
  immediate=immediate||reduceNow;
  if (immediate && !target) {detachMirror(); return;}
  if (!target && !mirroredNode) return;
  if (mirroredNode===target && lit && !immediate) return;
  if (!target && !lit && !immediate) return;
  const progress=burn ? Math.max(0,Math.min(burnMs,Number(burn.currentTime)||0)) :
    lit ? burnMs : 0;
  if (burn) { burn.onfinish=null; burn.cancel(); burn=null; }
  if (target && target!==mirroredNode) {
    detachMirror();
    mirroredNode=target;
    document.documentElement.dataset.miniSlot='form';
    syncAmount();
  }
  lit=!!target;
  if (immediate || !mirroredNode.animate || (lit && progress===burnMs) || (!lit && !progress)) {
    if(lit) mirroredNode.style.opacity='1'; else detachMirror();
    return;
  }
  // Opacity alone: glass and amber wire become visible in their original
  // sockets, never fly in. The final low-intensity tail lingers on exit.
  const fx=mirroredNode.animate([{opacity:0},{opacity:.12,offset:.20},
    {opacity:.56,offset:.53},{opacity:.90,offset:.80},{opacity:1}],
    {duration:burnMs,fill:'both',easing:'linear'});
  burn=fx;
  fx.playbackRate=lit?1.15:-burnMs/coolMs; // Same entry curve; extinguish in 2.3s.
  fx.currentTime=progress;
  fx.play();
  fx.onfinish=()=>{
    if (burn!==fx) return;
    if (!lit) {detachMirror();return;}
    mirroredNode.style.opacity='1';
    fx.onfinish=null; fx.cancel(); burn=null;
  };
}
reduced.addEventListener('change',()=>{if(reduced.matches) showMirror(lit?mirroredNode:null,true);});
new MutationObserver(syncAmount).observe(net,{attributes:true,attributeFilter:['aria-label']});
let frame = 0, opticsOpen=false, opticalClose=0, closeSettling=false;
function setOpticalSession(open,transfer=true) {
  if(opticsOpen===open)return;
  opticsOpen=open;
  document.dispatchEvent(new CustomEvent('phsr:edit-optics',{detail:{open,transfer}}));
}
function updateBoard(transfer=true) {
  frame = 0;
  const html = document.documentElement;
  const active = fields.includes(document.activeElement) && !!editing;
  const scale = vv?.scale ?? 1, normalScale=Math.abs(scale-1)<.01;
  const contracted=normalScale && (visualContraction()||layoutContraction());
  const keyboard=!!active && contracted;
  html.toggleAttribute('data-softboard',keyboard);
  if(active) {
    clearTimeout(opticalClose);opticalClose=0;closeSettling=false;setOpticalSession(true);
  } else if(opticsOpen && (transfer===false || !contracted)) {
    // A blur without viewport contraction is also an ordinary edit session.
    // Wait one short turn for WebKit's null-relatedTarget field switch.
    if(transfer===false) {
      clearTimeout(opticalClose);opticalClose=0;closeSettling=false;setOpticalSession(false,false);
    } else if(!closeSettling) {
      clearTimeout(opticalClose);closeSettling=true;
      opticalClose=setTimeout(()=>{
        opticalClose=0;closeSettling=false;
        if(!fields.includes(document.activeElement)){
          showMirror(null,!normalScale);
          setOpticalSession(false,normalScale&&!document.hidden);
          if(!layoutContraction()&&!visualContraction())editing=null;
        }
      },90);
    }
  }
  // Pinch is not a second mini-slot. Keep the editing optics dormant but
  // don't cover zoomed text. When the keyboard dismisses, both envelopes
  // begin together, never during scroll or a change between fields.
  showMirror(opticsOpen&&normalScale?formMirror:null,!normalScale||transfer===false);
  if(!active && !contracted && !opticsOpen) editing=null;
}
function scheduleBoard(){
  if (!frame) frame=requestAnimationFrame(updateBoard);
}
vv?.addEventListener('resize',scheduleBoard,{passive:true});
vv?.addEventListener('scroll',scheduleBoard,{passive:true});
window.addEventListener('scroll',()=>{if(editing)scheduleBoard()},{passive:true});
window.addEventListener('resize',scheduleBoard,{passive:true});
form.addEventListener('focusin', event => {
  if (!fields.includes(event.target)) return;
  // Preserve the opening baseline across successive taps in the same session.
  if (!editing) editing = {...layout(), visualHeight:vv?.height ?? innerHeight, used:false};
  clearTimeout(opticalClose);opticalClose=0;closeSettling=false;setOpticalSession(true);
  // Do not wait for a potentially deferred WebKit paint/viewport callback:
  // the only mini-slot is already fixed inside this form.
  if(Math.abs((vv?.scale??1)-1)<.01)showMirror(formMirror);
  scheduleBoard();
});
form.addEventListener('focusout', () => {
  // A null relatedTarget can precede the next field's focus on WebKit.
  // Do not reset the opening baseline or move viewport while changing editors.
  queueMicrotask(() => {
    if (!fields.includes(document.activeElement)) {
      cancelRescue();
      if (!layoutContraction() && !visualContraction()) editing = null;
      // Native keyboard normally reports its expansion. Bounded recovery for
      // a host missing that event; refocus cancels this timer synchronously.
      clearTimeout(opticalClose);closeSettling=false;
      opticalClose=setTimeout(()=>{
        opticalClose=0;closeSettling=false;
        if(!fields.includes(document.activeElement)){
          showMirror(null,Math.abs((vv?.scale??1)-1)>=.01);
          setOpticalSession(false,Math.abs((vv?.scale??1)-1)<.01&&!document.hidden);
          editing=null;
        }
      },450);
      scheduleBoard();
    }
  });
});
window.addEventListener('resize', () => {
  cancelRescue();
  const active = fields.includes(document.activeElement);
  if (!editing || !active) {
    if (!layoutContraction() && !visualContraction()) editing = null;
    return;
  }
  const now = layout();
  if (Math.abs(now.width - editing.width) > 2 || editing.height - now.height < 64) {
    if (!vv || now.height-(vv.height ?? now.height) < 64) editing = {...now, visualHeight:vv?.height ?? innerHeight, used:false};
    return;
  }
  if (!editing.used && layoutContraction()) timer = setTimeout(rescue, 180);
}, {passive: true});
window.addEventListener('pagehide', () => { cancelRescue(); editing = null; cancelAnimationFrame(frame); updateBoard(false); detachMirror(); });

// Hardware Enter is equivalent to the native Next/Done hints. Only ask the
// next editor to scroll when it is actually outside the visible viewport.
form.addEventListener('keydown', event => {
  if (event.key !== 'Enter' || event.repeat || event.isComposing || event.defaultPrevented) return;
  const index = fields.indexOf(event.target);
  if (index < 0) return;
  event.preventDefault();
  const next = fields[index + 1];
  if (!next) {
    fields[index].blur();
    return;
  }
  const rect = next.getBoundingClientRect();
  const {top, bottom} = visibleBounds();
  next.focus({preventScroll: rect.top >= top && rect.bottom <= bottom});
});
