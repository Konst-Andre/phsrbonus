"""R4 optics: actual mobile UI entry point; optional images in PHSR_OPTICS_OUT."""
import os
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
ART = os.getenv('PHSR_OPTICS_OUT')
if ART:
    ART = Path(ART)
    ART.mkdir(parents=True, exist_ok=True)

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_): pass

def check(page, engine, theme, width):
    errors=[]
    page.on('pageerror',lambda exc: errors.append(str(exc)))
    page.wait_for_selector('#lenses li');page.evaluate('document.fonts.ready')
    page.wait_for_function("document.visibilityState==='visible' && document.readyState==='complete' && document.documentElement.hasAttribute('data-ui-motion-state')")
    net=page.locator('#net')
    assert net.get_attribute('aria-label')=='Результат відсутній'
    page.evaluate("""() => { for(const [id,x] of Object.entries({salary:'10000',otc:'98',iw:'100'})){
        const e=document.getElementById(id);e.value=x;e.dispatchEvent(new Event('input',{bubbles:true})); }
        window.scrollTo(0,0); }""")
    assert ''.join(net.get_attribute('aria-label').split())=='2079,00гривень'
    page.wait_for_function("document.querySelectorAll('#net .mesh-reflection').length===6",timeout=4000)
    page.evaluate("""() => { for (const g of document.querySelectorAll('.nixie-transient'))
       for (const a of g.getAnimations()){a.pause();const t=a.effect.getTiming();a.currentTime=t.delay+t.duration*.43;} }""")
    page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
    assert net.locator('.nixie-transient ellipse,.nixie-transient rect').count()==0
    assert net.locator('svg.tube:not(.off) .mesh-face').count()==6
    assert net.locator('.hardware-mark[aria-hidden=true] svg').count()==2
    assert page.locator('.lenses li[data-active=true]').count()==2
    assert page.evaluate(r"""() => [...document.querySelectorAll('.nixie-transient')].every(top=>{
      const refs=[top.getAttribute('clip-path'),top.querySelector('.mesh-reflection').getAttribute('mask')];
      return refs.every(s=> {const m=s.match(/^url\(#(.+)\)$/);return m && document.getElementById(m[1]);}) &&
        !!top.querySelector('.discharge-core') &&
        [...top.querySelectorAll('.discharge-core')].every((e,i)=> e.getAttribute('transform')===
            top.closest('svg').querySelectorAll(':scope>g[stroke-linecap]')[i].getAttribute('transform'));})""")
    # The glyph itself, including its line width, has air to the *inner* glass,
    # not just the outer ceramic ring. Sample path geometry, not a broad bbox.
    clearance=page.evaluate("""() => [...document.querySelectorAll('.lenses li:nth-last-child(-n+2) .lens')].map(svg=>{
      let r=0;for(const g of svg.querySelectorAll(':scope>g[stroke-linecap]')){
        const p=g.lastElementChild,m=g.transform.baseVal.consolidate().matrix;
        for(let i=0;i<=100;i++){const q=p.getPointAtLength(p.getTotalLength()*i/100).matrixTransform(m);
          r=Math.max(r,Math.hypot(q.x-32,q.y-32)+(parseFloat(p.getAttribute('stroke-width'))/2)*m.a);}}
      return 24.7-r;})""")
    assert len(clearance)==2 and min(clearance)>3.6, clearance
    assert page.evaluate('document.documentElement.scrollWidth===innerWidth')
    tag=f'{engine}-{theme}-{width}'
    if ART and width==375:page.screenshot(path=ART / (tag+'-peak.png'), full_page=True)
    page.evaluate("for(const el of document.querySelectorAll('.nixie-transient')) for(const a of el.getAnimations()) a.finish()")
    page.wait_for_function("!document.querySelector('#net .nixie-transient')")
    assert not page.locator('mask[id^=nixie-catch]').count()
    if ART and width==375:page.screenshot(path=ART/(tag+'-settled.png'), full_page=True)
    page.emulate_media(reduced_motion='reduce')
    page.locator('#salary').fill('10100')
    page.wait_for_timeout(700)
    assert net.get_attribute('aria-label')!='Результат відсутній'
    assert not page.locator('.nixie-transient').count()
    page.locator('#clear').focus(); page.keyboard.press('Enter')
    assert page.evaluate("document.activeElement.id==='clear'")
    assert net.get_attribute('aria-label')=='Результат відсутній'
    assert not errors,errors
    print(f'{tag}: PASS (12/15 clearance {clearance[0]:.1f}/{clearance[1]:.1f} SVG units)',flush=True)

if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT))
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            for eng in ('webkit','chromium'):
                b=getattr(pw,eng).launch(executable_path=os.environ.get('PHSR_CHROMIUM_EXECUTABLE') if eng=='chromium' else None)
                for theme in ('light','dark'):
                    for width in (375,320,393):
                        page=b.new_page(viewport={'width':width,'height':812},device_scale_factor=2,is_mobile=True,has_touch=True,color_scheme=theme)
                        page.goto(f'http://127.0.0.1:{server.server_port}/');check(page,eng,theme,width);page.close()
                b.close()
    finally:server.shutdown()
