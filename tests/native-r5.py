"""Native browser geometry evidence, not a native iOS keyboard or installed-status-bar claim."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json, os, tempfile
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
out=Path(os.environ.get('PHSR_EVIDENCE_DIR') or tempfile.mkdtemp(prefix='phsr-native-r6-'));out.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=root))
Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/'
def top(page): return page.locator('.dock').bounding_box()['y']
rows=[]
with sync_playwright() as p:
  for name in ('chromium','webkit'):
    browser=getattr(p,name).launch(executable_path=os.getenv('PHSR_CHROMIUM_EXECUTABLE') if name=='chromium' else None)
    for width,height in [(320,690),(375,812),(393,852)]:
      for theme in ('light','dark'):
        page=browser.new_page(viewport=dict(width=width,height=height),is_mobile=True,has_touch=True,color_scheme=theme,service_workers='block',reduced_motion='reduce')
        page.goto(url);page.locator('#lenses li').first.wait_for();page.evaluate('document.fonts.ready')
        page.add_style_tag(content=':root{--inset-top:44px;--inset-bottom:34px}')
        # Deterministic input fixture unrelated to any person's salary.
        for k,v in [('salary','10000'),('otc','99'),('iw','100')]:page.locator('#'+k).fill(v)
        page.locator('#iw').blur()
        page.wait_for_function("!document.documentElement.hasAttribute('data-optical-editing') && !document.documentElement.hasAttribute('data-mini-slot')");page.evaluate('scrollTo(0,0)');initial=top(page)
        base=page.locator('.hero').bounding_box()['y']
        assert abs(initial-58)<=1 and not page.locator('.form-head .edit-readout').is_visible()
        if width==375: page.screenshot(path=out/f'{name}-{theme}-rest.png',animations='disabled')
        page.evaluate('scrollTo(0,document.scrollingElement.scrollHeight)')
        y=page.evaluate('scrollY');assert y>1 and abs(top(page)-initial)<=1
        assert abs(base-page.locator('.hero').bounding_box()['y']-y)<=1
        footer=page.locator('.maker').bounding_box()
        assert footer['y']+footer['height']+34<=height+1
        assert page.evaluate('document.documentElement.scrollWidth')==width
        # A shortened real layout viewport. Embedded browsers do this even when
        # iOS Safari instead pans its separate visual viewport (tests/keyboard.py).
        page.locator('#iw').focus()
        page.set_viewport_size(dict(width=width,height=460))
        page.wait_for_function("document.documentElement.hasAttribute('data-softboard')")
        mini=page.locator('.form-head .edit-readout')
        assert mini.get_attribute('aria-hidden')=='true' and mini.is_visible()
        assert page.locator('.dock .edit-readout').count()==0 and page.locator('.form-head .edit-readout').count()==1
        assert mini.get_attribute('data-amount').replace(' ','').replace('\xa0','').replace('\u202f','')=='2079,00гривень'
        assert abs(top(page)-initial)<=1
        page.locator('#iw').fill('94')
        page.wait_for_function("document.querySelector('.form-head .edit-readout').dataset.amount.replace(/\\s/g,'')==='924,00гривень'")
        # In hardware focus mode, the editor and compact payout are both visible.
        page.wait_for_function("(()=>{const a=document.activeElement.getBoundingClientRect(),h=document.querySelector('.dock').getBoundingClientRect();return a.top>=-1 && a.bottom<=innerHeight+1 && (a.top>=h.bottom-1||a.bottom<=h.top+1);})()")
        assert mini.locator('.tube').count()>0
        assert page.evaluate("()=>{const a=[...document.querySelectorAll('[id]')].map(e=>e.id);return a.length===new Set(a).size}")
        if width==375:
          page.screenshot(path=out/f'{name}-{theme}-edit.png',animations='disabled')
          for height_ in (390,330):
            page.set_viewport_size({'width':width,'height':height_})
            page.wait_for_timeout(240)
            # Manual scroll if needed is a deliberate user action, not page code.
            page.locator('#iw').scroll_into_view_if_needed()
            assert mini.is_visible() and mini.locator('.tube').count()>0
            assert page.locator('#iw').bounding_box()['y']>=0 and page.locator('#iw').bounding_box()['y']+page.locator('#iw').bounding_box()['height']<=height_
            page.screenshot(path=out/f'{name}-{theme}-edit-{height_}.png',animations='disabled')
          # A very large amount uses the same physical cathodes as the hero,
          # without abbreviation, layout overflow or a separate calculation.
          page.locator('#salary').fill('10000000')
          page.wait_for_function("document.querySelector('.form-head .edit-readout').dataset.amount===document.querySelector('#net').getAttribute('aria-label')")
          assert mini.locator('.tube-live-core').count()==page.locator('#net .tube-live-core').count()>5
          assert mini.locator('.tube-live-core').evaluate_all("es=>es.map(e=>e.getAttribute('d'))")==page.locator('#net .tube-live-core').evaluate_all("es=>es.map(e=>e.getAttribute('d'))")
          assert mini.locator('.mini-tubes').evaluate("e=>e.getBoundingClientRect().right <= document.querySelector('#clear').getBoundingClientRect().left")
          page.locator('#salary').fill('garbage')
          page.wait_for_function("document.querySelector('.form-head .edit-readout').dataset.amount==='Результат відсутній'")
          assert mini.locator('.tube:not(.off)').count()==0
          page.locator('#salary').fill('10000')
          assert page.locator('.mini-tubes:visible').count()==1
          # Without dismissing the editor, use the same theme update path. The
          # OS can also change color preference while a keyboard is present.
          page.evaluate("document.querySelector('#theme').click()")
          page.wait_for_function("document.activeElement.id==='salary' && document.documentElement.hasAttribute('data-softboard')")
          assert mini.is_visible() and mini.locator('.tube').count()>0
          page.evaluate("document.querySelector('#theme').click()")
          page.locator('#iw').focus()
          # Clear remains reachable by ordinary scrolling, not header displacement.
          page.evaluate("()=>scrollBy(0,document.querySelector('#clear').getBoundingClientRect().top - document.querySelector('.dock').getBoundingClientRect().bottom - 8)")
          page.wait_for_function("()=>{const e=document.querySelector('#clear'),b=e.getBoundingClientRect(),hit=document.elementFromPoint(b.x+b.width/2,b.y+b.height/2);return !!hit&&e.contains(hit)}",timeout=1800)
          assert page.evaluate("()=>new Set([...document.querySelectorAll('[id]')].map(e=>e.id)).size===document.querySelectorAll('[id]').length")
        page.locator('#iw').blur();page.set_viewport_size(dict(width=width,height=height))
        page.wait_for_function("!document.documentElement.hasAttribute('data-softboard')")
        assert page.locator('#iw').input_value()=='94'
        rows.append(dict(engine=name,width=width,theme=theme,headerTop=initial,scroll=round(y),footerClear=round(height-footer['y']-footer['height']),editHeight=460))
        # Exercise actual standalone CSS, with synthetic nonzero iOS insets.
        # This is a media-query substitution, not a Safari chrome emulator.
        page.evaluate(r"""() => {
          for (const sheet of document.styleSheets) for(const rule of sheet.cssRules) {
            if(rule.media && /display-mode:\s*standalone/.test(rule.media.mediaText))
              rule.media.mediaText=rule.media.mediaText.replace(/\(display-mode:\s*standalone\)/g,'(min-width: 0px)');
          }
          scrollTo(0,0);
        }""")
        page.wait_for_timeout(60)
        assert page.locator('.dock').evaluate("e=>getComputedStyle(e).position")== 'fixed'
        if width==375:
          page.screenshot(path=out/f'{name}-{theme}-standalone-sim.png',animations='disabled')
        # No extra qualification pixels tacked onto standalone height. One root
        # scroller; no synthetic fixed overlay drawing a second contrasting edge.
        result=page.evaluate("""() => {const r=document.documentElement,b=document.body,s=document.scrollingElement,
          f=document.querySelector('.app-foot'),header=document.querySelector('.dock');
          return {rootScroller:s===r,rootBG:getComputedStyle(r).backgroundColor,
            rootImage:getComputedStyle(r).backgroundImage,rootSize:getComputedStyle(r).backgroundSize,
            rootAttachment:getComputedStyle(r).backgroundAttachment,rootFilter:getComputedStyle(r).filter,
            canvasTheme:r.dataset.theme,bodyImage:getComputedStyle(b).backgroundImage,
            bodyBG:getComputedStyle(b).backgroundColor,overlay:getComputedStyle(r,'::before').content,
            rubberBand:getComputedStyle(r).overscrollBehaviorY,folioTransform:getComputedStyle(header).transform,
            footerEnd:f.getBoundingClientRect().bottom+scrollY,h:s.scrollHeight,
            width:s.scrollWidth,vh:innerHeight,meta:document.querySelector('#page-theme-color').content};
        }""")
        assert result['rootScroller'] and result['width']==width
        assert abs(result['h']-result['footerEnd'])<=1,result
        assert result['rubberBand']=='auto' and result['folioTransform']=='none',result
        # R18 accepted texture is the only root image; the single uniform
        # wash and 384px tile are background paint, not a fixed overlay.
        expected='grain-ceramic-dark.png' if result['canvasTheme']=='dark' else 'grain-film-light.png'
        assert result['overlay'] in ('normal','none') and result['bodyImage']=='none',result
        assert result['rootImage'].count('linear-gradient(')==1 and result['rootImage'].count('url(')==1 and expected in result['rootImage'],result
        assert '384px 384px' in result['rootSize'] and 'fixed' not in result['rootAttachment'] and result['rootFilter']=='none',result
        assert result['bodyBG']=='rgba(0, 0, 0, 0)',result
        rgb=tuple(bytes.fromhex(result['meta'][1:]))
        assert result['rootBG']==('rgb(%d, %d, %d)'%rgb),result
        header_y=top(page)
        for fraction in (1,0.5,0):
          page.evaluate('v=>scrollTo(0,v)',round((result['h']-result['vh'])*fraction))
          page.wait_for_timeout(30)
          assert abs(top(page)-header_y)<=1
          assert abs(page.evaluate('scrollY')-(result['h']-result['vh'])*fraction)<=2
        # User can naturally bring either editor to a tappable point; tapping
        # and selecting text must not alter the island's geometry.
        for sel in ('#salary','#iw'):
          field=page.locator(sel);field.scroll_into_view_if_needed();field.tap()
          assert field.evaluate('e=>document.activeElement===e') and abs(top(page)-header_y)<=1
        page.locator('#iw').blur()
        for _ in range(2):
          page.locator('#theme').tap()
          page.wait_for_function("""() => {let color=document.querySelector('#page-theme-color').content;
             let rgb=[1,3,5].map(p=>parseInt(color.slice(p,p+2),16)).join(', ');
             return getComputedStyle(document.documentElement).backgroundColor==='rgb('+rgb+')'}""")
          assert abs(top(page)-header_y)<=1
        rows[-1]['standaloneMaxScroll']=result['h']-result['vh']
        rows[-1]['standaloneGeometry']=result
        page.close()
    browser.close()
server.shutdown()
(out/'native-r6.json').write_text(json.dumps(rows,indent=2))
print(f'{len(rows)} mobile cases: stationary Folio, continuous scrolling, 44/34 synthetic insets, footer, 460px editing and current net; one canvas across standalone scroll and live theme changes. {out}',flush=True)
