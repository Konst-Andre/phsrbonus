"""R5 preview repeat vs real tier change, tested on unmodified app entry point."""
import os,json
from functools import partial
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from threading import Thread
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent.parent
OUT=os.getenv('PHSR_STATIONS_OUT')
if OUT: Path(OUT).mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*_):pass

def check(browser,base,engine,theme):
    p=browser.new_page(viewport={'width':375,'height':812},device_scale_factor=2,is_mobile=True,has_touch=True,color_scheme=theme)
    problems=[]
    p.on('pageerror',lambda x:problems.append(str(x)))
    p.goto(base+'?review=motion&tempo=2500');p.wait_for_selector('#lenses li')
    p.evaluate("""() => { window.keep=[...document.querySelectorAll('#lenses .lens')];window.fill=v=>{for(const [id,x] of Object.entries(v)){
        const e=document.getElementById(id);e.value=x;e.dispatchEvent(new Event('input',{bubbles:true}));}};
        window.ids=()=>[...document.querySelectorAll('#lenses li[data-active=true]')].map(e=>e.dataset.tier);
        window.repeat=()=>document.dispatchEvent(new Event('phsr:replay-motion'));
        window.clocks=()=>[...document.querySelectorAll('#lenses .nixie-transient')].map(e=>e.getAnimations()[0]);
        window.fields=()=>[...document.querySelectorAll('input')].map(e=>e.value);
        window.fill({salary:'10000',otc:'98',iw:'100'});document.getElementById('lenses').scrollIntoView({block:'center'}); }""")
    p.wait_for_function("clocks().length===2")
    p.wait_for_function("!clocks().length",timeout=4200)
    assert p.evaluate('ids()')==['98','100']
    res=p.locator('#net').get_attribute('aria-label');values=p.evaluate('fields()')
    if OUT:p.locator('#lenses').screenshot(path=str(Path(OUT)/f'{engine}-{theme}-before.png'))
    for rep in range(2):
        p.evaluate('repeat()');p.wait_for_function("clocks().length===2")
        assert p.evaluate('clocks().every(a=>a.effect.getTiming().duration===2500)')
        assert p.evaluate("keep.every((el,i)=>el===document.querySelectorAll('#lenses .lens')[i])")
        assert p.evaluate('ids()')==['98','100'] and p.evaluate('fields()')==values
        assert res==p.locator('#net').get_attribute('aria-label')
        if rep==0:
            p.wait_for_timeout(900)
            if OUT:p.locator('#lenses').screenshot(path=str(Path(OUT)/f'{engine}-{theme}-crest.png'))
        p.wait_for_function("!clocks().length",timeout=4200)
    p.evaluate("fill({otc:'96'})")
    assert p.evaluate('ids()')==['96','100'] and '21%'==p.locator('#panelRate').text_content()
    p.wait_for_function('clocks().length===1')
    assert p.evaluate("document.querySelector('#lenses .nixie-transient').closest('li').dataset.tier")== '96'
    assert p.evaluate("keep.every((el,i)=>el===document.querySelectorAll('#lenses .lens')[i])")
    # Reenter equivalent value while its local discharge is live; no restart or relocation.
    assert p.evaluate("""() => {const a=clocks()[0];fill({otc:'96.0'});return a===clocks()[0];}""")
    p.locator('#theme').scroll_into_view_if_needed()
    timings=p.evaluate("""async()=>{let snapshots=0;document.startViewTransition=()=>{snapshots++;throw Error('snapshot forbidden')};
      const delta=[];for(let i=0;i<5;i++){const old=document.documentElement.dataset.theme,t=performance.now();
        document.querySelector('#theme').click();
        if(old===document.documentElement.dataset.theme)throw Error('deferred swap');
        await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));delta.push(+(performance.now()-t).toFixed(1));}
      return {snapshots,twoFrameMs:delta,veil:!!document.querySelector('.ui-motion-veil')};}""")
    assert not timings['snapshots'] and not timings['veil']
    assert p.evaluate('fields()')==[values[0],values[1],'96.0',values[3]]
    p.emulate_media(reduced_motion='reduce')
    p.wait_for_function("matchMedia('(prefers-reduced-motion: reduce)').matches");p.evaluate('repeat()')
    assert not p.locator('.nixie-transient').count()
    assert not problems,problems
    print(engine,theme,'2500ms two repeats + retained DOM + true tier change + immediate swap',json.dumps(timings),flush=True)
    p.close()
if __name__=='__main__':
    srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT));Thread(target=srv.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            for eng in ('webkit','chromium'):
                b=getattr(pw,eng).launch(executable_path=os.environ.get('PHSR_CHROMIUM_EXECUTABLE') if eng=='chromium' else None)
                for theme in ('light','dark'):check(b,'http://127.0.0.1:'+str(srv.server_port)+'/',eng,theme)
                b.close()
    finally:srv.shutdown()
