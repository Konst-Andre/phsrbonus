// Add transient, strictly decorative light directly to existing SVG geometry.
// No polling, new dependencies, raster filters, idle loops, or animation of values.
const ns = 'http://www.w3.org/2000/svg';
const styles = {
  ember:   { light:[2500,.96], dark:[2500,.89] },
  cathode: { light:[1600,.94], dark:[1400,.86] },
  glint:   { light:[1800,.93], dark:[1600,.82] },
};
// A cold-cathode glow is not an incandescent filament. The anode mesh
// merely catches nearby light. These finite optical envelopes stylise the
// discharge, with deliberately irregular but low-frequency local hesitations.
// The accepted production envelope is fixed; no URL controls.
const RISE='cubic-bezier(.36,0,.34,1)';
const profiles={
  natural:{ms:2900,stutters:[[.17,.23,.30,.36],[.36,.43,.49,.37],[.54,.61,.67,.35],[.74,.81,.88,.28]]},
  rich:{ms:3000,stutters:[[.14,.20,.25,.39],[.28,.34,.39,.41],[.43,.49,.54,.39],[.58,.64,.70,.36],[.75,.81,.88,.30]]},
  cinema:{ms:3100,stutters:[[.11,.16,.20,.36],[.23,.29,.33,.40],[.37,.43,.47,.41],[.51,.56,.61,.41],[.64,.70,.74,.36],[.78,.83,.89,.30]]}
};

