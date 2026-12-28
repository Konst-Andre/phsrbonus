"""R10 feedback: real application DOM, synthetic visual viewport only."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json,os,tempfile
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('PHSR_EVIDENCE_DIR') or tempfile.mkdtemp(prefix='phsr-toast-r10-'))
OUT.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT))
Thread(target=srv.serve_forever,daemon=True).start()
VV="""const v=new EventTarget();Object.assign(v,{height:innerHeight,width:innerWidth,scale:1,offsetTop:0,offsetLeft:0});
Object.defineProperty(window,'visualViewport',{value:v,configurable:true});
window.pan=(top,height)=>{v.offsetTop=top;v.height=height;v.width=innerWidth;v.dispatchEvent(new Event('resize'));v.dispatchEvent(new Event('scroll'));};
window.scriptedScrolls=[];const scrollBy=window.scrollBy.bind(window),scrollTo=window.scrollTo.bind(window);
window.scrollBy=(...a)=>{scriptedScrolls.push(a);scrollBy(...a)};window.scrollTo=(...a)=>{scriptedScrolls.push(a);scrollTo(...a)};
window.toasts=[];document.addEventListener('DOMContentLoaded',()=>new MutationObserver(rs=>{for(const r of rs)if(r.target.matches?.('.toast-announcer')&&r.target.textContent)toasts.push(r.target.textContent)}).observe(document.body,{subtree:true,childList:true}));"""
rows=[]
with sync_playwright() as api:
 for engine in os.environ.get('PHSR_TEST_ENGINES','chromium,webkit').split(','):
  b=getattr(api,engine).launch(executable_path=os.environ.get('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
  for width in (320,375):
   for theme in ('light','dark'):
    p=b.new_page(viewport={'width':width,'height':812},is_mobile=True,has_touch=True,color_scheme=theme,service_workers='block')
    problems=[];p.on('pageerror',lambda x:problems.append(str(x)))
    p.add_init_script(VV);p.goto(f'http://127.0.0.1:{srv.server_port}/')
    p.wait_for_selector('#lenses li')
    p.evaluate('document.fonts.ready')
    p.evaluate('pan(0,innerHeight)')
    for field,value in [('salary','10000'),('otc','98'),('iw','100')]:p.locator('#'+field).fill(value)
    p.locator('#iw').blur()
    card=p.locator('.phsr-toast');status=p.locator('.toast-announcer')
    assert card.count()==1 and not card.is_visible()
    before=p.locator('.inputs').bounding_box()['height']
    # 9 → 94 quickly: one info (not invalid), actual independent paid rate.
    p.locator('#iw').fill('9');p.wait_for_timeout(90);p.locator('#iw').fill('94')
    assert not card.is_visible()
    p.locator('#iw').blur()
    p.wait_for_function("document.querySelector('.phsr-toast').dataset.state==='shown'")
    assert card.get_attribute('data-kind')=='info'
    assert card.locator('.toast-title').inner_text()=='IW нижче 95% · ставка 0%'
    assert p.locator('#iw').get_attribute('aria-invalid')=='false'
    assert p.locator('#iw').evaluate("e=>e.getAttribute('aria-describedby').includes('iwError')")
    assert 'ставка 0%' in p.locator('#iwError').inner_text()
    assert p.locator('#iwError').bounding_box()['height']==1
    assert abs(before-p.locator('.inputs').bounding_box()['height'])<=1
    assert p.locator('#panelRate').inner_text()=='12%'
    assert p.locator('#lenses li[data-tier="0"]').get_attribute('data-active')=='true'
    assert p.locator('#lenses li[data-tier="98"]').get_attribute('data-active')=='true'
    assert p.locator('#lenses li[data-tier="0"] .nixie-transient').count()==0
    alpha=p.locator('#lenses li[data-tier="0"] .lens-filament-halo').evaluate("e=>+getComputedStyle(e).opacity")
    p.wait_for_function("!!document.querySelector('.toast-progress').getAnimations()[0]")
    assert 0 <= alpha < .86
    assert card.locator('.toast-progress').evaluate("e=>e.getAnimations()[0].effect.getTiming().duration")==6000
    assert card.locator('.toast-close').bounding_box()['height']>=44
    stamp=f'{engine}-{theme}-{width}'
    if width==375:p.screenshot(path=OUT/(stamp+'-low.png'))
    # Same issue/key must not reset the established timer. Focus is retained.
    p.evaluate("window.ring=document.querySelector('.toast-progress').getAnimations()[0];document.querySelector('#iw').focus({preventScroll:true})")
    p.locator('#iw').fill('93');p.locator('#iw').blur()
    assert p.evaluate("ring===document.querySelector('.toast-progress').getAnimations()[0]")
    p.locator('#iw').fill('92');p.wait_for_timeout(1300)
    assert p.evaluate("ring===document.querySelector('.toast-progress').getAnimations()[0]")
    assert p.locator('#iw').evaluate('e=>document.activeElement===e')
    # Explicit close does not blur the active numeric input.
    p.locator('.toast-close').tap()
    assert p.locator('#iw').evaluate('e=>document.activeElement===e')
    p.wait_for_function("document.querySelector('.phsr-toast').hidden")
    p.locator('#iw').fill('91');p.locator('#iw').blur()
    assert not card.is_visible()
    # New genuine error, then valid correction must remove stale feedback.
    p.locator('#iw').fill('bad');p.locator('#iw').blur()
    p.wait_for_function("document.querySelector('.phsr-toast').dataset.state==='shown'")
    assert card.get_attribute('data-kind')=='error'
    assert p.locator('#iw').get_attribute('aria-invalid')=='true'
    expect(p.locator('#iw')).to_have_accessible_description("У відсотках Введіть число")
    assert p.locator('#panelRate').inner_text()=='—'
    if width==375:
      p.wait_for_function("getComputedStyle(document.querySelector('.phsr-toast')).opacity==='1'")
      p.wait_for_function("!!document.querySelector('.toast-progress').getAnimations()[0]")
      p.screenshot(path=OUT/(stamp+'-invalid.png'))
      # Keyboard navigation onto close pauses the reading ring; tabbing away
      # resumes without resetting the elapsed reading period.
      p.locator('.toast-close').focus()
      t=p.locator('.toast-progress').evaluate("e=>e.getAnimations()[0].currentTime")
      p.wait_for_timeout(200)
      assert p.locator('.toast-progress').evaluate("e=>e.getAnimations()[0].playState")=='paused'
      assert abs(p.locator('.toast-progress').evaluate("e=>e.getAnimations()[0].currentTime")-t)<50
      p.locator('.toast-close').blur()
      assert p.locator('.toast-progress').evaluate("e=>e.getAnimations()[0].playState")=='running'
    p.locator('.toast-close').tap();p.wait_for_function("document.querySelector('.phsr-toast').hidden",timeout=2400)
    fault=p.locator('#iw').evaluate("e=>getComputedStyle(e.closest('.input-row'),'::after').boxShadow")
    assert fault!='none' and 'inset' in fault
    if width==375:p.screenshot(path=OUT/(stamp+'-invalid-dismissed.png'))
    p.locator('#iw').fill('100');p.locator('#iw').blur()
    p.wait_for_function("document.querySelector('.phsr-toast').hidden")
    assert not status.inner_text()
    assert p.locator('#iw').evaluate("e=>getComputedStyle(e.closest('.input-row'),'::after').boxShadow")=='none'
    assert p.locator('#panelRate').inner_text()=='27%'
    # Keyboard pan makes Folio's top slot unavailable. Do not cover editor,
    # scroll script or announce a hidden toast. Show once the viewport returns.
    p.evaluate("document.querySelector('#otc').focus({preventScroll:true});pan(180,330);window.scriptedScrolls=[]")
    p.locator('#otc').fill('94');p.wait_for_timeout(1350)
    assert not card.is_visible()
    assert p.evaluate("scriptedScrolls.length===0")
    p.locator('#otc').blur();p.evaluate('pan(0,innerHeight)')
    p.wait_for_function("document.querySelector('.phsr-toast').dataset.state==='shown'")
    assert card.locator('.toast-title').inner_text()=='OTC нижче 95% · ставка 0%'
    if width==320:
      # Full automatic lifecycle in real time: 800ms rise + 6000ms read + 800ms leave.
      p.wait_for_function("!!document.querySelector('.toast-progress').getAnimations()[0]")
      p.wait_for_timeout(5200);assert card.is_visible()
      p.wait_for_function("document.querySelector('.phsr-toast').dataset.state==='leave'",timeout=2000)
      p.wait_for_function("document.querySelector('.phsr-toast').hidden",timeout=2500)
    # Both valid zero rates, one meaningful station; no new hue or math.
    p.locator('#iw').fill('94');p.locator('#iw').blur()
    p.wait_for_function("document.querySelector('.phsr-toast').dataset.state==='shown'")
    assert p.locator('#panelRate').inner_text()=='0%'
    assert p.locator('#lenses li[data-active=true]').count()==1
    assert p.locator('#lenses li[data-active=true]').get_attribute('data-tier')=='0'
    p.evaluate("document.querySelector('#clear').click()")
    assert not card.is_visible() and not status.inner_text()
    assert p.locator('#iwError').inner_text()=='' and p.locator('#otcError').inner_text()==''
    # Reduced motion remains usable, with no ring animation.
    p.emulate_media(reduced_motion='reduce')
    p.locator('#iw').fill('94');p.locator('#iw').blur()
    p.wait_for_function("document.querySelector('.phsr-toast').dataset.state==='shown'")
    assert not p.locator('.toast-progress').evaluate('e=>e.getAnimations().length')
    p.locator('.toast-close').tap()
    p.wait_for_function("document.querySelector('.phsr-toast').hidden",timeout=1800)
    assert not card.is_visible() and not p.locator('.toast-close').evaluate('e=>e===document.activeElement')
    assert not problems,problems
    assert p.locator('html').evaluate('e=>e.scrollWidth<=innerWidth')
    rows.append(dict(engine=engine,width=width,theme=theme,readMs=6000,zeroLensOpacity=alpha))
    print(stamp,'PASS',flush=True);p.close()
  b.close()
srv.shutdown();(OUT/'toast-r10.json').write_text(json.dumps(rows,indent=2))
