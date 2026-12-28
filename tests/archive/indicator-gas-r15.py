"""R15 actual full-cell gas volume, synchronized with unchanged R14 figures."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from io import BytesIO
from PIL import Image,ImageChops
from playwright.sync_api import sync_playwright
import json,os,tempfile
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('PHSR_EVIDENCE_DIR') or tempfile.mkdtemp(prefix='phsr-gas-r15-'))
OUT.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT))
Thread(target=srv.serve_forever,daemon=True).start()
VIS="""()=>[...document.querySelectorAll('.instrument-indicators .indicator')].map(c=>{const v=c.querySelector('dd'),g=c.querySelector('.indicator-gas'),s=getComputedStyle(v),r=c.getBoundingClientRect(),q=g?.getBoundingClientRect();return{color:s.color,text:v.textContent,shadow:s.textShadow,rect:[r.x,r.y,r.width,r.height],gas:g&&{alpha:+getComputedStyle(g).opacity,filter:getComputedStyle(g).filter,background:getComputedStyle(g).backgroundImage,rect:[q.x,q.y,q.width,q.height],pointer:getComputedStyle(g).pointerEvents,hidden:g.getAttribute('aria-hidden'),z:getComputedStyle(g).zIndex,textZ:s.zIndex}}})"""
SEEK="""t=>{const all=['#net','#lenses','.instrument-indicators'].flatMap(sel=>document.querySelector(sel).getAnimations({subtree:true}));
for(const a of all){a.pause();a.currentTime=t}
const mini=document.querySelector('.edit-readout').getAnimations()[0];if(mini){mini.pause();mini.currentTime=Math.max(0,2500-t*2500/2300)}
}"""
profile=os.getenv('PHSR_IGNITION_PROFILE','natural')
ms={'natural':2900,'rich':3000,'cinema':3100}[profile]
rows=[]
with sync_playwright() as api:
 for engine in os.getenv('PHSR_TEST_ENGINES','chromium,webkit').split(','):
  b=getattr(api,engine).launch(executable_path=os.environ.get('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
  for width in map(int,os.getenv('PHSR_TEST_WIDTHS','320,375').split(',')):
   for theme in os.getenv('PHSR_TEST_THEMES','light,dark').split(','):
    p=b.new_page(viewport={'width':width,'height':812},is_mobile=True,has_touch=True,color_scheme=theme,service_workers='block')
    errs=[];p.on('pageerror',lambda e:errs.append(str(e)))
    p.goto(f'http://127.0.0.1:{srv.server_port}/?ignition={profile}')
    p.wait_for_selector('#lenses li');p.evaluate('document.fonts.ready')
    rest=p.evaluate(VIS)
    # Actual initial fill: only a completed edit can give the cells paid
    # optical gas; during field switches their figures are immediate/cold.
    for key,value in [('salary','10000'),('otc','95'),('iw','98')]:p.locator('#'+key).fill(value)
    assert p.locator('#panelRate').inner_text()=='15%' and not p.locator('.indicator-gas').count()
    p.locator('#iw').blur();p.wait_for_function("document.querySelectorAll('.indicator-gas').length===3")
    p.wait_for_function("[...document.querySelectorAll('.indicator-gas')].every(e=>+getComputedStyle(e).opacity>.04)")
    p.locator('#salary').focus()
    p.wait_for_function("document.documentElement.hasAttribute('data-optical-editing')&&!document.querySelector('.indicator-gas')")
    p.locator('#salary').fill('20000')
    cold=p.evaluate(VIS)
    assert [''.join(x['text'].split()) for x in cold]==['3000,00₴','−690,00₴','15%']
    assert all(x['gas'] is None and x['color']!=r['color'] for x,r in zip(cold,rest))
    assert not p.locator('.indicator .ui-motion-effect').count()
    label=f'{engine}-{theme}-{width}'+('' if profile=='natural' else '-'+profile)
    if width==375:
     p.wait_for_function("getComputedStyle(document.querySelector('.edit-readout')).opacity==='1'",timeout=6000)
     p.screenshot(path=OUT/(label+'-cold.png'))
    p.locator('#salary').blur();p.wait_for_function("document.querySelectorAll('.indicator-gas').length===3")
    timing=p.evaluate("""()=>{let main=document.querySelector('#net .nixie-transient').getAnimations()[0],ds=[...document.querySelectorAll('[data-indicator-handoff]')].map(e=>e.getAnimations()[0]),gs=[...document.querySelectorAll('.indicator-gas')].map(e=>e.getAnimations()[0]);return{duration:[main,...ds,...gs].map(e=>e.effect.getTiming().duration),starts:[...ds,...gs].map(e=>Math.abs((e.startTime??0)-(main.startTime??0))),profiles:[...document.querySelectorAll('[data-indicator-handoff]')].map(e=>e.dataset.indicatorHandoff)}}""")
    assert timing['duration']==[ms]*7 and max(timing['starts'])<100 and timing['profiles']==[profile]*3
    # Let the compositor genuinely paint the optical layer. Seeking a
    # just-created/pending animation can expose computed styles before a
    # composited frame; use actual playback, then freeze its real clock.
    p.wait_for_function("document.querySelector('#net .nixie-transient').getAnimations()[0].currentTime>=1000")
    if width==375:p.screenshot(path=OUT/(label+'-1000ms.png'),animations='allow')
    p.wait_for_function("document.querySelector('#net .nixie-transient').getAnimations()[0].currentTime>=1800")
    p.evaluate("""async()=>{const a=['#net','#lenses','.instrument-indicators','.edit-readout'].flatMap(sel=>document.querySelector(sel).getAnimations({subtree:true}));a.forEach(x=>x.pause());await Promise.all(a.map(x=>x.ready.catch(()=>{})));window.r15Frozen=a.map(x=>[x,x.currentTime]);await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));}""")
    heat=p.evaluate(VIS)
    assert all(h['gas']['alpha']>.25 and h['gas']['filter']=='none' and h['gas']['pointer']=='none' and h['gas']['hidden']=='true' and 'radial-gradient' in h['gas']['background'] for h in heat)
    assert all(h['gas']['textZ']=='2' and h['gas']['z']=='1' and h['color']!=c['color'] for h,c in zip(heat,cold))
    for h,c in zip(heat,cold):
     assert h['rect']==c['rect']
     assert abs(h['gas']['rect'][2]-(h['rect'][2]-2))<.11 and abs(h['gas']['rect'][3]-(h['rect'][3]-2))<.11
    assert not p.locator('.indicator .ui-motion-effect').count()
    # Isolate real gas contribution at this frozen phase: unchanged glyph
    # color, no reconstructed artwork. This is the R14 equivalent (gas off).
    with_gas=p.screenshot(animations='allow')
    p.evaluate("async()=>{document.querySelectorAll('.indicator-gas').forEach(e=>e.style.visibility='hidden');await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}")
    without_gas=p.screenshot(animations='allow')
    p.evaluate("async()=>{document.querySelectorAll('.indicator-gas').forEach(e=>e.style.removeProperty('visibility'));await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}")
    assert p.evaluate(VIS)==heat
    (OUT/(label+'-gas.png')).write_bytes(with_gas);(OUT/(label+'-R14-equivalent.png')).write_bytes(without_gas)
    a,bg=(Image.open(BytesIO(z)).convert('RGB') for z in (with_gas,without_gas))
    changed=[]
    for h in heat:
     x,y,w,hg=h['rect'];crop=(round(x)+2,round(y)+2,round(x+w)-2,round(y+hg)-2)
     diff=ImageChops.difference(a.crop(crop),bg.crop(crop))
     coverage=sum(max(px)>5 for px in diff.getdata())/(diff.width*diff.height)
     assert coverage>.42,(label,coverage,heat)
     changed.append(round(coverage,3))
    # Shared natural stutter is a measurable ebb & recovery in the fill.
    if profile=='natural':
     levels=[]
     for phase in (.54,.61,.67):
      p.evaluate(SEEK,ms*phase);levels.append([x['gas']['alpha'] for x in p.evaluate(VIS)])
     assert all(a-b>.04 and c-b>.04 for a,b,c in zip(*levels)),levels
    p.evaluate("()=>{for(const [a,t] of window.r15Frozen){a.currentTime=t;a.play()}}")
    p.wait_for_function("document.querySelector('#net .nixie-transient').getAnimations()[0].currentTime>=2500")
    if width==375:p.screenshot(path=OUT/(label+'-2500ms.png'),animations='allow')
    # Actual current input on refocus cancels gas layer and glyph warmth.
    p.locator('#salary').focus();p.wait_for_function("document.documentElement.hasAttribute('data-optical-editing')&&!document.querySelector('.indicator-gas')")
    assert all(x['gas'] is None and x['color']==c['color'] and x['text']==c['text'] for x,c in zip(p.evaluate(VIS),cold))
    p.locator('#salary').fill('bad');p.locator('#salary').blur()
    p.wait_for_function("!document.documentElement.hasAttribute('data-optical-editing')")
    assert not p.locator('.indicator-gas').count() and p.locator('#gross').inner_text()=='—'
    p.locator('#salary').fill('20000');p.locator('#otc').fill('94');p.locator('#iw').fill('93');p.locator('#iw').blur()
    p.wait_for_function("!document.documentElement.hasAttribute('data-optical-editing')")
    assert p.locator('#panelRate').inner_text()=='0%' and not p.locator('.indicator-gas').count()
    # Natural completion returns to original neutral cell, no residual layer.
    p.locator('#otc').fill('95');p.locator('#iw').fill('98');p.locator('#iw').blur()
    p.wait_for_function("document.querySelectorAll('.indicator-gas').length===3")
    p.wait_for_function("!document.querySelector('.indicator-gas')",timeout=5500)
    assert all(x['gas'] is None and x['color']==r['color'] and x['shadow']==r['shadow'] for x,r in zip(p.evaluate(VIS),rest))
    if width==375:p.screenshot(path=OUT/(label+'-settled.png'))
    p.emulate_media(reduced_motion='reduce');p.wait_for_function("matchMedia('(prefers-reduced-motion:reduce)').matches")
    p.locator('#salary').fill('30000');p.locator('#salary').blur();p.wait_for_function("!document.documentElement.hasAttribute('data-optical-editing')")
    assert not p.locator('.indicator-gas,[data-indicator-handoff]').count() and not errs,errs
    rows.append(dict(engine=engine,width=width,theme=theme,profile=profile,timing=timing,coverage=changed,heat=heat))
    print(label,'PASS area=',changed,'time=',timing['starts'],flush=True);p.close()
  b.close()
srv.shutdown();(OUT/'indicator-gas-r15.json').write_text(json.dumps(rows,indent=2))
