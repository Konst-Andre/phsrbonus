#!/usr/bin/env python3
"""Independent release UI and privacy gate on actual /phsrbonus/ entry."""
import os,json,traceback,time,tempfile,sys,subprocess
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlsplit,unquote
from playwright.sync_api import sync_playwright
base=Path(__file__).resolve().parent;app=base.parent;out=Path(os.getenv('PHSR_EVIDENCE_DIR') or tempfile.mkdtemp(prefix='phsr-release-'));out.mkdir(parents=True,exist_ok=True)
class Q(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
 def translate_path(self,path):
  rel=unquote(urlsplit(path).path)
  if not rel.startswith('/phsrbonus/') or '..' in rel.split('/'):return str(app/'not-found')
  p=app.joinpath(rel[len('/phsrbonus/'):])
  return str(p)
s=ThreadingHTTPServer(('127.0.0.1',0),Q);Thread(target=s.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{s.server_port}/phsrbonus/'
KEYS=('salary','tax','otc','iw')
LEGACY='{"salary":"76543.21","tax":"13.7","perf":"92.3"}'
# No real personal info. Seed historical key BEFORE instrumenting reads/writes.
INIT="""legacy=>{
 localStorage.setItem('phsr_v2',legacy);
 const prev=Storage.prototype.getItem, set=Storage.prototype.setItem,remove=Storage.prototype.removeItem, clear=Storage.prototype.clear;
 const events=window.qaStorage=[];
 Storage.prototype.getItem=function(key){events.push(['get',key]);return prev.call(this,key)};
 Storage.prototype.setItem=function(key,value){events.push(['set',key,String(value)]);return set.call(this,key,value)};
 Storage.prototype.removeItem=function(key){events.push(['remove',key]);return remove.call(this,key)};
 Storage.prototype.clear=function(){events.push(['clear']);return clear.call(this)};
}"""
STATE="""() => {
 const root=document.documentElement,f=x=>document.getElementById(x);
 return {values:Object.fromEntries(['salary','tax','otc','iw'].map(k=>[k,f(k).value])),
  invalid:Object.fromEntries(['salary','tax','otc','iw'].map(k=>[k,f(k).getAttribute('aria-invalid')])),
  result:f('net').getAttribute('aria-label'),gross:f('gross').textContent,tax:f('withheld').textContent,rate:f('panelRate').textContent,
  width:innerWidth,scrollWidth:root.scrollWidth,scale:visualViewport.scale,theme:root.dataset.theme,
  btn:[f('theme'),f('clear')].map(e=>{const r=e.getBoundingClientRect();return [r.width,r.height]}),
  noLab:!document.querySelector('.phsr-theme-lab,.lab-toggle,[id^=lab-],#r25-touch,#r30-mark,#r33-round'),
  stations:[...document.querySelectorAll('#lenses li[data-active=true]')].map(e=>e.dataset.tier),
  active:document.activeElement?.id||'',storage:Object.keys(localStorage)};
}"""
EVENTS="""()=>{
 const trace=window.qaTheme=[];
 let last=document.documentElement.dataset.theme;
 new MutationObserver(rs=>{
  for(const r of rs){
   if(r.type==='attributes'){
    if(r.target===document.documentElement&&r.attributeName==='data-theme'&&last!==r.target.dataset.theme){
     last=r.target.dataset.theme;trace.push(['theme',last,performance.now()])
    }
    if(r.target.id==='theme'&&r.attributeName.includes('ignition'))trace.push(['ignition',r.attributeName,r.target.getAttribute(r.attributeName),performance.now()]);
   } else{
    for(const n of r.addedNodes)if(n.nodeType===1&&n.matches('.sol20-prism,[data-theme-prism],.theme-prism'))trace.push(['mounted',performance.now()]);
    for(const n of r.removedNodes)if(n.nodeType===1&&n.matches('.sol20-prism,[data-theme-prism],.theme-prism'))trace.push(['removed',performance.now()]);
   }
  }
 }).observe(document.documentElement,{attributes:true,subtree:true,childList:true});
 document.addEventListener('click',e=>{if(e.target.closest?.('#theme'))trace.push(['click',e.isTrusted,performance.now()])},true);
}"""
def norm(x):
 return (x or '').replace(' ','').replace('\xa0','').replace('\u202f','')
def amounts(state):
 return tuple(norm(state[k]) for k in ['result','gross','tax','rate'])
def expected(net,gross,tax,rate):
 return (f'{net}гривень',f'{gross}₴',('−' if tax!='0,00' else '')+f'{tax}₴',f'{rate}%')
def check_amount(p,net,gross,tax,rate):
 r=p.evaluate(STATE)
 assert amounts(r)==expected(net,gross,tax,rate),(amounts(r),r,expected(net,gross,tax,rate))
 return r
def check_blank(p):
 r=p.evaluate(STATE);assert r['values']['salary']==r['values']['otc']==r['values']['iw']=='' and r['values']['tax']=='23',r
 assert r['gross']==r['tax']==r['rate']=='—',r
 assert not r['stations'],r
 return r
def check_incomplete(p):
 r=p.evaluate(STATE);assert r['gross']==r['tax']==r['rate']=='—',r
 assert r['result'] is None or 'гривень' not in r['result'] or norm(r['result'])=='0,00гривень' and False,r
 return r

def fit(p,w):
 r=p.evaluate(STATE)
 assert r['noLab'] and r['width']==r['scrollWidth']==w and r['scale']==1 and r['btn']==[[44,44],[44,44]],r
 return r

def tap_theme(p,target,normal=False):
 p.locator('#theme').tap()
 if normal:
  p.wait_for_function("document.querySelector('#theme').dataset.r25Gesture==='released'")
  pulse=p.locator('#theme .r25-touch-light').evaluate('e=>e.getAnimations().map(a=>a.effect.getTiming().duration)')
  assert pulse==[2000],pulse
 p.wait_for_function("t=>document.documentElement.dataset.theme===t",arg=target,timeout=7000)
 p.wait_for_function("!document.querySelector('.sol20-prism,[data-theme-prism],.theme-prism') && !document.documentElement.dataset.labMotionActive",timeout=7500)
 if normal:
  p.wait_for_function("document.querySelector('#theme').dataset.r25Ignition==='warming'",timeout=8000)
  assert not p.locator('.sol20-prism').count()
  durations=p.locator('#theme :is(.r25-gas,.r25-mesh,.r25-cathode)').evaluate_all("es=>es.flatMap(e=>e.getAnimations().map(a=>a.effect.getTiming().duration))")
  assert durations==[2940,2940,2940],durations
 return p.evaluate(STATE)
def native_hold_cancel(p,context,engine,id,kind):
 el=p.locator('#'+id);el.scroll_into_view_if_needed();b=el.bounding_box()
 x,y=round(b['x']+b['width']/2),round(b['y']+b['height']/2)
 if engine=='chromium' and kind=='hold':
  # Real browser-delivered touch (CDP); WebKit exposes tap but not raw touch drags.
  sess=context.new_cdp_session(p)
  try:
   sess.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y,'id':1}]})
   p.wait_for_timeout(560)
   assert el.get_attribute('data-r25-gesture')=='held'
   sess.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
  finally:sess.detach()
 else:
  p.mouse.move(x,y);p.mouse.down();p.wait_for_timeout(560 if kind=='hold' else 120)
  assert el.get_attribute('data-r25-gesture')=='held'
  if kind=='cancel':
   p.mouse.move(x-54,y+8,steps=5)
   assert el.get_attribute('data-r25-gesture')=='cancelled'
   p.wait_for_timeout(1150)
   p.mouse.move(x,y,steps=5)
  p.mouse.up()
 if kind=='hold':
  p.wait_for_function("id=>document.getElementById(id).dataset.r25Gesture==='released'",arg=id)
  dur=el.locator('.r25-touch-light').evaluate('e=>e.getAnimations().map(a=>a.effect.getTiming().duration)')
  assert dur==[1630],dur
