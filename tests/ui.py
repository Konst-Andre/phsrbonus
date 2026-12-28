"""Mobile regression suite; optional PHSR_EVIDENCE_DIR saves synthetic fixture screenshots."""
import json, os, re, tempfile
from functools import partial
from pathlib import Path
from playwright.sync_api import sync_playwright
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
class Server(SimpleHTTPRequestHandler):
 def log_message(self,*args): pass
PROJECT = Path(__file__).resolve().parent.parent
out = Path(os.environ.get('PHSR_EVIDENCE_DIR', tempfile.mkdtemp(prefix='phsr-qa-')))
out.mkdir(parents=True,exist_ok=True)
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Server,directory=str(PROJECT)))
Thread(target=server.serve_forever,daemon=True).start()
root=f'http://127.0.0.1:{server.server_port}/'
strip=lambda s:re.sub(r'\s+','',s)
data=[]
with sync_playwright() as p:
 for k in ('chromium','webkit'):
  b=getattr(p,k).launch(executable_path=os.getenv('PHSR_CHROMIUM_EXECUTABLE') if k=='chromium' else None)
  for edition,name in [('vacuum','38-Mineral-Lens-Refined')]:
   for theme in ('light','dark'):
    for width in (375,320,393):
     page=b.new_page(viewport={'width':width,'height':812 if width!=320 else 690},device_scale_factor=2, is_mobile=True,has_touch=True,color_scheme=theme)
     errors=[]
     requests=[]
     page.on('request', lambda req:requests.append(req.url))
     page.on('pageerror',lambda e:errors.append(str(e)))
     page.goto(root)
     page.wait_for_selector('#lenses li')
     assert all(page.locator('#'+id).input_value()=='' for id in ('salary','otc','iw'))
     page.evaluate('document.fonts.ready')
     def value(element):return strip(page.locator('#'+element).inner_text())
     def readout(): return strip(page.locator('#net').get_attribute('aria-label'))
     assert readout()=='Результатвідсутній'
     assert page.locator('.tube').count()==6 and page.locator('.socket').count()==6
     for id,v in [('salary','10 000'),('iw','100'),('otc','99,99')]:page.locator('#'+id).fill(v)
     page.locator('#otc').blur()
     assert readout()=='2079,00гривень' and value('gross')=='2700,00₴' and value('withheld')=='−621,00₴' and value('panelRate')=='27%'
     assert page.locator('.summary').count()==0
     assert page.locator('.lenses li').count()==6 and page.locator('.lenses li[data-active=true]').count()==2
     assert page.evaluate('document.body.scrollWidth === innerWidth')
     assert page.locator('#clear').bounding_box()['height']>=44 and all(x.bounding_box()['height']>=44 for x in page.locator('input').all())
     assert page.locator('html').get_attribute('data-theme')==theme
     assert 'NixieWire' in page.locator('#salary').evaluate('(e)=>getComputedStyle(e).fontFamily') and 'NixieWire' in page.locator('#gross').evaluate('(e)=>getComputedStyle(e).fontFamily')
     assert page.evaluate("[...document.fonts].some(f=>f.family==='NixieWire' && f.status==='loaded') && document.fonts.check('19px NixieWire','0123456789')")
     page.locator('#salary').focus()
     page.locator('#salary').evaluate('(e)=>e.setSelectionRange(1,1)')
     page.keyboard.press('2')
     assert page.locator('#salary').input_value()=='120 000'
     page.locator('#salary').fill('10 000')
     page.locator('#salary').blur()
     # Allow the delayed lamp ignition to start, then wait for real optical cues to settle.
     page.wait_for_timeout(660)
     page.wait_for_function("!document.querySelector('.nixie-transient,.ui-motion-effect,.ui-motion-veil')",timeout=3500)
     page.screenshot(path=out/f'{k}-{width}-{theme}.png', full_page=False)
     assert all(u.startswith(root) for u in requests), requests
     assert page.evaluate('localStorage.length')==0
     page.locator('#iw').fill('120')
     assert readout()=='Результатвідсутній' and page.locator('#iw').get_attribute('aria-invalid')=='true'
     assert page.locator('#iw').input_value()=='120' and page.locator('#iwError').inner_text()=='Від 0 до 100%'
     assert all(page.locator('#'+id).inner_text()=='—' for id in ('gross','withheld','panelRate'))
     assert page.locator('#lenses li[data-tier="100"]').get_attribute('data-active')=='false'
     page.locator('#iw').fill('100,00');assert readout()=='2079,00гривень'
     assert page.locator('#iw').get_attribute('aria-invalid')=='false'
     page.locator('#iw').fill('99,99');assert readout()=='1848,00гривень'
     page.locator('#otc').fill('94.9');page.locator('#iw').fill('80');assert readout()=='0,00гривень'
     page.locator('#salary').fill('123456789.01');page.locator('#otc').fill('100');page.locator('#iw').fill('100')
     assert readout()=='28518518,26гривень' and page.locator('#gross').evaluate('(e)=>e.clientWidth >= e.scrollWidth') and page.locator('#withheld').evaluate('(e)=>e.clientWidth >= e.scrollWidth')
     assert page.evaluate('document.body.scrollWidth === innerWidth')
     page.locator('#salary').fill('10000')
     page.locator('#tax').fill('25');page.locator('#clear').tap()
     assert readout()=='Результатвідсутній' and page.locator('#tax').input_value()=='25'
     for id,v in [('salary','10000'),('iw','100'),('otc','95')]:page.locator('#'+id).fill(v)
     assert readout()=='1350,00гривень' and page.locator('.lenses li[data-active=true]').count()==2 and 'бонус 3 відсотків, OTC' in page.locator('.lenses li').nth(1).get_attribute('aria-label')
     if width==375:
      for plan,r in [('95.99','3'),('96','6'),('96.99','6'),('97','9'),('97.99','9'),('98','12'),('98.99','12'),('99','12'),('99.99','12'),('100','15')]:
       page.locator('#otc').fill(plan);assert any('бонус '+r+' відсотків, OTC' in l.get_attribute('aria-label') for l in page.locator('.lenses li[data-active=true]').all()),plan
      page.locator('#otc').fill('bad');assert readout()=='Результатвідсутній' and page.locator('#otc').get_attribute('aria-invalid')=='true'
     page.locator('#theme').tap()
     page.wait_for_function('(theme)=>document.documentElement.dataset.theme!==theme',arg=theme,timeout=3500)
     assert page.locator('html').get_attribute('data-theme')!=theme and not errors
     page.reload()
     page.wait_for_selector('#lenses li')
     assert page.locator('html').get_attribute('data-theme')!=theme
     assert all(page.locator('#'+id).input_value()=='' for id in ('salary','otc','iw'))
     assert page.evaluate('Object.keys(localStorage)') == ['phsr_theme']
     assert all(u.startswith(root) for u in requests), requests
     data.append(dict(browser=k,version=b.version,design=edition,theme=theme,width=width,checks='empty, demo, lenses, no overflow, 44px, >100 strict invalid (no clamp), 99.99, zero, clear retains tax, 95, other tier boundaries at 375, invalid at 375, theme, no summary, native input caret with embedded Nixie font loaded, large decimal amount, no JS errors'))
     print(k,b.version,edition,theme,width,'PASS',flush=True)
     page.close()
  b.close()
(out/'qa.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))

server.shutdown()
print('Evidence:',out)