const rise={
  mesh:[[0,0],[.07,.12],[.16,.76],[.38,.88],[.64,.95],[.80,.55],[.94,.10],[1,0]],
  gas:[[0,0],[.10,0],[.20,.32],[.40,.65],[.64,.85],[.78,.93],[.88,.5],[1,0]],
  wire:[[0,0],[.24,0],[.34,.18],[.48,.42],[.65,.66],[.78,.72],[.87,.48],[.96,.1],[1,0]],
  halo:[[0,0],[.15,0],[.24,.12],[.40,.30],[.57,.46],[.75,.70],[.96,1],[1,1]],
  core:[[0,0],[.22,0],[.32,.12],[.50,.32],[.66,.53],[.78,.68],[.90,.90],[.98,1],[1,1]],
  body:[[0,0],[.57,0],[.76,.26],[.90,.74],[1,1]],
  cold:[[0,.84],[.38,.70],[.54,.52],[.72,.31],[.89,.08],[1,0]]
};
function interpolate(curve,t){
  const i=curve.findIndex(([x])=>x>=t);
  if(i<=0)return curve[Math.max(i,0)][1];
  const [a,lo]=curve[i-1],[b,hi]=curve[i];
  return lo+(hi-lo)*(t-a)/(b-a);
}
function modulate(curve,stutters,strength){
  const samples=new Map(curve);
  for(const [crest,dip,recover,depth] of stutters){
    for(const p of samples.keys())if(p>=crest&&p<=recover)samples.delete(p);
    const high=interpolate(curve,crest),level=depth*strength;
    // A rising baseline must still visibly hesitate, without a blackout.
    samples.set(crest,high);
    samples.set(dip,Math.min(interpolate(curve,dip)*(1-level),high*(1-level*.78)));
    samples.set(recover,interpolate(curve,recover));
  }
  return [...samples].sort((a,b)=>a[0]-b[0]);
}
const prepared=Object.fromEntries(Object.entries(profiles).map(([name,p])=>[name,{
  ...p,name,curves:{
    mesh:modulate(rise.mesh,p.stutters,.70),
    gas:modulate(rise.gas,p.stutters,1),
    wire:modulate(rise.wire,p.stutters,1),
    halo:modulate(rise.halo,p.stutters,.80),
    core:modulate(rise.core,p.stutters,.88),
    body:rise.body,cold:rise.cold
  }
}]));
function opacityFrames(curve,amplitude){
  return curve.map(([offset,value])=>({offset,opacity:value*amplitude,easing:RISE}));
}
function envelope(element,curve,amplitude,duration) {
  return element.animate(opacityFrames(curve,amplitude),{duration,fill:'both',easing:'linear'});
}
function partialWire(path,ordinal,duration,curve,amplitude){
  // Broken pools of existing cathode light rather than a stroke-drawing logo.
  // Unite dash + opacity keyframes into ONE finite animation per path.
  path.setAttribute('pathLength','100');
  const shift=String((ordinal%4)*7),frames=new Map(opacityFrames(curve,amplitude).map(k=>[k.offset,k]));
  for(const [offset,strokeDasharray] of [[0,'12 15 9 64'],[.34,'12 15 9 64'],[.55,'22 7 16 55'],
    [.61,'19 10 18 53'],[.78,'42 2 54 2'],[.89,'100 0 0 0'],[1,'100 0 0 0']]){
    frames.set(offset,{...frames.get(offset),offset,strokeDasharray,strokeDashoffset:shift,easing:RISE});
  }
  return path.animate([...frames.values()].sort((a,b)=>a.offset-b.offset),{duration,fill:'both',easing:'linear'});
}
function mixStroke(cold,hot,level){
  const channels=s=>(s.match(/[\d.]+/g)||[]).slice(0,3).map(Number);
  const a=channels(cold),b=channels(hot);
  if(a.length!==3||b.length!==3)return level<.5?cold:hot;
  return 'rgb('+a.map((x,i)=>Math.round(x+(b[i]-x)*level)).join(',')+')';
}
let uid = 0;
const svgEl = (name, attrs) => {
  const el = document.createElementNS(ns,name);
  for (const [k,v] of Object.entries(attrs)) el.setAttribute(k,v);
  return el;
};
function paint(svg,variant,lens,mini) {
  const top = svgEl('g',{class:'nixie-transient','aria-hidden':'true'});
  const wire = svg.querySelector('g[stroke-linecap]');
  let mask;
  if (variant === 'ember') {
    const prefix=svg.dataset.glass;
    const groups=[...svg.querySelectorAll(':scope > g[stroke-linecap]')];
    const defs=svg.querySelector('defs'),wireData=groups.map(group=>({
      d:group.lastElementChild.getAttribute('d'),transform:group.getAttribute('transform'),
      fill:'none','stroke-linecap':'round','stroke-linejoin':'round'
    }));
    // Light starts at the active glyph. An open numeral must not make its entire
    // bulb luminous. The dimmed electrodes remain visible in the unlit areas.
    top.setAttribute('clip-path','url(#'+prefix+'bore)');
    const glow=svgEl('g',{class:'discharge'});
    for(const path of wireData) {
      glow.append(svgEl('path',{...path,stroke:'var(--gas-scatter)','stroke-width':lens?7.4:8,
        opacity:'var(--gas-density)',filter:'url(#'+prefix+'halo)'}));
    }
    top.append(glow);
    // Only the tiny, already-drawn anode wires intersecting the pool of light
    // catch a glint. There is no filled ellipse. Reuse their exact pitch/phase.
    const id='nixie-catch-'+(++uid);
    mask=svgEl('mask',{id,maskUnits:'userSpaceOnUse',x:0,y:0,width:lens?64:48,height:lens?64:108});
    for(const path of wireData) mask.append(svgEl('path',{...path,stroke:'white',
      'stroke-width':lens?9:11,filter:'url(#'+prefix+'halo)'}));
    defs.append(mask);
    const gauze=svg.querySelector('.mesh-face').cloneNode(false);
    gauze.removeAttribute('opacity');gauze.setAttribute('class','mesh-reflection');
    gauze.setAttribute('mask','url(#'+id+')');
    top.append(gauze);
    for(const path of wireData) {
      top.append(svgEl('path',{...path,class:'discharge-edge',stroke:'var(--gas-hot-wire)',
        'stroke-width':lens?3.6:mini?3.3:3.5,opacity:'.91'}));
      top.append(svgEl('path',{...path,class:'discharge-core',stroke:'var(--nix-wire)',
        'stroke-width':lens?1.6:mini?1.42:1.36}));
    }
    (groups.at(-1) || wire)?.after(top);
  } else if(variant === 'cathode') {
    for(const group of svg.querySelectorAll('g[stroke-linecap]')) {
      const d=group.lastElementChild?.getAttribute('d');
      if(d) top.append(svgEl('path',{d,transform:group.getAttribute('transform'),fill:'none',stroke:'var(--nix-wire)','stroke-linecap':'round','stroke-linejoin':'round','stroke-width':lens?'3.3':mini?'3.1':'2.9'}));
    }
    svg.append(top);
  } else {
    const d=lens?'M13 29 Q16 15 27 13':'M8.4 56 L8.5 35 Q8.5 19 19 14';
    top.append(svgEl('path',{d,fill:'none',stroke:'var(--nix-reflect)','stroke-width':lens?2.75:2.2,'stroke-linecap':'round'}));
    svg.append(top);
  }
  return {top,mask};
}
export function createNixieMotion({readout,lenses,variant='ember'}) {
  const mq=matchMedia('(prefers-reduced-motion: reduce)');
  const active=new Map();
  let timer,prev=null,disposed=false,lastStarted=-Infinity;
  let keyboard=false;
  const html=document.documentElement;
  const restore=svg=>delete svg.dataset.ignitionPending;
  const shownDigits=new Map(),shownTiers=new Set();
  if(!Object.hasOwn(styles,variant)) variant='ember';
  const eligible=()=>!disposed && !mq.matches && !matchMedia('(prefers-reduced-motion: reduce)').matches && !document.hidden && typeof Element.prototype.animate==='function';
  function stop() {
    clearTimeout(timer);discardPending();
    for(const dispose of [...active.values()]) dispose();
  }
  function pulse(svg,lens,ordinal,handoff=false) {
    const mini=svg.classList.contains('mini');
    const theme=document.documentElement.dataset.theme==='dark'?'dark':'light';
    const [base,amplitude]=styles[variant][theme];
    const profile=prepared.natural, ignition=profile.curves;
    const duration=handoff ? profile.ms : base;
    const {top,mask}=paint(svg,handoff?'ember':variant,lens,mini);
    const peak=amplitude*(lens ? .86 : mini ? .96 : 1);
    // Broad crest, gently cooled. Smooth each segment, not just the timeline:
    // easing the entire timeline while linearly joining 0 → peak → 0 made a visible corner.
    const smooth='cubic-bezier(.42,0,.34,1)';
    const keys=[{opacity:0,offset:0,easing:smooth},{opacity:peak,offset:.35,easing:'ease-in-out'},
      {opacity:peak*.92,offset:.56,easing:'cubic-bezier(.36,0,.34,1)'},{opacity:0,offset:1}];
    if(variant==='glint'&&!handoff){
      for(const [i,k] of keys.entries())k.transform='translateY('+[2,0,-.3,-2][i]+'px)';
    }
    // The group owns the one lifecycle clock. Its children warm in phase,
    // rather than illuminating the entire glyph/mesh simultaneously.
    const delay=handoff?0:Math.min(ordinal,4)*14;
    const a=top.animate(handoff?[{opacity:1},{opacity:1}]:keys,
      {duration,delay,easing:'linear',fill:handoff?'both':'none'});
    const warming=[];
    if(handoff) {
      top.dataset.handoff='true';top.dataset.ignitionProfile=profile.name;
      const cold=[...svg.querySelectorAll('.tube-cold-wire')];
      const coldStroke=lens?getComputedStyle(svg.querySelector('.lens-filament')).stroke:null;
      svg.dataset.igniting='true';restore(svg);
      // Early reflection follows the existing masked anode geometry, not
      // the full glass or a glowing rectangular/elliptic background.
      const mesh=top.querySelector('.mesh-reflection'),gas=top.querySelector('.discharge');
      if(mesh)warming.push(envelope(mesh,ignition.mesh,Number(getComputedStyle(mesh).opacity),duration));
      if(gas)warming.push(envelope(gas,ignition.gas,peak*.86,duration));
      for(const e of top.querySelectorAll('.discharge-edge,.discharge-core')){
        warming.push(partialWire(e,ordinal,duration,ignition.wire,Number(getComputedStyle(e).opacity)*peak*.8));
      }
      const emitters=lens?[...svg.querySelectorAll('.lens-filament-halo')]:
        [...svg.querySelectorAll('.tube-live-gas,.tube-live-halo,.tube-live-edge,.tube-live-core')];
      for(const e of emitters){
        const curve=e.classList.contains('tube-live-gas')?ignition.body:
          e.matches('.tube-live-halo,.lens-filament-halo')?ignition.halo:ignition.core;
        warming.push(envelope(e,curve,Number(getComputedStyle(e).opacity),duration));
      }
      for(const e of cold)warming.push(envelope(e,ignition.cold,1,duration));
      if(lens)for(const e of svg.querySelectorAll('.lens-filament')){
        const target=getComputedStyle(e).stroke;
        warming.push(e.animate(ignition.core.map(([offset,level])=>({
          offset,stroke:mixStroke(coldStroke,target,level),opacity:.85+.15*level,easing:RISE
        })),{duration,fill:'both',easing:'linear'}));
      }
    }
    let removed=false;
    function dispose() {
      if(removed)return;
      removed=true; active.delete(svg);a.onfinish=a.oncancel=null;a.cancel();
      warming.forEach(animation=>animation.cancel());delete svg.dataset.igniting;restore(svg);
      top.remove(); mask?.remove();
    }
    active.set(svg,dispose); a.onfinish=a.oncancel=dispose;
  }
  // These are the real, accessible etched figures, not a second readout.
  // Reuse the selected handoff clock: etched glyph warmth and a soft full
  // cell gas volume behind it. The ceramic material itself never changes.
  function pulseIndicator(value){
    const profile=prepared.natural,dark=html.dataset.theme==='dark';
    const cold=getComputedStyle(value).color;
    restore(value);
    const rest=getComputedStyle(value).color;
    const heat=getComputedStyle(value).getPropertyValue('--indicator-heat').trim();
    const rgb=dark?'242,164,87':'173,90,33',glow=dark?.34:.18;
    const keys=profile.curves.core.map(([offset,level])=>{
      const tail=offset<.76?1:Math.max(0,(1-offset)/.24),warm=level*tail;
      return {offset,color:mixStroke(mixStroke(cold,rest,level),heat,warm),
        textShadow:'0 0 4px rgba('+rgb+','+(warm*glow).toFixed(3)+')',easing:RISE};
    });
    value.dataset.indicatorHandoff=profile.name;
    const animation=value.animate(keys,{duration:profile.ms,fill:'both',easing:'linear'});
    // Restore the warm full-cell volume from the earlier optical language,
    // separately from the real text. Static gradients with one opacity
    // envelope: no filter, no animated shadow, no second handoff timer.
    const gas=document.createElement('span');
    gas.className='indicator-gas';
    gas.setAttribute('aria-hidden','true');
    value.parentElement.prepend(gas);
    const gasAnimation=envelope(gas,profile.curves.gas,dark?.64:.67,profile.ms);
    let removed=false;
    function dispose(){
      if(removed)return;
      removed=true;active.delete(value);animation.onfinish=animation.oncancel=null;
      animation.cancel();gasAnimation.cancel();gas.remove();delete value.dataset.indicatorHandoff;restore(value);
    }
    active.set(value,dispose);animation.onfinish=animation.oncancel=dispose;
  }
  function snapshot(netKop,rate) {
    const digits=new Map(),all=[...readout.querySelectorAll('svg.tube:not(.off)')];
    for(const mini of [false,true]) {
      const group=all.filter(e=>e.classList.contains('mini')===mini).reverse();
      group.forEach((svg,i)=>{const path=svg.querySelector('g[stroke-linecap]')?.lastElementChild?.getAttribute('d');if(path)digits.set((mini?'m':'b')+i,{path,svg});});
    }
    const tiers=new Map();
    [...lenses.children].forEach((li,i)=>{if(i>0&&li.dataset.active==='true'){
      const svg=li.querySelector('svg.lens'); if(svg) tiers.set(i,svg);
    }});
    const indicators=new Map([...document.querySelectorAll('.instrument-indicators .indicator dd')]
      .map(el=>[el,el.textContent]));
    return {netKop,rate,digits,tiers,indicators};
  }
  const pending=new Map();
  let frame=0;
  function discardPending(){
    if(frame)cancelAnimationFrame(frame);frame=0;for(const svg of pending.keys())restore(svg);pending.clear();
  }
  function flushVisible(){
    frame=0;
    if(!eligible()||keyboard){discardPending();return;}
    const vv=window.visualViewport, top=vv?.offsetTop ?? 0, bottom=top+(vv?.height ?? innerHeight);
    for(const [svg,job] of pending){
      if(!svg.isConnected){pending.delete(svg);restore(svg);continue;}
      const r=svg.getBoundingClientRect();
      if(r.height && Math.min(r.bottom,bottom)-Math.max(top,r.top)>=r.height*.5){
        pending.delete(svg);if(active.has(svg)) continue;
        if(job.indicator){pulseIndicator(svg);continue;}
        pulse(svg,job.lens,job.ordinal,job.handoff);lastStarted=performance.now();
        if(job.lens)shownTiers.add(job.level);else shownDigits.set(job.key,job.path);
      }
    }
  }
  const scheduleVisible=()=>{if(pending.size&&!frame)frame=requestAnimationFrame(flushVisible);};
  window.addEventListener('scroll',scheduleVisible,{passive:true,capture:true});
  window.addEventListener('resize',scheduleVisible);
  window.visualViewport?.addEventListener('resize',scheduleVisible);
  window.visualViewport?.addEventListener('scroll',scheduleVisible);
  function run(now,force=false,handoff=false,defer=false) {
    if(!eligible()||keyboard||now.netKop===null||now.netKop<=0||now.rate<=0)return;
    let ordinal=0;
    const queue=(svg,job)=>{
      if(handoff)svg.dataset.ignitionPending='true';
      pending.set(svg,{...job,ordinal:ordinal++,handoff});
    };
    for(const [key,{svg,path}] of now.digits) if(svg.isConnected && !active.has(svg) && !pending.has(svg) && (force||shownDigits.get(key)!==path))queue(svg,{lens:false,key,path});
    for(const [level,svg] of now.tiers) if(svg.isConnected && !active.has(svg) && !pending.has(svg) && (force||!shownTiers.has(level)))queue(svg,{lens:true,level});
    // Queue all three current figures even when a salary-only edit left the
    // bonus rate unchanged. Every valid exit owns a single shared handoff.
    if(handoff)for(const [el,text] of now.indicators)if(el.isConnected && text!=='—' && !pending.has(el) && !active.has(el))queue(el,{indicator:true});
    if(!defer)flushVisible();
  }
  const update=({netKop=null,rate=0}={})=>{
    if(disposed)return;
    clearTimeout(timer);
    const previous=prev;prev=snapshot(netKop,rate);
    // A field edit can leave an active station (and its in-flight discharge)
    // unchanged. Cancel only removed tubes or now-inactive stations.
    const live=new Set([...prev.tiers.values(),...[...prev.digits.values()].map(x=>x.svg),...prev.indicators.keys()]);
    const stale=el=>!live.has(el)||(prev.indicators.has(el)&&previous?.indicators.get(el)!==prev.indicators.get(el));
    for(const [svg,dispose] of active) if(stale(svg))dispose();
    for(const svg of pending.keys()) if(stale(svg)){pending.delete(svg);restore(svg);}
    // Compare with the last settled paid result, not intermediate partial keystrokes.
    // A trailing delay coalesces edits and limits distinct ignitions without dropping the last one.
    if(!eligible() || netKop===null || netKop<=0 || rate<=0){stop();shownDigits.clear();shownTiers.clear();return;}
    for(const key of shownDigits.keys())if(!prev.digits.has(key))shownDigits.delete(key);
    for(const tier of shownTiers)if(!prev.tiers.has(tier))shownTiers.delete(tier);
    if(keyboard)return; // The current mini is the visible output; do not run two envelopes.
    const now=prev, wait=Math.max(200,620-(performance.now()-lastStarted));
    timer=setTimeout(()=>run(now),wait);
  };
  // First editor focus starts optical editing even with a hardware keyboard.
  // With root dormant before canceling existing effects, newly drawn digits
  // and still-visible old digits can never flash orange while typing.
  const setKeyboard=(open,transfer=true)=>{
    if(keyboard===open)return;
    keyboard=open;
    if(open)html.setAttribute('data-optical-editing','');
    stop();
    if(!open){
      // Mark all paid targets pending BEFORE releasing the root's dormant
      // style. The visibility gate then lights each physical station once.
      if(transfer && prev)run(prev,true,true,true);
      html.removeAttribute('data-optical-editing');
      flushVisible();
    }
  };
  const observer=new MutationObserver(stop);
  observer.observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
  document.addEventListener('visibilitychange',stop);mq.addEventListener('change',stop);
  return { update,setKeyboard,
    destroy(){disposed=true;stop();html.removeAttribute('data-optical-editing');prev=null;shownDigits.clear();shownTiers.clear();observer.disconnect();
      window.removeEventListener('scroll',scheduleVisible,true);window.removeEventListener('resize',scheduleVisible);
      window.visualViewport?.removeEventListener('resize',scheduleVisible);window.visualViewport?.removeEventListener('scroll',scheduleVisible);
      document.removeEventListener('visibilitychange',stop);mq.removeEventListener('change',stop);}
  };
}
