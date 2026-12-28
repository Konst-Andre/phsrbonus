"""R12/R13 measured mesh→gas→cathode profiles using the actual renderer.
Seek real WAAPI clocks for deterministic samples (not physical iPhone FPS).
Test all three URL variants, both themes, multiple amounts and both widths.
"""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json,os,tempfile
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('PHSR_EVIDENCE_DIR') or tempfile.mkdtemp(prefix='phsr-ignition-r13-'))
OUT.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT))
Thread(target=srv.serve_forever,daemon=True).start()
# Expected review contract: independently sample each distinct local trough.
PROFILES={
 'natural':(2900,[(.17,.23,.30),(.36,.43,.49),(.54,.61,.67),(.74,.81,.88)]),
 'rich':(3000,[(.14,.20,.25),(.28,.34,.39),(.43,.49,.54),(.58,.64,.70),(.75,.81,.88)]),
 'cinema':(3100,[(.11,.16,.20),(.23,.29,.33),(.37,.43,.47),(.51,.56,.61),(.64,.70,.74),(.78,.83,.89)])
}
MEASURE="""t=>{
 const root=document.querySelector('#net'),lamp=root.querySelector('.tube:not(.off)');
 const lenses=[...document.querySelectorAll('#lenses li[data-active=true] .lens')];
 const minib=document.querySelector('.edit-readout');
 const animations=[...root.getAnimations({subtree:true}),...lenses.flatMap(e=>e.getAnimations({subtree:true}))];
 for(const a of animations){a.pause();a.currentTime=t;}
 const ma=minib.getAnimations()[0];if(ma){ma.pause();ma.currentTime=Math.max(0,2500-t*2500/2300)}
 const v=e=>e?+getComputedStyle(e).opacity:null;
 const stats=e=>({mesh:v(e.querySelector('.mesh-reflection')),gas:v(e.querySelector('.discharge')),transient:v(e.querySelector('.discharge-core')),wire:v(e.querySelector('.tube-live-core')),halo:v(e.querySelector('.tube-live-halo,.lens-filament-halo')),body:v(e.querySelector('.tube-live-gas')),cold:v(e.querySelector('.tube-cold-wire')),partial:e.querySelector('.discharge-core')&&getComputedStyle(e.querySelector('.discharge-core')).strokeDasharray});
 return {t,mini:v(minib),lamp:stats(lamp),lenses:lenses.map(stats),actual:animations.length};
}"""
rows=[]
with sync_playwright() as api:
 for engine in os.environ.get('PHSR_TEST_ENGINES','chromium,webkit').split(','):
  b=getattr(api,engine).launch(executable_path=os.environ.get('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
  for profile,(duration,marks) in PROFILES.items():
   for width in map(int,os.environ.get('PHSR_TEST_WIDTHS','320,375').split(',')):
    for theme in os.environ.get('PHSR_TEST_THEMES','light,dark').split(','):
     p=b.new_page(viewport={'width':width,'height':812},is_mobile=True,has_touch=True,color_scheme=theme,service_workers='block')
     errs=[];p.on('pageerror',lambda e:errs.append(str(e)))
     # Most profiles exercised with explicit URL; natural also tests default.
     query='' if profile=='natural' and width==320 else '?ignition='+profile
     p.goto(f'http://127.0.0.1:{srv.server_port}/{query}')
     p.wait_for_selector('#lenses li');p.evaluate('document.fonts.ready')
     # Distinct valid amounts. One- and two-digit plate rates are both active.
     salary='10000' if width==320 else ('38000' if theme=='light' else '90000')
     p.evaluate("""salary=>{for(const [id,v] of Object.entries({salary,otc:'95',iw:'98'})){let e=document.getElementById(id);e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}document.querySelector('#iw').focus({preventScroll:true});}""",salary)
     p.wait_for_function("document.documentElement.hasAttribute('data-optical-editing') && document.documentElement.dataset.miniSlot==='form'")
     p.wait_for_function("getComputedStyle(document.querySelector('.edit-readout')).opacity==='1'",timeout=6000)
     assert p.locator('.mini-label').count()==0
     assert p.locator('.dock .edit-readout').count()==0
     assert p.locator('.edit-readout').get_attribute('aria-hidden')=='true'
     assert p.evaluate("[...document.querySelectorAll('#net .tube-live-core')].every(e=>+getComputedStyle(e).opacity===0)")
     assert p.locator('.nixie-transient').count()==0
     amount=p.locator('#net').get_attribute('aria-label')
     assert p.locator('.edit-readout').get_attribute('data-amount')==amount
     assert p.locator('.mini-tubes').evaluate("e=>e.getBoundingClientRect().right<=document.querySelector('#clear').getBoundingClientRect().left")
     p.locator('#iw').blur()
     p.wait_for_function("document.querySelectorAll('#lenses .nixie-transient[data-handoff]').length===2")
     assert p.evaluate("v=>[...document.querySelectorAll('#net .nixie-transient,#lenses .nixie-transient')].every(e=>e.dataset.ignitionProfile===v.name&&e.getAnimations()[0].effect.getTiming().duration===v.ms)",{'name':profile,'ms':duration})
     assert abs(p.evaluate("(()=>{let a=document.querySelector('.edit-readout').getAnimations()[0];return a.effect.getTiming().duration/Math.abs(a.playbackRate)})()")-2300)<1
     label=f'{engine}-{profile}-{theme}-{width}'
     times=sorted(set([0,300,520,1100,1798,2300,duration-20]+[round(offset*duration,1) for m in marks for offset in m]))
     samples=[];by={}
     pair_times={round(v*duration,1) for m in marks for v in m[:2]} if os.environ.get('PHSR_CAPTURE_STUTTERS')=='1' else set()
     for t in times:
      sample=p.evaluate(MEASURE,t);samples.append(sample);by[t]=sample
      if width==375 and (t in (0,520,1100,1798,2300,duration-20) or t in pair_times):
       p.screenshot(path=OUT/(label+f'-{int(t):04d}.png'),animations='allow')
     # Mesh catches nearby light before steady numeric wire or broad glass.
     assert by[0]['lamp']['wire']<.01
     assert by[300]['lamp']['mesh']>.04 and by[300]['lamp']['wire']<.01 and by[300]['lamp']['body']<.01
     assert by[520]['lamp']['mesh']>.10 and by[520]['lamp']['wire']<.02 and by[520]['lamp']['body']<.01
     assert by[2300]['mini']<.03 and by[2300]['lamp']['wire']<.9
     assert by[duration-20]['lamp']['wire']>.97
     assert by[1100]['lamp']['partial']!=by[duration-20]['lamp']['partial']
     assert all(by[duration-20]['lenses'][i]['halo']>.8 for i in range(2))
     # Each scheduled hesitation must have a measurable fall AND recovery
     # in at least one physical/illuminated layer, in actual computed style.
     dips=[]
     for x,y,z in marks:
      a,c,d=[by[round(v*duration,1)] for v in (x,y,z)]
      contrasts={key:min(a['lamp'][key]-c['lamp'][key],d['lamp'][key]-c['lamp'][key]) for key in ('mesh','gas','transient','wire','halo')}
      strongest=max(contrasts.values())
      assert strongest>.023,(label,(x,y,z),contrasts)
      assert all(c['lamp'][k]>=0 for k in ('mesh','gas','wire'))
      # The positive lenses share the same bounded phase timing.
      for i in range(2):
       score=max(min(a['lenses'][i][key]-c['lenses'][i][key],d['lenses'][i][key]-c['lenses'][i][key]) for key in ('mesh','gas','transient','halo'))
       assert score>.017,(label,i,(x,y,z),score)
      dips.append(round(strongest,3))
     assert len(dips)==len(marks) and len(dips)/(duration/1000)<3
     # A new editor cancels the old effects and restores dormant selected
     # digits immediately, without relocating the miniature.
     p.evaluate("document.querySelector('#iw').focus({preventScroll:true})")
     p.wait_for_function("document.documentElement.hasAttribute('data-optical-editing')&&!document.querySelector('.nixie-transient')")
     assert p.evaluate("[...document.querySelectorAll('#net .tube-live-core')].every(e=>+getComputedStyle(e).opacity===0)")
     p.emulate_media(reduced_motion='reduce')
     p.wait_for_function("matchMedia('(prefers-reduced-motion:reduce)').matches")
     p.locator('#iw').blur()
     p.wait_for_function("!document.documentElement.hasAttribute('data-optical-editing')&&!document.documentElement.hasAttribute('data-mini-slot')")
     assert p.locator('.nixie-transient').count()==0 and not errs,errs
     assert p.evaluate("Object.keys(localStorage).every(k=>k!=='ignition')")
     rows.append(dict(engine=engine,width=width,theme=theme,profile=profile,duration=duration,dips=dips,samples=samples))
     print(label,'PASS',dips,flush=True);p.close()
  b.close()
srv.shutdown();(OUT/'ignition-r13.json').write_text(json.dumps(rows,indent=2))
