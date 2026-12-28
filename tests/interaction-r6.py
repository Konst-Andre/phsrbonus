"""Regression: mobile first tap, keyboard equivalence, and a clean Folio theme swap.
PHSR_BASELINE_ROOT optionally points at the prior release. No real device assumed.
"""
import os
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from contextlib import contextmanager
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=os.getenv('PHSR_INTERACTION_OUT')
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

@contextmanager
def server(root):
    srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=root))
    Thread(target=srv.serve_forever,daemon=True).start()
    try: yield f'http://127.0.0.1:{srv.server_port}/'
    finally: srv.shutdown()

def profile(browser,url,engine,theme,baseline=False,reduce=False):
    ctx=browser.new_context(viewport={'width':375,'height':812},is_mobile=True,
        service_workers='block',has_touch=True,device_scale_factor=1,color_scheme=theme,
        reduced_motion='reduce' if reduce else 'no-preference')
    p=ctx.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    p.goto(url);p.wait_for_selector('#lenses li')
    p.evaluate('document.fonts.ready')
    field=p.locator('#salary'); row=p.locator('label[for="salary"] .input-row')
    before=row.evaluate('e=>getComputedStyle(e).boxShadow')
    # Real touch action on label outside the input, not a synthetic focus event.
    row.tap(position={'x':4,'y':6})
    p.wait_for_function("document.activeElement.id==='salary'")
    tap_state=p.evaluate("""() => {
      const e=document.querySelector('#salary'),r=e.closest('.input-row');
      const c=getComputedStyle(e),s=getComputedStyle(r),ring=getComputedStyle(r,'::after');
      return {overlay:r.querySelectorAll('[data-cue=focus]').length, rowShadow:s.boxShadow,
        ring:ring.boxShadow, radius:ring.borderRadius, bodyRadius:s.borderRadius,
        tapHighlight:c.webkitTapHighlightColor, labelHighlight:getComputedStyle(e.closest('label')).webkitTapHighlightColor,
        select:c.userSelect || c.webkitUserSelect};
    }""")
    p.wait_for_timeout(340)
    def capture(name, target=None):
        if OUT and not reduce:
            who='before' if baseline else 'after'
            kwargs=dict(path=str(Path(OUT)/f'{engine}-{theme}-{who}-{name}.png'))
            (target or p).screenshot(**kwargs)
    capture('field',p.locator('.fields'))
    if baseline:
        assert tap_state['overlay']==1 and before!=tap_state['rowShadow'],tap_state
    else:
        assert tap_state['overlay']==0 and before==tap_state['rowShadow'],tap_state
        assert tap_state['radius']==tap_state['bodyRadius'] and 'inset' in tap_state['ring'],tap_state
        assert tap_state['select']=='text',tap_state
        assert set([tap_state['tapHighlight'],tap_state['labelHighlight']]) <= {'rgba(0, 0, 0, 0)','transparent'},tap_state
        field.fill('12000');field.evaluate("e=>{e.setSelectionRange(1,4)}")
        assert field.evaluate("e=>e.value.slice(e.selectionStart,e.selectionEnd)")=='200'
        p.keyboard.press('Tab');assert p.locator('#tax').evaluate("e=>e===document.activeElement && e.matches(':focus-visible')")
        assert p.locator('label[for="tax"] .input-row').evaluate("e=>getComputedStyle(e,'::after').boxShadow.includes('inset')")
    # Remove any focus and return to the exact same scroll position for each capture.
    p.evaluate("document.activeElement.blur(); document.scrollingElement.scrollTop=0;")
    two_frames="() => new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))"
    p.evaluate(two_frames)
    # Pixels immediately after four live theme changes vs. after scroll and settling.
    # Fixed-position compositor artifacts are hardware-dependent; check actual visible pixels too.
    t=p.locator('#theme')
    r=p.locator('header.dock').bounding_box();topclip={'x':0,'y':max(0,int(r['y'])-3),'width':375,'height':int(r['height'])+18}
    for i in range(4):t.tap();p.evaluate(two_frames)
    # R6 compared settled material with settled material. The accepted R25
    # thermal button afterglow is now intentionally visible for two seconds.
    # Wait for that finite response and any theme/piston stage before the
    # original exact pixel comparison; don't hide or disable it.
    p.wait_for_function("!document.querySelector('.sol20-prism,#theme[data-r25-gesture],#theme[data-r25-ignition]')",timeout=8000)
    p.evaluate(two_frames)
    assert p.locator('html').get_attribute('data-theme')==theme
    a=p.screenshot(clip=topclip)
    if OUT and not reduce:(Path(OUT)/f"{engine}-{theme}-{'before' if baseline else 'after'}-folio.png").write_bytes(a)
    p.evaluate("document.scrollingElement.scrollTop=4");p.evaluate(two_frames)
    p.evaluate("document.scrollingElement.scrollTop=0");p.evaluate(two_frames)
    b=p.screenshot(clip=topclip)
    if not baseline:
        assert p.locator('header .island-cast').evaluate("e=>getComputedStyle(e).filter==='none' && getComputedStyle(e).zIndex==='0'")
        assert not p.locator('.ui-motion-veil,.ui-motion-effect').count()
        assert a==b, f'Under-Folio pixels changed after scroll ({engine}, {theme})'
        pseudos=p.evaluate("""() => [...document.styleSheets].flatMap(s=>[...s.cssRules]).flatMap(function scan(r){
          return [...(r.selectorText?.includes(':hover') ? [r.selectorText]:[]), ...[...(r.cssRules||[])].flatMap(scan)]})""")
        assert not pseudos,pseudos
    assert not errors,errors
    print(engine,theme,'R5' if baseline else 'R6','reduced' if reduce else 'normal',
        'focus overlay:',tap_state['overlay'],'tap:',tap_state['tapHighlight'],'stable body:',before==tap_state['rowShadow'],
        'Folio pixels stable:',a==b,flush=True)
    ctx.close()

def main():
    if OUT:Path(OUT).mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw,server(ROOT) as url:
        for eng in ('chromium','webkit'):
            b=getattr(pw,eng).launch(executable_path=os.getenv('PHSR_CHROMIUM_EXECUTABLE') if eng=='chromium' else None)
            for theme in ('light','dark'):
                if os.getenv('PHSR_BASELINE_ROOT'):
                    with server(os.environ['PHSR_BASELINE_ROOT']) as prior:profile(b,prior,eng,theme,baseline=True)
                for reduced in (False, True): profile(b,url,eng,theme,reduce=reduced)
            b.close()
if __name__=='__main__':main()
