"""One-shot optical handoff in Chromium and WebKit, synthetic visual viewport."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json,os,tempfile
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('PHSR_EVIDENCE_DIR') or tempfile.mkdtemp(prefix='phsr-handoff-'))
OUT.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT))
Thread(target=srv.serve_forever,daemon=True).start()
VV="""const v=new EventTarget();Object.assign(v,{height:innerHeight,scale:1,offsetTop:0});
Object.defineProperty(window,'visualViewport',{value:v,configurable:true});
window.board=(up,region=null)=>{v.height=innerHeight*(up?.40:1);v.offsetTop=0;
  if(region){const r=document.querySelector(region).getBoundingClientRect();v.height=r.height+10;v.offsetTop=r.top-5;}
  v.dispatchEvent(new Event('resize'));};
window.fill=(id,value)=>{const f=document.getElementById(id);f.value=value;f.dispatchEvent(new Event('input',{bubbles:true}));};
window.handoff=()=>[...document.querySelectorAll('.nixie-transient[data-handoff=true]')];
window.keys=()=>handoff().map(e=>e.getAnimations()[0]);
window.openBoard=()=>{document.querySelector('#iw').focus({preventScroll:true});board(true)};
window.closeBoard=(region)=>{document.activeElement.blur();board(false,region)};
window.observeHandoffs=()=>{window.pulses=[];new MutationObserver(records=>{for(const r of records)for(const n of r.addedNodes)if(n.nodeType===1&&n.matches('.nixie-transient[data-handoff=true]'))pulses.push(n.closest('svg')?.dataset.glass||'old');}).observe(document.body,{subtree:true,childList:true})};"""
rows=[]
with sync_playwright() as api:
 for engine in ('chromium','webkit'):
  browser=getattr(api,engine).launch(executable_path=os.environ.get('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
  for width in (320,375):
   for theme in ('light','dark'):
    p=browser.new_page(viewport={'width':width,'height':812},is_mobile=True,has_touch=True,color_scheme=theme,service_workers='block')
    errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    p.add_init_script(VV);p.goto(f'http://127.0.0.1:{srv.server_port}/')
    p.wait_for_selector('#lenses li');p.evaluate('document.fonts.ready')
    p.evaluate("""()=>{fill('salary','10000');fill('otc','98');fill('iw','100');observeHandoffs();openBoard()}""")
    p.wait_for_function("document.documentElement.hasAttribute('data-softboard')")
    p.wait_for_function("!document.querySelector('.nixie-transient')")
    p.evaluate("fill('otc','97');fill('otc','98')")
    assert p.locator('html').evaluate("e=>e.hasAttribute('data-optical-editing')")
    assert p.locator('.dock .edit-readout').count()==0
    assert p.locator('.brand').evaluate("e=>getComputedStyle(e).opacity")=='1'
    assert p.evaluate("[...document.querySelectorAll('#net :is(.tube-live-gas,.tube-live-halo,.tube-live-core,.tube-live-edge)')].every(e=>+getComputedStyle(e).opacity===0)")
    assert p.evaluate("[...document.querySelectorAll('#net .tube-cold-wire')].every(e=>+getComputedStyle(e).opacity>.7)")
    assert p.evaluate("[...document.querySelectorAll('#lenses li[data-active=true]:not([data-tier=\"0\"]) .lens-filament-halo')].every(e=>+getComputedStyle(e).opacity===0)")
    amount=p.locator('#net').get_attribute('aria-label')
    base=f'{engine}-{theme}-{width}'
    if width==375:p.screenshot(path=OUT/(base+'-editing.png'))
    p.evaluate("closeBoard('#net')") # hero visible, scale not visible
    p.wait_for_function("document.querySelector('#net .nixie-transient[data-handoff]')")
    assert p.locator('#lenses .nixie-transient').count()==0
    assert p.locator('.edit-readout:visible').count()==1
    assert p.evaluate('keys().every(a=>a.effect.getTiming().duration===2900)')
    assert p.evaluate('keys().every(a=>a.effect.getTiming().delay===0)')
    assert p.locator('#net').get_attribute('aria-label')==amount
    assert p.locator('#net .tube:not(.off)').count()==p.locator('#net .nixie-transient').count()
    # The actual static emitter, not only transient overlay, owns a 2900ms
    # warmup and starts cold. Hold its clock briefly for deterministic proof.
    assert p.evaluate("[...document.querySelectorAll('#net .tube-live-core')].every(e=>e.getAnimations().some(a=>a.effect.getTiming().duration===2900))")
    assert p.evaluate("(()=>{const e=document.querySelector('#net .tube-live-core');const a=e.getAnimations()[0];a.pause();a.currentTime=0;const opacity=+getComputedStyle(e).opacity;a.play();return opacity<.05})()")
    assert p.evaluate("[...document.querySelectorAll('#lenses li[data-active=true] .lens')].every(e=>e.hasAttribute('data-ignition-pending'))")
    assert p.evaluate("[...document.querySelectorAll('#lenses li[data-active=true] .lens-filament-halo')].every(e=>+getComputedStyle(e).opacity===0)")
    if width==375:
     p.locator('#net').screenshot(path=OUT/(base+'-hero-start.png'))
     p.wait_for_timeout(950)
     p.locator('#net').screenshot(path=OUT/(base+'-hero-crest.png'))
    # Dismissed keyboard: repeated viewport notifications retain the same animation.
    assert p.evaluate("()=>{let a=keys()[0];board(false,'#net');return a===keys()[0]}")
    p.wait_for_function("!document.querySelector('#net .nixie-transient')",timeout=4200)
    assert p.evaluate("[...document.querySelectorAll('#net .tube-live-core')].every(e=>+getComputedStyle(e).opacity>.9)")
    assert p.evaluate("[...document.querySelectorAll('#net .tube-cold-wire')].every(e=>+getComputedStyle(e).opacity===0)")
    n=p.evaluate('pulses.length');assert n>0
    p.evaluate("board(false,'#net')")
    p.wait_for_timeout(140);assert p.evaluate('pulses.length')==n
    # Previously offscreen lenses each receive exactly one handoff when visible,
    # and the selected independent rates remain correct.
    p.evaluate("board(false,'#lenses')")
    p.wait_for_function("document.querySelectorAll('#lenses .nixie-transient[data-handoff]').length===2")
    assert p.evaluate("[...document.querySelectorAll('#lenses .nixie-transient')].map(e=>e.closest('li').dataset.tier)")==['98','100']
    if width==375:
     p.wait_for_timeout(950);p.locator('#lenses').screenshot(path=OUT/(base+'-lens-crest.png'))
    p.wait_for_function('!handoff().length',timeout=4200)
    assert p.evaluate("[...document.querySelectorAll('#lenses li[data-active=true] .lens-filament-halo')].every(e=>+getComputedStyle(e).opacity>.8)")
    assert p.evaluate('pulses.length')==n+2
    p.evaluate("board(false,'#net');board(false,'#lenses')")
    p.wait_for_timeout(120);assert p.evaluate('pulses.length')==n+2
    # Re-focus cancels scheduled/present discharge. Invalid does not ignite.
    p.evaluate("board(false);openBoard()");p.wait_for_function("document.documentElement.hasAttribute('data-softboard')")
    p.evaluate("closeBoard('#net')");p.wait_for_function("handoff().length>0")
    p.evaluate("board(false);openBoard()");p.wait_for_function("document.documentElement.hasAttribute('data-softboard') && !handoff().length")
    p.evaluate("fill('iw','101');closeBoard('#net')")
    p.wait_for_function("!document.documentElement.hasAttribute('data-optical-editing')")
    assert p.locator('#iw').get_attribute('aria-invalid')=='true' and p.locator('#net .tube-live-core').count()==0
    p.evaluate("board(false);openBoard()");p.wait_for_function("document.documentElement.hasAttribute('data-softboard')")
    p.evaluate("fill('iw','100');fill('salary','bad');closeBoard('#net')")
    p.wait_for_function("!document.documentElement.hasAttribute('data-softboard')")
    assert not p.evaluate('handoff().length')
    assert p.locator('#net .tube:not(.off)').count()==0
    p.evaluate("board(false);openBoard()");p.wait_for_function("document.documentElement.hasAttribute('data-softboard')")
    p.evaluate("fill('salary','10000');fill('otc','94');fill('iw','90');closeBoard('#net')")
    p.wait_for_function("!document.documentElement.hasAttribute('data-softboard')")
    assert p.locator('#panelRate').inner_text()=='0%' and not p.evaluate('handoff().length')
    p.evaluate("board(false,'#lenses')");p.wait_for_timeout(100);assert not p.evaluate('handoff().length')
    # One paid line and one below threshold: zero station stays static.
    p.evaluate("board(false);openBoard()");p.wait_for_function("document.documentElement.hasAttribute('data-softboard')")
    p.evaluate("fill('otc','96');closeBoard('#lenses')")
    p.wait_for_function("document.querySelectorAll('#lenses .nixie-transient[data-handoff]').length===1")
    assert p.evaluate("document.querySelector('#lenses .nixie-transient').closest('li').dataset.tier")=='96'
    assert p.locator('#panelRate').inner_text()=='6%'
    p.wait_for_function("!document.querySelector('#lenses .nixie-transient')",timeout=4200)
    p.emulate_media(reduced_motion='reduce')
    p.evaluate("board(false);openBoard()");p.wait_for_function("document.documentElement.hasAttribute('data-softboard')")
    p.evaluate("fill('otc','95');closeBoard('#net')")
    p.wait_for_function("!document.documentElement.hasAttribute('data-optical-editing') && !document.documentElement.hasAttribute('data-mini-slot')")
    assert not p.evaluate('handoff().length') and p.locator('.edit-readout:visible').count()==0
    p.evaluate("board(false);document.querySelector('#iw').focus({preventScroll:true})")
    p.wait_for_function("document.documentElement.hasAttribute('data-optical-editing')")
    assert not p.evaluate("document.documentElement.hasAttribute('data-softboard')")
    assert p.evaluate("[...document.querySelectorAll('#net .tube-live-core')].every(e=>+getComputedStyle(e).opacity===0)")
    p.locator('#iw').blur();p.wait_for_function("!document.documentElement.hasAttribute('data-optical-editing')")
    assert not errors,errors
    rows.append(dict(engine=engine,width=width,theme=theme,heroPulses=n,lensPulses=2,invalid='no light',zero='no light',reduced='no motion'))
    print(base,'PASS',flush=True);p.close()
  browser.close()
srv.shutdown();(OUT/'optical-handoff.json').write_text(json.dumps(rows,indent=2))