def fill(p,field,v):p.locator('#'+field).fill(v)
def demo(p):
 for k,v in zip(KEYS,['10000','23','98','100']):fill(p,k,v)
 p.evaluate('document.activeElement.blur()')
 return check_amount(p,'2079,00','2700,00','621,00',27)

rows=[]
with sync_playwright() as pw:
 for engine in ['chromium','webkit']:
  browser=getattr(pw,engine).launch(executable_path=os.getenv('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
  for w in [320,375]:
   for t in ['light','dark']:
    tag=f'{engine}-{w}-{t}'
    c=browser.new_context(viewport={'width':w,'height':812 if w==375 else 693},is_mobile=True,has_touch=True,color_scheme=t,device_scale_factor=2,service_workers='block')
    p=c.new_page();err=[];requests=[]
    p.on('pageerror',lambda e:err.append(str(e)));p.on('response',lambda r:err.append(f'{r.status}: {r.url}') if r.status>=400 else None)
    p.on('request',lambda r:requests.append([r.method,r.url,r.post_data]))
    p.add_init_script(script=f'({INIT})({json.dumps(LEGACY)})')
    try:
     # Preview-only query must not seed data or expose accepted-preview settings.
     p.goto(url+'?demo=1&salary=1234&otc=100&review=motion&tempo=1200&ignition=cinema&brand=bore&theme-motion=instant&touch=classic')
     p.wait_for_selector('#lenses li');p.evaluate('document.fonts.ready')
     r=check_blank(p);assert r['theme']==t, r;fit(p,w)
     # Native mobile focus, localized fields, Enter Next/Done, no input resize/jump.
     before_geo=p.locator('#salary').evaluate('e=>[e.getBoundingClientRect().width,e.getBoundingClientRect().height,getComputedStyle(e).fontSize]')
     for i,(field,val) in enumerate(zip(KEYS,['10000','23','98','100'])):
      el=p.locator('#'+field);el.tap()
      assert p.evaluate('document.activeElement.id')==field
      fill(p,field,val);assert p.evaluate('visualViewport.scale')==1
      assert float(el.evaluate('e=>parseFloat(getComputedStyle(e).fontSize)'))>=16
      el.press('Enter')
      assert p.evaluate('document.activeElement.id')==(KEYS[i+1] if i<3 else ''),(field,p.evaluate('document.activeElement.id'))
     assert p.locator('#salary').evaluate('e=>[e.getBoundingClientRect().width,e.getBoundingClientRect().height,getComputedStyle(e).fontSize]')==before_geo
     check_amount(p,'2079,00','2700,00','621,00',27)
     # Exact threshold matrix independently exercised on UI; hold IW at100 for OTC boundaries.
     cases=[('0',0),('94.99',0),('94.9999999999999999999',0),('95',3),('96',6),('97',9),('98',12),('99',12),('99.9999999999999999999',12),('100',15)]
     for field,other in [('otc','iw'),('iw','otc')]:
      fill(p,other,'100')
      for raw,rate in cases:
       fill(p,field,raw)
       total=rate+15
       gross=total*100;tax=total*23
       r=check_amount(p,f'{gross-tax},00',f'{gross},00',f'{tax},00',total)
       assert r['invalid'][field]=='false' and r['values'][field]==raw,r
      for raw in ['100.01','100.0000000000000000001','569','-1','98abc']:
       fill(p,field,raw);r=check_incomplete(p);assert r['invalid'][field]=='true' and r['values'][field]==raw,r
      fill(p,field,'100')
     # Tax is an editable estimate, not a hardwired amount. 0/100 valid; blank !=0.
     fill(p,'otc','98');fill(p,'iw','100')
     fill(p,'tax','0');check_amount(p,'2700,00','2700,00','0,00',27)
     fill(p,'tax','100');check_amount(p,'0,00','2700,00','2700,00',27)
     fill(p,'tax','');check_incomplete(p)
     assert '23' in (p.locator('#tax').get_attribute('placeholder') or ''),p.locator('#tax').get_attribute('placeholder')
     fill(p,'tax','23.5');check_amount(p,'2065,50','2700,00','634,50',27)
     fill(p,'tax','100.01');assert check_incomplete(p)['invalid']['tax']=='true'
     fill(p,'tax','23')
     # Explicit zero vs blank, overflow, grouped and max salary.
     fill(p,'otc','0');fill(p,'iw','0');check_amount(p,'0,00','0,00','0,00',0)
     fill(p,'otc','');check_incomplete(p)
     demo(p)
     fill(p,'salary','0.05');fill(p,'otc','95');fill(p,'iw','100');fill(p,'tax','50')
     check_amount(p,'0,00','0,01','0,01',18)
     fill(p,'salary','1000000000.01');assert check_incomplete(p)['invalid']['salary']=='true'
     fill(p,'salary','1.001');assert check_incomplete(p)['invalid']['salary']=='true'
     fill(p,'salary','1000000000');fill(p,'tax','23');fill(p,'otc','100');fill(p,'iw','100')
     check_amount(p,'231000000,00','300000000,00','69000000,00',30);fit(p,w)
     # Snapshot actual material and no preview UI; large result independent.
     p.evaluate('document.activeElement.blur()')
     if w==375:
      p.screenshot(path=out/f'{tag}-max.png')
     demo(p);p.evaluate(EVENTS)
     opposite='dark' if t=='light' else 'light'
     check_amount(p,'2079,00','2700,00','621,00',27)
     tap_theme(p,opposite,normal=True);check_amount(p,'2079,00','2700,00','621,00',27)
     traces=p.evaluate('window.qaTheme')
     assert sum(x[0]=='click' for x in traces)==1,traces
     assert sum(x[0]=='theme' for x in traces)==1,traces
     removed=[x[-1] for x in traces if x[0]=='removed']
     ignition=[x[-1] for x in traces if x[0]=='ignition' and x[2]=='warming']
     assert len(removed)==len(ignition)==1 and ignition[0]>=removed[0],traces
     # Native quick press only one change, never nested synthetic click.
     # Two rapid programmatic requests are deliberate logic edge, not claims of physical touch.
     p.evaluate("()=>{const x=document.querySelector('#theme');x.click();x.click()}")
     p.wait_for_function("t=>document.documentElement.dataset.theme===t",arg=opposite)
     check_amount(p,'2079,00','2700,00','621,00',27)
     p.emulate_media(reduced_motion='reduce');tap_theme(p,t);check_amount(p,'2079,00','2700,00','621,00',27)
     p.emulate_media(reduced_motion='no-preference')
     # Real fixed Natural handoff after a changed amount; no debug URLs or injected events.
     p.locator('#salary').tap();fill(p,'salary','12000')
     assert p.evaluate("document.documentElement.hasAttribute('data-optical-editing')")
     p.locator('#salary').blur()
     p.wait_for_selector('#net .nixie-transient[data-ignition-profile=natural]',state='attached',timeout=7000)
     naturals=p.locator('#net .nixie-transient[data-ignition-profile=natural]').evaluate_all("es=>es.flatMap(e=>e.getAnimations().map(a=>a.effect.getTiming().duration))")
     assert naturals and set(naturals)=={2900},naturals
     p.wait_for_function("!document.querySelector('#net .nixie-transient')",timeout=7000)
     demo(p)
     # Hold and long slide-away/return on the actual two native controls.
     native_hold_cancel(p,c,engine,'theme','cancel')
     assert p.evaluate(STATE)['theme']==t
     check_amount(p,'2079,00','2700,00','621,00',27)
     native_hold_cancel(p,c,engine,'clear','cancel')
     check_amount(p,'2079,00','2700,00','621,00',27)
     native_hold_cancel(p,c,engine,'theme','hold')
     p.wait_for_function("target=>document.documentElement.dataset.theme===target",arg=opposite,timeout=7500)
     p.wait_for_function("!document.querySelector('.sol20-prism')",timeout=7500)
     check_amount(p,'2079,00','2700,00','621,00',27)
     native_hold_cancel(p,c,engine,'clear','hold');check_blank(p)
     demo(p)
     p.emulate_media(reduced_motion='reduce');tap_theme(p,t);p.emulate_media(reduced_motion='no-preference')
     p.wait_for_timeout(200)
     if w==375:
      p.screenshot(path=out/f'{tag}-rest.png')
     p.locator('#clear').tap();r=check_blank(p)
     assert not p.locator('#clear .ui-motion-effect[data-cue=clear]').count()
     assert p.evaluate('Object.entries(localStorage).find(([key])=>key==="phsr_v2")[1]')==LEGACY
     storage=p.evaluate('window.qaStorage')
     assert not any(row[0]=='clear' or len(row)>1 and row[1]=='phsr_v2' for row in storage),storage
     # No stored raw input (metadata version is allowed separately and checked against whitelist).
     local=p.evaluate('Object.fromEntries(Object.entries(localStorage))')
     session=p.evaluate('Object.fromEntries(Object.entries(sessionStorage))')
     assert 'phsr_v2' not in session and LEGACY not in json.dumps(session)
     assert all(not k.lower().startswith(('salary','otc','iw','tax','perf')) for k in local if k!='phsr_v2')
     assert not any('1000000000' in str(v) or '2079,00' in str(v) or '76543.21' in str(v) for k,v in [*local.items(),*session.items()] if k!='phsr_v2')
     p.reload();p.wait_for_selector('#lenses li');check_blank(p)
     assert p.evaluate('Object.entries(localStorage).find(([key])=>key==="phsr_v2")[1]')==LEGACY
     assert not any(row[0]=='clear' or len(row)>1 and row[1]=='phsr_v2' for row in p.evaluate('window.qaStorage'))
     forbidden=[x for x in requests if x[0]!='GET' or not x[1].startswith(url) or x[2] is not None]
     assert not forbidden,forbidden
     assert not err,err
     rows.append({'profile':tag,'pass':True,'fieldsAndTiers':len(cases)*2,'themeTrace':traces,'storageOps':storage,'localKeys':list(local),'sessionKeys':list(session),'requests':len(requests)})
     print('PASS',tag,flush=True)
    except Exception as ex:
     rows.append({'profile':tag,'pass':False,'error':repr(ex),'traceback':traceback.format_exc()})
     print('FAIL',tag,repr(ex),flush=True)
    finally:
     c.close();(out/'ui.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
  browser.close()
s.shutdown()
passed=sum(r['pass'] for r in rows);print(passed,'/',len(rows),'passed')
if passed!=8:raise SystemExit(1)
if '--all' in sys.argv:
 subprocess.run(['node','--test',str(base/'calculator.test.mjs'),str(base/'release-math.test.mjs')],check=True,cwd=app)
 e=dict(os.environ,PHSR_EVIDENCE_DIR=str(out/'pwa'))
 subprocess.run([sys.executable,str(base/'pwa.py')],check=True,cwd=app,env=e)
print('Release evidence:',out)
