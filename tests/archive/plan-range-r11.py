"""R11: strict 0–100 per input; real browser validation and focused toast."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json, os, tempfile
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('PHSR_EVIDENCE_DIR') or tempfile.mkdtemp(prefix='phsr-plan-r11-'))
OUT.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT))
Thread(target=srv.serve_forever,daemon=True).start()
VV="""const v=new EventTarget();
Object.assign(v,{height:innerHeight,width:innerWidth,scale:1,offsetTop:0,offsetLeft:0});
Object.defineProperty(window,'visualViewport',{value:v,configurable:true});
window.pan=(top,height)=>{v.offsetTop=top;v.height=height;v.dispatchEvent(new Event('resize'));v.dispatchEvent(new Event('scroll'))};
window.setfield=(id,value)=>{const e=document.getElementById(id);e.value=value;e.dispatchEvent(new Event('input',{bubbles:true}));};
window.rangeTimers=[];const rawSetTimeout=window.setTimeout.bind(window);window.setTimeout=(fn,delay,...args)=>{if(delay===350){let scheduled=performance.now();const record={scheduled,delay};rangeTimers.push(record);return rawSetTimeout(()=>{record.fired=performance.now();fn();},delay,...args)}return rawSetTimeout(fn,delay,...args)};window.shows=[];
document.addEventListener('DOMContentLoaded',()=>new MutationObserver(rs=>{
 for(const r of rs)if(r.target.matches?.('.phsr-toast')&&r.target.dataset.state==='shown')shows.push(performance.now())
}).observe(document.body,{subtree:true,attributes:true,attributeFilter:['data-state']}));"""
def norm(s):return ''.join(s.split())
def readout(page):return norm(page.locator('#net').get_attribute('aria-label'))
def absent(page):
 assert page.locator('#net').get_attribute('aria-label')=='Результат відсутній'
 for field in ('gross','withheld','panelRate'):assert page.locator('#'+field).inner_text()=='—'
def invalid(page,field,raw):
 assert page.locator('#'+field).input_value()==raw
 assert page.locator('#'+field).get_attribute('aria-invalid')=='true'
 assert page.locator('#'+field+'Error').inner_text()=='Від 0 до 100%'
 absent(page)
 assert not any(field.upper() in (label or '') for label in [x.get_attribute('aria-label') for x in page.locator('#lenses li[data-active=true]').all()])
def ready(page,field,raw,expected):
 page.locator('#'+field).fill(raw)
 assert page.locator('#'+field).input_value()==raw and page.locator('#'+field).get_attribute('aria-invalid')=='false'
 assert readout(page)==norm(expected)
 page.locator('#'+field).blur()
def wait_hidden(page):
 page.wait_for_function("document.querySelector('.phsr-toast').hidden",timeout=3000)
def wait_shown(page):
 page.wait_for_function("document.querySelector('.phsr-toast').dataset.state==='shown' && !document.querySelector('.phsr-toast').hidden",timeout=2000)
reports=[]
with sync_playwright() as api:
 for engine in os.environ.get('PHSR_TEST_ENGINES','chromium,webkit').split(','):
  b=getattr(api,engine).launch(executable_path=os.environ.get('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
  for width in (320,375):
   for theme in ('light','dark'):
    p=b.new_page(viewport={'width':width,'height':812 if width==375 else 690},device_scale_factor=2,is_mobile=True,has_touch=True,color_scheme=theme,service_workers='block')
    err=[];p.on('pageerror',lambda x:err.append(str(x)))
    p.add_init_script(VV);p.goto(f'http://127.0.0.1:{srv.server_port}/')
    p.wait_for_selector('#lenses li');p.evaluate('document.fonts.ready')
    for field,value in [('salary','10000'),('otc','98'),('iw','100')]:p.locator('#'+field).fill(value)
    p.locator('#iw').blur()
    assert readout(p)=='2079,00гривень'
    # No blur: measure from first impossible input, not last repeated digit.
    p.evaluate("document.querySelector('#iw').focus({preventScroll:true}); window.t0=performance.now();setfield('iw','569')")
    invalid(p,'iw','569')
    assert p.locator('#lenses li[data-tier="98"]').get_attribute('data-active')=='true'
    p.wait_for_timeout(140);p.evaluate("setfield('iw','5690')")
    invalid(p,'iw','5690')
    wait_shown(p)
    elapsed=p.evaluate('shows[0]-t0')
    timer=p.evaluate('rangeTimers')
    assert len(timer)==1 and timer[0]['delay']==350 and timer[0]['fired']>=timer[0]['scheduled']+295,timer
    assert 300<=elapsed<=1800,(engine,width,theme,elapsed,p.evaluate('({rangeTimers,shows,t0})'))
    assert p.locator('.phsr-toast').get_attribute('data-kind')=='error'
    assert p.locator('.toast-title').inner_text()=='План IW'
    assert p.locator('.toast-description').inner_text()=='Від 0 до 100%'
    assert p.locator('#iw').evaluate('e=>document.activeElement===e')
    expect(p.locator('#iw')).to_have_accessible_description('У відсотках Від 0 до 100%')
    p.wait_for_function("!!document.querySelector('.toast-progress').getAnimations()[0]")
    p.evaluate("window.ring=document.querySelector('.toast-progress').getAnimations()[0];setfield('iw','105')")
    p.wait_for_timeout(500);invalid(p,'iw','105')
    assert p.evaluate("ring===document.querySelector('.toast-progress').getAnimations()[0]")
    if width==375:p.screenshot(path=OUT/f'{engine}-{theme}-569-invalid.png')
    ready(p,'iw','100,00','2079,00 гривень');wait_hidden(p)
    # Real decimal boundaries on both independently validated lines.
    for f in ('otc','iw'):
     for raw in ('100.01','100,01','100.00000000000000000001','105','569'):
      p.locator('#'+f).fill(raw);invalid(p,f,raw)
     if f=='otc':ready(p,f,'99.99','2079,00 гривень')
     else:ready(p,f,'100.0000000000000000000','2079,00 гривень')
    p.locator('#otc').fill('105');p.locator('#iw').fill('569')
    invalid(p,'otc','105');invalid(p,'iw','569')
    assert p.locator('#lenses li[data-active=true]').count()==0
    p.locator('#otc').fill('98');ready(p,'iw','100','2079,00 гривень');wait_hidden(p)
    # Below-95 stays valid and distinct with ordinary settle timing.
    p.evaluate("document.querySelector('#iw').focus({preventScroll:true});setfield('iw','94')")
    p.wait_for_timeout(550);assert p.locator('.phsr-toast').is_hidden()
    wait_shown(p);assert p.locator('.phsr-toast').get_attribute('data-kind')=='info'
    assert readout(p)=='924,00гривень'
    assert p.locator('#iw').get_attribute('aria-invalid')=='false'
    assert p.locator('#lenses li[data-tier="0"]').get_attribute('data-active')=='true'
    ready(p,'iw','100','2079,00 гривень');wait_hidden(p)
    # Keyboard pans the conventional top slot outside the visual viewport:
    # range feedback uses a safe in-view temporary top without forcing scroll.
    p.evaluate("document.querySelector('#iw').focus({preventScroll:true});pan(180,330);setfield('iw','569')")
    invalid(p,'iw','569');wait_shown(p)
    assert p.locator('.toast-description').inner_text()=='Від 0 до 100%'
    box=p.locator('.phsr-toast').bounding_box();editor=p.locator('#iw').bounding_box()
    assert box['y']>=181 and box['y']+box['height']<=505
    assert box['y']+box['height']<=editor['y'] or box['y']>=editor['y']+editor['height']
    assert p.locator('.toast-stack').evaluate('e=>e.style.top')!=''
    ready(p,'iw','100','2079,00 гривень');wait_hidden(p)
    assert p.locator('.toast-stack').evaluate('e=>e.style.top')==''
    p.evaluate('pan(0,innerHeight)')
    assert not err,err
    reports.append({'browser':engine,'version':b.version,'theme':theme,'width':width,'rangeToastMs':round(elapsed),'requestedSettleMs':timer[0]['delay'],'actualTimerMs':round(timer[0]['fired']-timer[0]['scheduled']),'rawUnchanged':True,'zeroValid':True,'decimalBoundaries':True,'noStaleTotals':True,'sameErrorKeepsTimer':True,'pannedViewportSafeRangeToast':True})
    print(engine,theme,width,'PASS',round(elapsed),'ms toast',flush=True)
    p.close()
  b.close()
srv.shutdown()
(OUT/'qa.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2))
print(len(reports),'profiles PASS; evidence:',OUT,flush=True)
