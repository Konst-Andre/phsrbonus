"""Check actual default lamp motion, not a mocked renderer or forced replay."""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parent.parent
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*_): pass

def test(page):
    count=".nixie-transient"
    net=page.locator('#net')
    def fill_batch(values):
        # The app's input listeners execute synchronously for every change.
        page.evaluate("""v=>{for(const [id,x] of Object.entries(v)){const e=document.getElementById(id);
          e.value=x;e.dispatchEvent(new Event('input',{bubbles:true}));}}""", values)
    def cleared():
        page.wait_for_function("!document.querySelector('.nixie-transient')",timeout=3500)
    page.wait_for_selector('#lenses li')
    page.wait_for_function("document.visibilityState==='visible' && document.readyState==='complete'")
    page.evaluate('document.fonts.ready')
    # installUIMotion runs after the renderer's initial update.
    page.wait_for_function("document.documentElement.hasAttribute('data-ui-motion-state')")
    page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
    box=net.bounding_box()
    fill_batch({'salary':'10000','otc':'99.99','iw':'100'})
    assert '2' in net.get_attribute('aria-label') and '079' in net.get_attribute('aria-label')
    page.wait_for_function("document.querySelectorAll('#net .nixie-transient').length===6")
    assert page.locator('#lenses .nixie-transient').count()==2
    live=page.evaluate("""() => [...document.querySelectorAll('.nixie-transient')].map(g=>g.getAnimations()[0]?.effect.getTiming().duration)""")
    expected=2500
    assert len(live)==8 and all(t==expected for t in live)
    assert net.bounding_box()==box and page.evaluate('document.body.scrollWidth===innerWidth')
    cleared()
    # 100% and 100.0% pay the same, so even currently active lenses must stay calm.
    fill_batch({'iw':'100.0'});page.wait_for_timeout(250)
    assert not page.locator(count).count()
    # Difference of a single cent: only the changed decimal tube is animated.
    fill_batch({'salary':'10000.05'})
    page.wait_for_selector('#net .tube.mini .nixie-transient',state='attached')
    assert page.locator('#net .nixie-transient').count()==1 and not page.locator('#lenses .nixie-transient').count()
    # Aborting via edit immediately invalidates displayed values and all light.
    fill_batch({'salary':'wrong'});assert net.get_attribute('aria-label')=='Результат відсутній'
    assert not page.locator(count).count()
    fill_batch({'salary':'10000','iw':'90','otc':'94.99'});page.wait_for_timeout(250)
    assert '0,00' in net.get_attribute('aria-label') and not page.locator(count).count()
    # A valid change made offscreen must ignite when its result comes into view.
    # Simulate the reduced visible area, not an actual iPhone keyboard.
    page.set_viewport_size({'width':int(page.evaluate('innerWidth')),'height':385})
    page.evaluate("document.body.style.paddingBottom='600px';scrollTo(0,440)")
    page.wait_for_function("document.querySelector('#net').getBoundingClientRect().bottom<=0")
    fill_batch({'otc':'95'})
    page.wait_for_timeout(700)
    assert not page.locator('#net .nixie-transient').count()
    fill_batch({'otc':'95.00'})  # identical result was not yet shown
    page.wait_for_timeout(700)
    page.evaluate("scrollTo(0,0)")
    page.wait_for_function("!!document.querySelector('#net .nixie-transient')")
    page.evaluate("document.body.style.paddingBottom=''")
    page.set_viewport_size({'width':int(page.evaluate('innerWidth')),'height':812})
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function("matchMedia('(prefers-reduced-motion:reduce)').matches")
    fill_batch({'otc':'100'});page.wait_for_timeout(400)
    assert not page.locator(count).count() and '155' in net.get_attribute('aria-label')
    assert page.locator('#lenses li:first-child .nixie-transient').count()==0
    assert net.bounding_box()==box

if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(ROOT)))
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as engines:
            for name in os.getenv('PHSR_TEST_ENGINES','chromium,webkit').split(','):
                b=getattr(engines,name).launch(executable_path=os.getenv('PHSR_CHROMIUM_EXECUTABLE') if name=='chromium' else None)
                for theme in ['light','dark']:
                    for width in [320,375,393]:
                        p=b.new_page(viewport={'width':width,'height':812},color_scheme=theme,is_mobile=True,has_touch=True)
                        p.goto('http://127.0.0.1:'+str(server.server_port)+'/');test(p);p.close()
                        print(name,theme,width,'PASS',flush=True)
                b.close()
    finally:
        server.shutdown()
