"""Three real etched readouts share the lamp handoff, including salary-only edits."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright
import json,os,tempfile
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('PHSR_EVIDENCE_DIR') or tempfile.mkdtemp(prefix='phsr-indicators-r14-'))
OUT.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT))
Thread(target=srv.serve_forever,daemon=True).start()
SEL='.instrument-indicators .indicator dd'
VIS="""()=>[...document.querySelectorAll('.instrument-indicators .indicator dd')].map(e=>{
 const s=getComputedStyle(e),r=e.getBoundingClientRect();return {color:s.color,shadow:s.textShadow,text:e.textContent,
  rect:[r.x,r.y,r.width,r.height],effect:e.getAnimations().length,profile:e.dataset.indicatorHandoff||null};})"""
profile=os.environ.get('PHSR_IGNITION_PROFILE','natural')
duration={'natural':2900,'rich':3000,'cinema':3100}[profile]
rows=[]
with sync_playwright() as api:
 for engine in os.environ.get('PHSR_TEST_ENGINES','chromium,webkit').split(','):
  b=getattr(api,engine).launch(executable_path=os.environ.get('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
  for width in map(int,os.environ.get('PHSR_TEST_WIDTHS','320,375').split(',')):
   for theme in os.environ.get('PHSR_TEST_THEMES','light,dark').split(','):
    p=b.new_page(viewport={'width':width,'height':812},is_mobile=True,has_touch=True,color_scheme=theme,service_workers='block')
    errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    p.goto(f'http://127.0.0.1:{srv.server_port}/?ignition={profile}')
    p.wait_for_selector('#lenses li');p.evaluate('document.fonts.ready')
    p.evaluate("""()=>{for(const [id,v] of Object.entries({salary:'10000',otc:'95',iw:'98'})){const e=document.getElementById(id);e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}}""")
    assert p.locator('#panelRate').inner_text()=='15%'
    rest=p.evaluate(VIS)
    p.locator('#salary').focus()
    p.wait_for_function("document.documentElement.hasAttribute('data-optical-editing')")
    assert not p.locator('.indicator .ui-motion-effect').count()
    p.locator('#salary').fill('20000')
    # The values change immediately; all three actual figures enter cold
    # optical material, even though the combined bonus rate did not change.
    cold=p.evaluate(VIS)
    assert ''.join(cold[0]['text'].split())=='3000,00₴'
    assert ''.join(cold[1]['text'].split())=='−690,00₴'
    assert cold[2]['text']=='15%'
    assert all(c['color']!=r['color'] and not c['effect'] and c['shadow']=='none' for c,r in zip(cold,rest))
    assert not p.locator('.indicator .ui-motion-effect').count()
    assert p.locator('#net .tube-live-core').evaluate_all("es=>es.every(e=>+getComputedStyle(e).opacity===0)")
    label=f'{engine}-{theme}-{width}'+('' if profile=='natural' else '-'+profile)
    if width==375:
     p.wait_for_function("getComputedStyle(document.querySelector('.edit-readout')).opacity==='1'",timeout=6500)
     p.screenshot(path=OUT/(label+'-indicator-edit.png'))
    p.locator('#salary').blur()
    p.wait_for_function("name=>[...document.querySelectorAll('[data-indicator-handoff]')].filter(e=>e.dataset.indicatorHandoff===name).length===3",arg=profile)
    assert p.locator('#net .nixie-transient[data-handoff]').count()>0
    timing=p.evaluate("""()=>{const main=document.querySelector('#net .nixie-transient').getAnimations()[0],
      a=[...document.querySelectorAll('[data-indicator-handoff]')].map(e=>e.getAnimations()[0]);
      return {main:main.effect.getTiming().duration,cells:a.map(e=>e.effect.getTiming().duration),difference:a.map(e=>Math.abs((e.startTime??0)-(main.startTime??0)))};}""")
    assert timing['main']==duration and timing['cells']==[duration]*3
    assert max(timing['difference'])<100,timing
    # Seek the existing lamps and real text clock together, to avoid
    # capture latency changing the phase. No cloned digits or ceramic overlay.
    p.evaluate("""t=>{const a=['#net','#lenses','.instrument-indicators'].flatMap(selector=>document.querySelector(selector).getAnimations({subtree:true}));
      for(const fx of a){fx.pause();fx.currentTime=t;}
      const mini=document.querySelector('.edit-readout').getAnimations()[0];
      if(mini){mini.pause();mini.currentTime=Math.max(0,2500-t*2500/2300)}
    }""",duration*.74)
    hot=p.evaluate(VIS)
    assert all(h['color']!=c['color'] and h['shadow']!='none' and h['effect']==1 for h,c in zip(hot,cold)),hot
    assert [h['rect'] for h in hot]==[c['rect'] for c in cold]
    assert not p.locator('.indicator .ui-motion-effect').count()
    if width==375:p.screenshot(path=OUT/(label+'-indicator-heat.png'),animations='allow')
    # Repeat a focus during warming: cancel all three, keep current values.
    p.locator('#salary').focus()
    p.wait_for_function("document.documentElement.hasAttribute('data-optical-editing')&&!document.querySelector('[data-indicator-handoff]')")
    assert all(s['color']==c['color'] and s['text']==c['text'] and not s['effect'] for s,c in zip(p.evaluate(VIS),cold))
    p.locator('#salary').fill('bad')
    assert p.locator('#salary').get_attribute('aria-invalid')=='true'
    assert all(x['text']=='—' for x in p.evaluate(VIS))
    p.locator('#salary').blur()
    p.wait_for_function("!document.documentElement.hasAttribute('data-optical-editing')")
    assert not p.locator('[data-indicator-handoff]').count() and not p.locator('.indicator .ui-motion-effect').count()
    # Valid zero is readable, never emits a paid/amber cue.
    p.locator('#salary').fill('20000');p.locator('#otc').fill('94');p.locator('#iw').fill('93')
    p.locator('#iw').blur();p.wait_for_function("!document.documentElement.hasAttribute('data-optical-editing')")
    assert p.locator('#panelRate').inner_text()=='0%' and not p.locator('[data-indicator-handoff]').count()
    # Reduced-motion instant normal figure material, including a paid exit.
    p.emulate_media(reduced_motion='reduce');p.wait_for_function("matchMedia('(prefers-reduced-motion:reduce)').matches")
    p.locator('#otc').fill('95');p.locator('#iw').fill('98');p.locator('#iw').blur()
    p.wait_for_function("!document.documentElement.hasAttribute('data-optical-editing')")
    final=p.evaluate(VIS)
    assert p.locator('#panelRate').inner_text()=='15%'
    assert all(not f['effect'] and f['color']==r['color'] and f['shadow']==r['shadow'] for f,r in zip(final,rest))
    assert not p.locator('[data-indicator-handoff],[data-ignition-pending]').count()
    assert not errors,errors
    rows.append(dict(engine=engine,width=width,theme=theme,profile=profile,timing=timing,cold=cold,heat=hot,rest=rest))
    print(label,'PASS',timing,flush=True);p.close()
  b.close()
srv.shutdown();(OUT/'indicator-handoff-r14.json').write_text(json.dumps(rows,indent=2))
