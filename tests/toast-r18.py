"""R18 exhaustive real calculator notifications and lifecycle in mobile browser emulation."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright
from PIL import Image,ImageDraw,ImageFont
import json,os,time,tempfile
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('PHSR_EVIDENCE_DIR') or tempfile.mkdtemp(prefix='phsr-toast-r18-'))
OUT.mkdir(parents=True,exist_ok=True)
class Handler(SimpleHTTPRequestHandler):
 def log_message(self,*args): pass
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=ROOT))
Thread(target=srv.serve_forever,daemon=True).start()
BASE=f'http://127.0.0.1:{srv.server_port}/'
cases=[
 ('salary-format','salary','x','error','Оклад брутто','Введіть число'),
 ('salary-precision','salary','10000,001','error','Оклад брутто','До 2 знаків після коми'),
 ('salary-zero','salary','0','error','Оклад брутто','Оклад має бути більшим за нуль'),
 ('salary-large','salary','1000000001','error','Оклад брутто','Завелика сума окладу'),
 ('tax-format','tax','x','error','Податки','Введіть число'),
 ('tax-range','tax','101','error','Податки','Від 0 до 100%'),
 ('otc-format','otc','x','error','План OTC','Введіть число'),
 ('otc-range','otc','101','error','План OTC','Від 0 до 100%'),
 ('otc-below','otc','94','info','OTC нижче 95% · ставка 0%',''),
 ('iw-format','iw','x','error','План IW','Введіть число'),
 ('iw-range','iw','101','error','План IW','Від 0 до 100%'),
 ('iw-below','iw','94','info','IW нижче 95% · ставка 0%',''),
]
SETUP="""()=>{document.querySelector('#clear').click();window.scrollTo(0,0);for(const [id,v] of Object.entries({salary:'10000',tax:'23',otc:'98',iw:'100'})){const e=document.getElementById(id);e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}}"""
SET="""([id,v])=>{const e=document.getElementById(id);e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))}"""
VV="""const vv=new EventTarget();Object.assign(vv,{height:innerHeight,width:innerWidth,scale:1,offsetTop:0,offsetLeft:0});Object.defineProperty(window,'visualViewport',{value:vv,configurable:true});window.pan=(top,h)=>{vv.offsetTop=top;vv.height=h;vv.width=innerWidth;vv.dispatchEvent(new Event('resize'));vv.dispatchEvent(new Event('scroll'))};"""
CHECK="""()=>{const t=document.querySelector('.phsr-toast'),r=t.getBoundingClientRect(),m=t.querySelector('.toast-message'),c=t.querySelector('.toast-close'),s=t.querySelector('.toast-symbol'),p=t.querySelector('.toast-progress');return {width:r.width,height:r.height,left:r.left,right:r.right,top:r.top,bottom:r.bottom,bodyWidth:document.documentElement.scrollWidth,viewport:innerWidth,kind:t.dataset.kind,closeWidth:c.offsetWidth,closeHeight:c.offsetHeight,messageOverflow:m.scrollWidth>m.clientWidth+1,icon:s.getBoundingClientRect().width,ringDuration:p.getAnimations()[0]?.effect?.getTiming()?.duration,reading:!!p.getAnimations()[0]}}"""
REPORT=[]
with sync_playwright() as pw:
 for engine in os.getenv('PHSR_TEST_ENGINES','chromium,webkit').split(','):
  b=getattr(pw,engine).launch(executable_path=os.environ.get('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
  for w in (320,375):
   for theme in ('light','dark'):
    p=b.new_page(viewport={'width':w,'height':812 if w==375 else 690},is_mobile=True,has_touch=True,color_scheme=theme,service_workers='block')
    errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    p.add_init_script(VV);p.goto(BASE);p.wait_for_selector('#lenses li');p.evaluate('document.fonts.ready')
    card=p.locator('.phsr-toast');layout=[]
    for key,field,value,kind,title,detail in cases:
     p.evaluate(SETUP);p.evaluate(SET,[field,value]);p.wait_for_function("document.querySelector('.phsr-toast').dataset.state==='shown'&&!document.querySelector('.phsr-toast').hidden")
     # All variants are rendered, check exact copy and semantic status, real geometry.
     assert card.get_attribute('data-kind')==kind
     assert card.locator('.toast-title').inner_text()==title
     assert card.locator('.toast-description').text_content()==detail
     assert p.locator('#'+field).get_attribute('aria-invalid')==str(kind=='error').lower()
     assert p.locator('#panelRate').inner_text()==('15%' if key=='otc-below' else '12%' if key=='iw-below' else '—')
     assert card.locator('.toast-message').get_attribute('aria-hidden')=='true'
     assert p.locator('.toast-announcer').inner_text()
     p.wait_for_function("!!document.querySelector('.toast-progress').getAnimations()[0]")
     geo=p.evaluate(CHECK)
     assert geo['bodyWidth']<=w and geo['left']>=0 and geo['right']<=w and geo['top']>=0 and geo['bottom']<=p.viewport_size['height'] and not geo['messageOverflow'] and geo['closeWidth']>=44 and geo['closeHeight']>=44 and geo['ringDuration']==6000,geo
     layout.append(dict(key=key,**geo))
     if engine=='webkit' and w==375:
      # Real screenshot, fully entered, early ring. Crop whole upper context.
      p.screenshot(path=OUT/f'{theme}-{key}.png',clip={'x':0,'y':0,'width':w,'height':180})
    # Real focus and panned keyboard viewport: plan >100 uses in-view slot.
    p.evaluate(SETUP)
    p.evaluate("document.querySelector('#iw').focus({preventScroll:true});pan(180,330);const e=document.querySelector('#iw');e.value='101';e.dispatchEvent(new Event('input',{bubbles:true}))")
    p.wait_for_function("document.querySelector('.phsr-toast').dataset.state==='shown'&&!document.querySelector('.phsr-toast').hidden")
    g=p.evaluate(CHECK)
    assert g['top']>=181 and g['bottom']<=505
    assert p.locator('#iw').evaluate('e=>document.activeElement===e')
    p.evaluate("document.querySelector('#iw').blur();pan(0,innerHeight)")
    # Correction, blank, clear and successful calculation produce no stale toast.
    p.evaluate(SET,['iw','100'])
    p.wait_for_function("document.querySelector('.phsr-toast').hidden")
    assert p.locator('.toast-announcer').inner_text()=='' and p.locator('#panelRate').inner_text()=='27%'
    p.evaluate(SET,['salary','']);assert card.is_hidden()
    p.evaluate(SETUP);p.evaluate(SET,['iw','94']);p.wait_for_function("!!document.querySelector('.toast-progress').getAnimations()[0]")
    p.evaluate("window.previousRing=document.querySelector('.toast-progress').getAnimations()[0]")
    p.evaluate(SET,['iw','92']);assert p.evaluate("previousRing===document.querySelector('.toast-progress').getAnimations()[0]")
    # Replacement keeps one card; reset cancels any pending dismissal.
    p.evaluate(SET,['otc','101']);p.wait_for_function("document.querySelector('.toast-title').textContent==='План OTC'&&document.querySelector('.phsr-toast').dataset.state==='shown'")
    assert p.locator('.phsr-toast').count()==1
    p.evaluate("document.querySelector('#clear').click()")
    assert card.is_hidden() and not p.locator('.toast-announcer').inner_text()
    # Full normal lifecycle once per engine/theme on 375. Short widths
    # validate the same code by direct duration and reduced-motion checks.
    lifecycle=None
    if w==375:
     t=time.monotonic();p.evaluate(SETUP);p.evaluate(SET,['iw','94'])
     p.wait_for_function("!!document.querySelector('.toast-progress').getAnimations()[0]")
     enter=time.monotonic()-t
     p.wait_for_function("document.querySelector('.phsr-toast').dataset.state==='leave'",timeout=8000)
     hold=time.monotonic()-t-enter
     p.wait_for_function("document.querySelector('.phsr-toast').hidden")
     exit=time.monotonic()-t-enter-hold
     assert .65<enter<2 and 5.8<hold<6.3 and .65<exit<1.2,(enter,hold,exit)
     lifecycle=[round(x,3) for x in (enter,hold,exit)]
    p.emulate_media(reduced_motion='reduce');p.evaluate(SETUP);p.evaluate(SET,['salary','0'])
    p.wait_for_function("document.querySelector('.phsr-toast').dataset.state==='shown'")
    assert not card.locator('.toast-progress').evaluate('e=>e.getAnimations().length')
    card.locator('.toast-close').tap();p.wait_for_function("document.querySelector('.phsr-toast').hidden")
    assert not errors,errors
    REPORT.append(dict(engine=engine,width=w,theme=theme,cases=layout,lifecycle=lifecycle,viewportSafe=True,rapidReplacement=True,reset=True,reduced=True))
    print(engine,w,theme,'PASS',len(layout),'actual toasts',lifecycle,flush=True);p.close()
  b.close()
srv.shutdown();(OUT/'qa.json').write_text(json.dumps(REPORT,ensure_ascii=False,indent=2))
