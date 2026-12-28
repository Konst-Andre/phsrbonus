const timing={tap:2000,hold:1630,cancel:620,ignite:2940};
export function mountTouchMotion({root=document.documentElement}={}){
 const doc=root.ownerDocument,win=doc.defaultView,theme=doc.querySelector('#theme'),clear=doc.querySelector('#clear');
 const reduced=win.matchMedia('(prefers-reduced-motion: reduce)'),forced=win.matchMedia('(forced-colors: active)');
 let p=null,block=null,token=0,ign=[],ignTimer=0,lastPointer=null;
 const runs=new Map(),layers=new Map(),listeners=[];
 const add=(host,type,f,opt)=>{host.addEventListener(type,f,opt);listeners.push(()=>host.removeEventListener(type,f,opt))};
 const enabled=()=>!doc.hidden&&!reduced.matches&&!forced.matches;
 const layer=(b,name)=>{const el=doc.createElement('span');el.className=name;el.setAttribute('aria-hidden','true');b.append(el);return el};
 for(const b of [theme,clear])layers.set(b,layer(b,'r25-touch-light'));
 const mesh=layer(theme,'r25-mesh'),gas=layer(theme,'r25-gas'),symbol=layer(theme,'r25-cathode');
 function stop(b){const run=runs.get(b);if(run){win.clearTimeout(run.timer);run.a?.cancel();runs.delete(b)}delete b.dataset.r25Gesture}
 function paint(b,state){
  const el=layers.get(b),carry=Number(win.getComputedStyle(el).opacity)||0; stop(b);
  if(!enabled()||!el.animate)return;
  const ts=timing,held=state==='held',cancel=state==='cancelled',long=p?.long||false;
  const peak=root.dataset.theme==='dark'?.62:.73;
  const keys=held?[{opacity:carry},{opacity:peak}]:
    cancel?[{opacity:carry},{opacity:0}]:
    [{opacity:carry},{opacity:peak,offset:long?.1:.17},{opacity:peak*.90,offset:.37},{opacity:peak*.21,offset:.83},{opacity:0}];
  const duration=held?210:cancel?ts.cancel:long?ts.hold:ts.tap;
  b.dataset.r25Gesture=state;
  const a=el.animate(keys,{duration,easing:'ease-in-out',fill:held?'forwards':'none'});
  const run={a,timer:0};runs.set(b,run);
  if(!held){const finish=()=>{if(runs.get(b)===run)stop(b)};run.timer=win.setTimeout(finish,duration+80);a.finished.then(finish,()=>{})}
 }
 function cancelIgnition(){token++;win.clearTimeout(ignTimer);for(const a of ign)a.cancel();ign=[];delete theme.dataset.r25Ignition;symbol.replaceChildren()}
 function ignite(){
  cancelIgnition();if(!enabled()||root.dataset.themeSwitch!=='lens23'||doc.querySelector('.sol20-prism')||!gas.animate)return false;
  // Copy only the visible real icon. Original cold wire stays visible throughout.
  const live=[...theme.querySelectorAll(':scope > .theme-icon')].find(el=>win.getComputedStyle(el).display!=='none'&&Number(win.getComputedStyle(el).opacity)>.05);
  if(!live)return false;const copy=live.cloneNode(true);copy.removeAttribute('class');copy.removeAttribute('id');copy.setAttribute('focusable','false');symbol.replaceChildren(copy);
  const stamp=token;theme.dataset.r25Ignition='warming';
  const dur=timing.ignite,peak=root.dataset.theme==='dark'?1:.88;
  function glow(el,seq){const frames=seq.map(([offset,v])=>({offset,opacity:v*peak,easing:'ease-in-out'}));ign.push(el.animate(frames,{duration:dur,fill:'none'}))}
  glow(mesh,[[0,0],[.13,.48],[.29,.61],[.49,.38],[.72,.46],[1,0]]);
  glow(gas,[[0,0],[.10,0],[.31,.49],[.37,.40],[.48,.69],[.54,.57],[.64,.80],[.81,.63],[1,0]]);
  glow(symbol,[[0,0],[.25,0],[.38,.33],[.43,.23],[.56,.68],[.62,.55],[.73,.95],[.84,.82],[1,0]]);
  const done=()=>{if(stamp===token)cancelIgnition()};Promise.all(ign.map(a=>a.finished)).then(done,()=>{});ignTimer=win.setTimeout(done,dur+80);return true;
 }
 const inside=(b,e)=>{const r=b.getBoundingClientRect();return e.clientX>=r.left&&e.clientX<r.right&&e.clientY>=r.top&&e.clientY<r.bottom};
 function cancelPointer(guard=true){if(!p)return;const b=p.b;paint(b,'cancelled');if(guard)block=b;p=null}
 function forget(){cancelIgnition();p=null;block=null;lastPointer=null;for(const b of layers.keys())stop(b)}
 function down(e){const b=e.target.closest?.('#theme,#clear');if(!b||!enabled()||e.button!==0||!e.isPrimary)return;
  block=null;lastPointer=null;cancelIgnition();if(p)cancelPointer(false);p={b,id:e.pointerId,t:performance.now(),long:false};paint(b,'held');
 }
 function move(e){if(!p||p.id!==e.pointerId)return;if(!inside(p.b,e))cancelPointer()}
 function up(e){if(!p||p.id!==e.pointerId)return;const b=p.b;if(!inside(b,e)){cancelPointer();return}
  p.long=performance.now()-p.t>=420;paint(b,'released');lastPointer={b,t:performance.now()};p=null}
 function click(e){const b=e.target.closest?.('#theme,#clear');if(!b)return;
  if(block===b&&e.detail!==0){e.preventDefault();e.stopImmediatePropagation();block=null;return}
  // Actual actions remain owned by native click. No artificial click on pointerup.
  if(e.isTrusted&&e.detail===0&&enabled()&&!(lastPointer?.b===b&&performance.now()-lastPointer.t<500))paint(b,'released');
 }
 add(doc,'pointerdown',down,true);add(doc,'pointermove',move,true);add(doc,'pointerup',up,true);
 add(doc,'pointercancel',e=>{if(p&&p.id===e.pointerId)cancelPointer()},true);
 add(doc,'click',click,true);add(doc,'keydown',e=>{if(e.key===' '||e.key==='Enter'){block=null;lastPointer=null}},true);
 add(doc,'visibilitychange',()=>{if(doc.hidden)forget()});add(win,'blur',forget);
 add(reduced,'change',forget);add(forced,'change',forget);add(win,'pagehide',forget);
 return {ignite,cancelIgnition,destroy(){forget();for(const off of listeners)off();for(const el of [...layers.values(),mesh,gas,symbol])el.remove();delete root.dataset.r25Touch}};
}
