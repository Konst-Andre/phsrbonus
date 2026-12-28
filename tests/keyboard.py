"""Guard against in-app scroll/blur on iOS-style visual-only keyboard resizing."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json, os, tempfile
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=Path(os.environ.get('PHSR_EVIDENCE_DIR',tempfile.mkdtemp(prefix='phsr-focus-')))
EVIDENCE.mkdir(parents=True,exist_ok=True)
WATCH = """(() => {
  const viewport = new EventTarget();
  viewport.height = window.innerHeight;
  viewport.offsetTop = 0;
  viewport.scale = 1;
  Object.defineProperty(window, 'visualViewport', {configurable: true, value: viewport});
  const scrollBy = window.scrollBy.bind(window);
  window.phsrScriptedScrolls = [];
  window.scrollBy = (options, y) => {
    window.phsrScriptedScrolls.push([document.activeElement.id, options, y]);
    return scrollBy(options, y);
  };
})()"""

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT))
Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/'
cases=[]
with sync_playwright() as p:
    for engine in ('chromium','webkit'):
        browser=getattr(p,engine).launch(executable_path=os.getenv('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
        for width,height in ((320,690),(375,812),(393,852)):
            page=browser.new_page(viewport={'width':width,'height':height},
                                  is_mobile=True,has_touch=True,service_workers='block')
            page.add_init_script(WATCH)
            page.goto(url)
            page.locator('#lenses li').first.wait_for()
            page.evaluate('visualViewport.height=innerHeight') # after viewport meta parsing
            folio_y=page.locator('.dock').bounding_box()['y']
            page.locator('#salary').tap()
            page.locator('#salary').fill('10000')
            layout_height=page.evaluate('document.documentElement.clientHeight')
            page.evaluate("""height => {
              visualViewport.height=Math.round(height*.4);
              visualViewport.dispatchEvent(new Event('resize'));
            }""",height)
            page.wait_for_timeout(220)
            assert page.evaluate('document.documentElement.clientHeight')==layout_height
            assert page.evaluate('document.activeElement.id')=='salary'
            assert page.evaluate('phsrScriptedScrolls')==[],'first visual-only contraction caused script scroll'
            for field in ('tax','otc','iw','salary'):
                page.locator('#'+field).tap()
                page.wait_for_timeout(220)
                assert page.evaluate('document.activeElement.id')==field
                assert page.evaluate('phsrScriptedScrolls')==[],'field switch caused script scroll'
            # Deliberate overlap is the R5 regression: the app moved its header
            # to just above the keyboard. Under a simulated pan R6 must *not*
            # assign either a new viewport offset or a bottom anchor.
            page.evaluate("""() => {
              visualViewport.offsetTop=Math.max(0,document.activeElement.getBoundingClientRect().top-14);
              visualViewport.dispatchEvent(new Event('scroll'));
            }""")
            page.wait_for_timeout(80)
            assert page.locator('.edit-readout').count()==1
            assert page.locator('.brand').evaluate("e=>getComputedStyle(e).opacity")=='1'
            assert page.locator('.form-head .edit-readout').is_visible(),page.evaluate('({h:innerHeight,vv:visualViewport.height,y:visualViewport.offsetTop,flag:document.documentElement.hasAttribute("data-softboard"),field:document.activeElement.id})')
            assert page.locator('.dock .edit-readout').count()==0
            assert page.locator('.form-head .edit-readout .tube').count()>0
            assert abs(page.locator('.dock').bounding_box()['y']-folio_y)<1
            assert page.evaluate('phsrScriptedScrolls')==[]
            page.evaluate("""() => {
              visualViewport.scale=1.15;
              visualViewport.dispatchEvent(new Event('resize'));
              visualViewport.dispatchEvent(new Event('scroll'));
            }""")
            page.wait_for_timeout(220)
            assert page.evaluate('phsrScriptedScrolls')==[] and page.evaluate('document.activeElement.id')=='salary'
            page.wait_for_function("!document.documentElement.hasAttribute('data-softboard') && !document.documentElement.hasAttribute('data-mini-slot')",timeout=1500)
            assert page.locator('.edit-readout:visible').count()==0, 'pinch zoom must not display keyboard fallback'
            # Real application CSS/geometry protection; this test does not stimulate a native OS keyboard.
            zoom=page.locator('meta[name=viewport]').get_attribute('content')
            assert 'maximum-scale=1' in zoom and 'user-scalable=no' in zoom
            assert page.locator('input').evaluate_all("""inputs => inputs.every(input =>
                input.inputMode==='decimal' && parseFloat(getComputedStyle(input).fontSize)>=16)""")
            assert page.locator('#salary').input_value()=='10000'
            assert page.evaluate("Object.keys(localStorage).filter(k=>k!=='phsr_theme')")==[]
            page.close()
            case={'engine':engine,'width':width,'layout_height':layout_height,'manual_scrolls':0,
                  'focus_switches':4,'visual_only_resize':'no document scroll/blur','system_scale_change':'not mistaken for keyboard'}
            cases.append(case); print(json.dumps(case),flush=True)
        browser.close()
server.shutdown()
(EVIDENCE/'keyboard-checks.json').write_text(json.dumps(cases,indent=2))
print('6/6 cases PASS; OS keyboard and native Safari viewport are not simulated.')
