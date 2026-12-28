"""Stress optical handoff at largest supported valid amount, no text fallback."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json,os,tempfile
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('PHSR_EVIDENCE_DIR') or tempfile.mkdtemp(prefix='phsr-dense-r13-'))
OUT.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT))
Thread(target=srv.serve_forever,daemon=True).start()
rows=[]
with sync_playwright() as api:
 for engine in ('chromium','webkit'):
  b=getattr(api,engine).launch(executable_path=os.environ.get('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
  for width,theme in ((320,'light'),(375,'dark')):
   p=b.new_page(viewport={'width':width,'height':812},is_mobile=True,has_touch=True,color_scheme=theme,service_workers='block')
   errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
   p.goto(f'http://127.0.0.1:{srv.server_port}/?ignition=cinema')
   p.wait_for_selector('#lenses li');p.evaluate('document.fonts.ready')
   p.evaluate("""()=>{for(const [id,v] of Object.entries({salary:'1000000000',otc:'100',iw:'100'})){const e=document.getElementById(id);e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}document.querySelector('#iw').focus({preventScroll:true});}""")
   p.wait_for_function("document.documentElement.hasAttribute('data-optical-editing')")
   p.wait_for_function("getComputedStyle(document.querySelector('.edit-readout')).opacity==='1'",timeout=6500)
   assert p.locator('#net .tube:not(.off)').count()==11
   assert p.locator('.edit-readout .tube:not(.off)').count()==11
   assert p.locator('#net .numeric,.edit-readout .numeric').count()==0
   assert ''.join(p.locator('#net').get_attribute('aria-label').split())=='231000000,00гривень'
   assert p.locator('.edit-readout').get_attribute('data-amount')==p.locator('#net').get_attribute('aria-label')
   assert p.evaluate("[...document.querySelectorAll('#net .tube-live-core')].every(e=>+getComputedStyle(e).opacity===0)")
   assert p.evaluate("""()=>{const r=document.querySelector('#net').getBoundingClientRect(),m=document.querySelector('.edit-readout').getBoundingClientRect(),clear=document.querySelector('#clear').getBoundingClientRect();return [...document.querySelectorAll('#net .socket')].every(e=>{const q=e.getBoundingClientRect();return q.width>0&&q.left>=r.left-1&&q.right<=r.right+1})&&[...document.querySelectorAll('.edit-readout .socket,.edit-readout .hardware-mark')].every(e=>{const q=e.getBoundingClientRect();return q.width>0&&q.left>=m.left-1&&q.right<=clear.left+1})}""")
   stamp=f'{engine}-{theme}-{width}'
   p.screenshot(path=OUT/(stamp+'-dense-edit.png'))
   p.locator('#iw').blur()
   p.wait_for_function("document.querySelectorAll('#net .nixie-transient[data-handoff]').length===11")
   assert p.evaluate("[...document.querySelectorAll('#net .nixie-transient')].every(e=>e.dataset.ignitionProfile==='cinema'&&e.getAnimations()[0].effect.getTiming().duration===3100)")
   n=p.evaluate("document.querySelector('#net').getAnimations({subtree:true}).length")
   p.wait_for_function("!document.documentElement.hasAttribute('data-mini-slot')")
   p.wait_for_function("!document.querySelector('.nixie-transient')",timeout=5000)
   assert p.evaluate("[...document.querySelectorAll('#net .tube-live-core')].every(e=>+getComputedStyle(e).opacity>.9)")
   assert p.locator('[data-ignition-pending],[data-igniting]').count()==0
   p.screenshot(path=OUT/(stamp+'-dense-settled.png'))
   # New, smaller input uses real current tubes and cannot keep old pending
   # 9-digit layers. The URL profile persists, not local state.
   p.locator('#salary').fill('10000')
   p.wait_for_function("document.documentElement.hasAttribute('data-optical-editing')")
   assert p.locator('#net .tube:not(.off)').count()==6
   assert p.evaluate("[...document.querySelectorAll('#net .tube-live-core')].every(e=>+getComputedStyle(e).opacity===0)")
   p.locator('#salary').blur()
   p.wait_for_function("document.querySelectorAll('#net .nixie-transient[data-ignition-profile=cinema]').length===6")
   p.evaluate("document.querySelector('#tax').focus({preventScroll:true})")
   p.wait_for_function("!document.querySelector('.nixie-transient')")
   assert not errors,errors
   rows.append(dict(engine=engine,width=width,theme=theme,net='231000000,00',tubes=11,netAnimations=n,profile='cinema'))
   print(stamp,'PASS',n,flush=True);p.close()
  b.close()
srv.shutdown();(OUT/'dense-handoff-r13.json').write_text(json.dumps(rows,indent=2))
