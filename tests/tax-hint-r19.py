"""Editable default hint must never silently turn blank input into a tax calculation."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import os, json, tempfile
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
out=Path(os.environ.get('PHSR_EVIDENCE_DIR') or tempfile.mkdtemp(prefix='tax-hint-'));out.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=root))
Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/'
report=[]
with sync_playwright() as p:
 for engine in ('chromium','webkit'):
  b=getattr(p,engine).launch(executable_path=os.getenv('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
  for width in (320,375):
   for theme in ('light','dark'):
    page=b.new_page(viewport={'width':width,'height':812},is_mobile=True,has_touch=True,color_scheme=theme,reduced_motion='reduce')
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(url);page.wait_for_selector('#lenses li')
    tax=page.locator('#tax');assert tax.input_value()=='23'
    assert tax.get_attribute('placeholder')=='Типово 23'
    assert '23%' in page.locator('#taxUnit').text_content()
    for id,val in [('salary','10000'),('otc','100'),('iw','100')]:page.locator('#'+id).fill(val)
    tax.fill('');tax.blur()
    assert tax.input_value()=='' and page.locator('#panelRate').inner_text()=='—'
    assert page.locator('#taxError').inner_text()=='' and page.locator('.phsr-toast').is_hidden()
    page.screenshot(path=out/f'{engine}-{theme}-{width}.png',full_page=True)
    for val,expected in [('0','3000,00гривень'),('25','2250,00гривень')]:
      tax.fill(val);tax.blur();assert ''.join(page.locator('#net').get_attribute('aria-label').split())==expected
    tax.fill('')
    page.locator('#clear').click()
    assert tax.input_value()==''
    assert page.evaluate("Object.keys(localStorage).filter(k=>k!=='phsr_theme')")==[]
    page.reload();page.wait_for_selector('#lenses li');assert tax.input_value()=='23' and not errors
    report.append({'engine':engine,'theme':theme,'width':width})
    print(engine,theme,width,'PASS',flush=True);page.close()
  b.close()
server.shutdown()
(out/'qa.json').write_text(json.dumps(report,indent=2))
