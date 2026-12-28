import {mountTouchMotion} from './touch-motion.mjs';
import {applyUserTheme} from './instrument.mjs';

// One accepted petal, one native click owner. Only the four static blades
// move; the old and new calculator remain the same live DOM.
const root=document.documentElement,button=document.getElementById('theme');
const motion=mountTouchMotion();
const reduce=matchMedia('(prefers-reduced-motion: reduce)'),forced=matchMedia('(forced-colors: active)');
let controller=null,requested=null,focusOnInput=false;
const real=()=>root.dataset.theme==='dark'?'dark':'light';
const opposite=v=>v==='dark'?'light':'dark';
const syncOptics=()=>{root.dataset.folioMaterial=real()==='dark'?'metal':'glass'};
function apply(target){if(real()!==target)applyUserTheme(target);syncOptics()}
function cancel(finalize=false){
 motion.cancelIgnition();if(!controller)return;
 const target=requested,old=controller;controller=null;requested=null;
 old.abort();if(finalize&&target)apply(target);
}
function wait(ms,signal){
 return new Promise(resolve=>{
  if(signal.aborted)return resolve(false);
  const cancel=()=>{clearTimeout(timer);signal.removeEventListener('abort',cancel);resolve(false)};
  const timer=setTimeout(()=>{signal.removeEventListener('abort',cancel);resolve(true)},ms);
  signal.addEventListener('abort',cancel,{once:true});
 });
}
async function petal(target,signal,applyNow){
 const stage=document.createElement('span');stage.className='sol20-prism';
 stage.dataset.sol20To=target;stage.dataset.r22Shutter='satin';stage.dataset.r24Seam='petal';stage.inert=true;stage.setAttribute('aria-hidden','true');
 for(let i=0;i<4;i++){const blade=document.createElement('span');blade.className='sol20-prism-blade';stage.append(blade)}
 stage.classList.add('sol20-playing');document.body.append(stage);
 const cleanup=()=>stage.remove();signal.addEventListener('abort',cleanup,{once:true});
 const closing=stage.getAnimations({subtree:true}).filter(a=>a.animationName==='sol20-prism-close');
 const seal=()=>{
  if(stage.isConnected&&!signal.aborted&&!stage.classList.contains('sol20-opening')&&closing.length===4&&closing.every(a=>a.playState==='finished'||a.effect?.getComputedTiming().progress===1))stage.dataset.r24Closed='';
 };
 const ended=new Set();
 const onEnd=e=>{if(e.animationName==='sol20-prism-close'&&e.target.classList.contains('sol20-prism-blade')){ended.add(e.target);if(ended.size===4)seal()}};
 stage.addEventListener('animationend',onEnd);Promise.all(closing.map(a=>a.finished)).then(seal,()=>{});
 try{
  if(!await wait(610,signal))return;seal();applyNow();
  if(!await wait(230,signal))return;stage.classList.add('sol20-opening');
  await wait(900,signal);
 }finally{stage.removeEventListener('animationend',onEnd);signal.removeEventListener('abort',cleanup);cleanup()}
}
syncOptics();new MutationObserver(syncOptics).observe(root,{attributes:true,attributeFilter:['data-theme']});
button.addEventListener('pointerdown',()=>{focusOnInput=!!document.activeElement?.matches?.('input,textarea')},{capture:true});
button.addEventListener('mousedown',e=>{if(focusOnInput)e.preventDefault()},{capture:true});
button.addEventListener('click',e=>{
 e.preventDefault();const target=opposite(requested||real());cancel(false);
 if(target===real())return;
 const c=new AbortController();controller=c;requested=target;
 const skip=reduce.matches||forced.matches||document.hidden||focusOnInput||document.activeElement?.matches?.('input,textarea');focusOnInput=false;
 const before=real();const applyNow=()=>{if(!c.signal.aborted)apply(target)};
 Promise.resolve().then(()=>skip?applyNow():petal(target,c.signal,applyNow)).catch(()=>{if(!c.signal.aborted)applyNow()}).finally(()=>{
  if(controller!==c)return;if(!c.signal.aborted)applyNow();controller=null;requested=null;
  if(!c.signal.aborted&&!skip&&real()!==before)motion.ignite();
 });
});
document.addEventListener('visibilitychange',()=>{if(document.hidden)cancel(true)});
for(const m of [reduce,forced])m.addEventListener('change',()=>{if(m.matches)cancel(true)});
document.addEventListener('pointerdown',e=>{if(!e.target.closest('#theme'))cancel(true)},{capture:true});
document.addEventListener('touchmove',()=>cancel(true),{passive:true});document.addEventListener('wheel',()=>cancel(true),{passive:true});
document.addEventListener('focusin',e=>{if(e.target.matches('input,textarea'))cancel(true)});
window.addEventListener('pagehide',()=>cancel(true));
