"""Static lens blur is gated without changing active/rapid-reselect semantics.
Run: python tools/bootstrap-browser-tests.py -- python tests/inactive-optics-r9.py
Not a test of elastic overscroll on physical iOS.
"""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args): pass

def fill(page, values):
    page.evaluate("""values=>['salary','tax','otc','iw'].forEach((id,i)=>{
      const field=document.getElementById(id);
      field.value=values[i];
      field.dispatchEvent(new Event('input',{bubbles:true}));
    })""",values)

srv = ThreadingHTTPServer(('127.0.0.1',0), partial(Quiet,directory=str(ROOT)))
Thread(target=srv.serve_forever,daemon=True).start()
try:
    with sync_playwright() as pw:
        for engine in ('webkit','chromium'):
            browser=getattr(pw,engine).launch(executable_path=os.environ.get('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
            for motion in ('reduce','no-preference'):
                page=browser.new_page(viewport={'width':375,'height':812},is_mobile=True,has_touch=True,reduced_motion=motion,service_workers='block')
                page.goto(f'http://127.0.0.1:{srv.server_port}/')
                paths=page.locator('.lens-filament-halo path')
                active=page.locator('.lens-filament-halo path[filter]')
                page.wait_for_function("document.querySelectorAll('#lenses li').length===6")
                assert paths.count()==8 and active.count()==0
                fill(page,['10000','23','100','98'])
                assert active.count()==4
                page.wait_for_timeout(400)
                # Observe synchronously in WebKit; no false failures under a slow runner.
                counts=page.evaluate("""()=>{
                  const nodes=()=>Array.from(document.querySelectorAll('li[data-tier="100"] .lens-filament-halo path'));
                  const originals=nodes(), field=document.getElementById('otc');
                  field.value='97';field.dispatchEvent(new Event('input',{bubbles:true}));
                  const after=nodes().filter(p=>p.hasAttribute('filter')).length;
                  field.value='100';field.dispatchEvent(new Event('input',{bubbles:true}));
                  return {after, retained:nodes().every((n,i)=>n===originals[i])};
                }""")
                assert counts=={'after':0 if motion=='reduce' else 2,'retained':True}, counts
                page.wait_for_timeout(425)
                assert active.count()==4
                fill(page,['','23','',''])
                page.wait_for_function("!document.querySelector('.lens-filament-halo path[filter]')")
                assert paths.count()==8
                print(f'{engine} · {motion}: 0/8 at rest, 4/8 on, supported fade, fast reselect and clear PASS',flush=True)
                page.close()
            browser.close()
finally:
    srv.shutdown()
