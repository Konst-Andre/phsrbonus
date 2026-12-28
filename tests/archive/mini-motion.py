"""Readout presentation tests. Visual viewport events below are synthetic, not an iOS keyboard."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json, os, tempfile
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('PHSR_EVIDENCE_DIR') or tempfile.mkdtemp(prefix='phsr-mini-'))
OUT.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT))
Thread(target=server.serve_forever,daemon=True).start()

VV="""const v = new EventTarget(); Object.assign(v,{height:innerHeight,scale:1,offsetTop:0});
Object.defineProperty(window,'visualViewport',{value:v,configurable:true});
window.board=(up)=>{v.height=innerHeight*(up?.55:1);v.dispatchEvent(new Event('resize'))};"""
MINI='.edit-readout:visible'
SELECT="document.querySelector('[data-mini-slot=form] .form-head .edit-readout')"
def fx(page,expr): return page.locator(MINI).evaluate(f'(e)=>{{const a=e.getAnimations()[0]; {expr}}}')
def same(page):
    page.wait_for_function(f"{SELECT}?.dataset.amount===document.querySelector('#net').getAttribute('aria-label')")
    assert page.locator(MINI).count()==1 and page.locator('.dock .edit-readout').count()==0
    assert page.locator(MINI).get_attribute('aria-hidden')=='true'
    assert page.locator('.edit-readout [aria-live],.edit-readout[aria-live]').count()==0
def shot(page,name):
    page.locator('.form-head').screenshot(path=OUT/(name+'.png'),animations='allow')
rows=[]
with sync_playwright() as api:
  for engine in os.environ.get('PHSR_TEST_ENGINES','chromium,webkit').split(','):
    browser=getattr(api,engine).launch(executable_path=os.getenv('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
    for width in (320,375):
      for theme in ('light','dark'):
        page=browser.new_page(viewport=dict(width=width,height=812),is_mobile=True,has_touch=True,color_scheme=theme,service_workers='block')
        errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
        page.add_init_script(VV);page.goto(f'http://127.0.0.1:{server.server_port}/')
        page.locator('#lenses li').first.wait_for()
        page.evaluate('document.fonts.ready')
        for field,value in [('salary','10000'),('otc','98'),('iw','100')]:
            page.locator('#'+field).fill(value)
        page.locator('#iw').blur();page.evaluate('scrollTo(0,0);board(false)');page.wait_for_function("!document.documentElement.hasAttribute('data-optical-editing')")
        page.wait_for_function("!document.documentElement.hasAttribute('data-mini-slot')")
        tag=f'{engine}-{theme}-{width}'
        if width==375: shot(page,tag+'-before')
        page.locator('#iw').focus(); page.evaluate('board(true)');same(page)
        page.wait_for_function(f"{SELECT}?.getAnimations().length===1")
        assert fx(page,"window.saved=a;return a.effect.getTiming().duration") == 2500
        page.locator('#otc').fill('97');same(page)
        assert fx(page,"return a===window.saved"),'editing numeric data restarted the light'
        assert page.locator('.dock .edit-readout').count()==0 and page.locator('.edit-readout').count()==1
        assert page.locator('.brand').evaluate("e=>getComputedStyle(e).opacity")=='1'
        fx(page,'a.currentTime=850;return 0')
        alpha=page.locator(MINI).evaluate('e=>+getComputedStyle(e).opacity')
        assert .10 < alpha < .6,alpha
        if width==375:shot(page,tag+'-warming')
        page.locator('#otc').blur();page.evaluate('board(false)')
        page.wait_for_function(f"{SELECT}?.getAnimations()[0]?.playbackRate<0")
        assert abs(fx(page,'return a.effect.getTiming().duration/Math.abs(a.playbackRate)')-2300)<1
        # Hold the cooling envelope mid-burn and refocus in the same browser
        # frame, independent of interprocess latency during a busy test run.
        q=fx(page,"""a.pause();a.currentTime=1050;document.querySelector('#iw').focus();board(true);
          return new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>{
            const b=e.getAnimations()[0];resolve([b.playbackRate,b.currentTime]);
          })))""")
        assert q[0]>0 and 1000<=q[1]<1500,('refocus jumped to an endpoint',q)
        fx(page,'a.finish()')
        page.wait_for_function(f"{SELECT} && !{SELECT}.getAnimations().length")
        assert page.locator(MINI).evaluate('e=>+getComputedStyle(e).opacity')==1
        if width==375:shot(page,tag+'-lit')
        page.locator('#salary').fill('invalid');same(page)
        assert page.locator(MINI+' .tube:not(.off)').count()==0
        page.locator('#salary').fill('10000');same(page)
        page.locator('#salary').blur(); page.evaluate('board(false)')
        page.wait_for_function(f"{SELECT}?.getAnimations()[0]?.playbackRate<0")
        # Keyboard closed immediately, but the miniature remains to cool.
        assert not page.locator('html').evaluate("e=>e.hasAttribute('data-softboard')")
        fx(page,'a.currentTime=1450')
        if width==375:shot(page,tag+'-cooling')
        page.evaluate("document.querySelector('#clear').click()");same(page)
        assert page.locator(MINI+' .tube:not(.off)').count()==0,'stale sum during fade'
        # Naturally reach the bottom. No stale animation or artwork afterwards.
        page.wait_for_function('!document.documentElement.hasAttribute("data-mini-slot")',timeout=4200)
        assert page.locator('.mini-tubes > *').count()==0
        page.wait_for_function("getComputedStyle(document.querySelector('.brand')).opacity==='1'")
        if width==375:shot(page,tag+'-after')
        # Reduced motion: both opening and closing are immediate, no extra live output.
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function("matchMedia('(prefers-reduced-motion:reduce)').matches")
        page.locator('#salary').focus();page.evaluate('board(true)');same(page)
        assert fx(page,'return !a&&getComputedStyle(e).opacity==="1"'), page.locator(MINI).evaluate("e=>({opacity:getComputedStyle(e).opacity,inline:e.style.opacity,anims:e.getAnimations().map(a=>({rate:a.playbackRate,time:a.currentTime,state:a.playState}))})")
        page.locator('#salary').blur();page.evaluate('board(false)')
        page.wait_for_function('!document.documentElement.hasAttribute("data-mini-slot")',timeout=1100)
        assert not errors,errors
        rows.append(dict(engine=engine,width=width,theme=theme,entryMs=2500/1.15,exitMs=2300,midAlpha=alpha))
        print(tag,'PASS',flush=True);page.close()
    browser.close()
server.shutdown()
(OUT/'mini-motion.json').write_text(json.dumps(rows,indent=2))
