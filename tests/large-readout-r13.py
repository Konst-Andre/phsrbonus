"""Exact large-value optics and input clipping; mobile layout at 320 and 375."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json,os,tempfile
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('PHSR_EVIDENCE_DIR') or tempfile.mkdtemp(prefix='phsr-large-'))
OUT.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT))
Thread(target=srv.serve_forever,daemon=True).start()
def norm(s):return ''.join(s.split())
cases=[
 ('10000','2310,00',4),
 ('100000','23100,00',5),
 ('1000000','231000,00',6),
 ('10000000','2310000,00',7),
 ('123456789.01','28518518,26',8),
 ('1000000000,00','231000000,00',9)]
# Independent fixture for the exact cathode-shaped digits.
WIRES=[
'M13 2C6 2 3 9 3 21S6 40 13 40 23 33 23 21 20 2 13 2Z',
'M7 9L14 2V40M6 40H22',
'M3 11c1-6 4-9 10-9 7 0 11 5 10 11-1 6-6 10-11 15l-9 11h21',
'M3 8Q7 0 15 2Q28 4 20 16L13 20Q26 18 24 30Q23 40 12 40Q5 40 2 33',
'M20 40V2L2 28h23',
'M23 2H5L3 20Q20 11 23 26Q26 40 12 40Q5 40 2 34',
'M21 3Q6 4 3 22Q0 40 13 40Q24 40 23 28Q21 15 9 19L3 23',
'M2 2H24L9 40',
'M7 17C1 11 6 2 13 2c8 0 12 9 6 15-3 3-11 4-14 9-4 7 0 14 8 14s13-8 8-14c-3-5-11-6-14-9Z',
'M22 19c-2 5-6 7-10 7-6 0-10-4-10-11S6 2 13 2s10 6 10 14c0 9-5 17-13 24']
def measure(p):
 return p.evaluate("""()=>{const r=e=>e.getBoundingClientRect(),net=document.querySelector('#net'),b=r(net),f=document.querySelector('#salary'),u=f.parentElement.querySelector('.field-unit'),min=document.querySelector('.edit-readout .mini-tubes'),c=document.querySelector('#clear'),sockets=[...net.querySelectorAll('.socket')],rects=sockets.map(r),marks=[...net.querySelectorAll('.hardware-mark')].map(r);
 return {width:document.documentElement.scrollWidth,viewport:innerWidth,minWhole:Math.min(...sockets.filter(e=>!e.classList.contains('socket-mini')).map(e=>r(e).width)),
  minFraction:Math.min(...sockets.filter(e=>e.classList.contains('socket-mini')).map(e=>r(e).width)),
  rackContained:[...rects,...marks].every(x=>x.left>=b.left-.5 && x.right<=b.right+.5),
  rackSeparate:rects.every((x,i)=>i===0||x.left>=rects[i-1].right-.5),
  inputGap:r(u).left-r(f).right,unitWidth:r(u).width,inputFont:parseFloat(getComputedStyle(f).fontSize),
  miniContained:!min||getComputedStyle(min.parentElement).display==='none'||r(min).right<=r(c).left+.5,
  miniWhole:min?[...min.querySelectorAll('.socket:not(.socket-mini)')].map(e=>r(e).width):[],
  indicator:[...document.querySelectorAll('.indicator dd')].map(e=>({fits:e.scrollWidth<=e.clientWidth, h:r(e).height,font:getComputedStyle(e).fontSize}))
 };
 }""")
def assertgeo(d,w):
 assert d['width']==w and d['rackContained'] and d['rackSeparate'],d
 assert d['inputGap']>=4 and d['unitWidth']>=10 and d['inputFont']>=16,d
 assert d['miniContained'] and all(i['fits'] for i in d['indicator']),d
def paths(p,selector):return p.locator(selector+' .tube-live-core').evaluate_all("es=>es.map(e=>e.getAttribute('d'))")
reports=[]
with sync_playwright() as api:
 for engine in ('chromium','webkit'):
  browser=getattr(api,engine).launch(executable_path=os.environ.get('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
  for width,height in ((320,690),(375,812)):
   for theme in ('light','dark'):
    p=browser.new_page(viewport={'width':width,'height':height},device_scale_factor=2,is_mobile=True,has_touch=True,color_scheme=theme,reduced_motion='reduce',service_workers='block')
    errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    p.goto(f'http://127.0.0.1:{srv.server_port}/');p.wait_for_selector('#lenses li');p.evaluate('document.fonts.ready')
    for id,v in [('otc','100'),('iw','100'),('salary','10000')]:p.locator('#'+id).fill(v)
    salary=p.locator('#salary');rows=[]
    for raw,amount,whole in cases:
     salary.fill(raw)
     assert norm(p.locator('#net').get_attribute('aria-label'))==amount+'гривень'
     assert salary.input_value()==raw and salary.get_attribute('aria-invalid')=='false'
     expected=[WIRES[int(d)] for d in amount.replace(',','')]
     assert paths(p,'#net')==expected,(raw,amount)
     assert p.locator('#net .tube:not(.off)').count()==whole+2
     assert p.locator('#net .numeric').count()==0
     p.wait_for_function("document.querySelector('.edit-readout').dataset.amount===document.querySelector('#net').getAttribute('aria-label')")
     assert paths(p,'.edit-readout')==expected
     d=measure(p);assertgeo(d,width)
     if whole>=6:assert p.locator('#net .group-end').count()==(whole-1)//3
     else:assert p.locator('#net .group-end').count()==0
     assert d['minWhole']>=20 and d['minFraction']>=12,(raw,d)
     # Every copied lamp in the available mini space is present; no overlap or zero width.
     assert min(d['miniWhole'])>=10,(raw,d)
     if width==375 and whole==9:p.screenshot(path=OUT/f'{engine}-{theme}-editing-9.png')
     salary.blur();p.wait_for_function("!document.documentElement.hasAttribute('data-optical-editing') && !document.documentElement.hasAttribute('data-mini-slot')")
     p.evaluate('scrollTo(0,0)')
     if width==375 and whole in (4,6,9):p.screenshot(path=OUT/f'{engine}-{theme}-whole-{whole}.png')
     rows.append(dict(raw=raw,amount=amount,whole=whole,geometry=d))
    # Pastes, precision, and technical range must preserve raw input for correction.
    for raw,error in [('1000000000.001','До 2 знаків після коми'),('1000000000.01','Від 0,01 до 1 млрд ₴'),('10000008888888888888','Від 0,01 до 1 млрд ₴')]:
     salary.fill(raw)
     assert salary.input_value()==raw and salary.get_attribute('aria-invalid')=='true'
     assert p.locator('#salaryError').inner_text()==error,p.locator('#salaryError').inner_text()
     assert norm(p.locator('#net').get_attribute('aria-label'))=='Результатвідсутній'
     assert p.locator('#net .tube:not(.off)').count()==0
     assert all(p.locator('#'+id).inner_text()=='—' for id in ('gross','withheld','panelRate'))
     d=measure(p);assertgeo(d,width)
    salary.evaluate("e=>e.setSelectionRange(0,e.value.length)");salary.press('Backspace');salary.press_sequentially('1000000')
    assert salary.input_value()=='1000000' and norm(p.locator('#net').get_attribute('aria-label'))=='231000,00гривень'
    assert paths(p,'#net')==[WIRES[int(d)] for d in '23100000']
    salary.blur();p.evaluate('scrollTo(0,0)')
    for raw,text in [('0,00','Оклад має бути більшим за нуль'),('1000000000.01','Завелика сума окладу')]:
     salary.fill(raw);salary.blur();p.evaluate('scrollTo(0,0)')
     p.wait_for_function("(expected)=>{const t=document.querySelector('.phsr-toast');return !t.hidden&&t.querySelector('.toast-description').textContent===expected}",arg=text,timeout=2500)
     assert p.locator('#salaryError').inner_text()=='Від 0,01 до 1 млрд ₴'
     assert 'млрд' not in p.locator('.phsr-toast').inner_text()
     salary.fill('1000000');salary.blur()
     p.wait_for_function("document.querySelector('.phsr-toast').hidden",timeout=2000)
    assert not errors,errors
    reports.append(dict(engine=engine,version=browser.version,width=width,theme=theme,cases=rows))
    print(engine,width,theme,'PASS',flush=True);p.close()
  browser.close()
srv.shutdown()
(OUT/'large-results.json').write_text(json.dumps(reports,indent=2))
