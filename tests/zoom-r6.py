"""R12 supersedes the R6 scale contract. Chromium compositor touches; WebKit event/geometry checks only (not iOS hardware)."""
import json, os, tempfile
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
root=Path(__file__).resolve().parents[1]
out=Path(os.environ.get('PHSR_EVIDENCE_DIR') or tempfile.mkdtemp(prefix='phsr-zoom-'));out.mkdir(parents=True,exist_ok=True)
s=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=root))
Thread(target=s.serve_forever,daemon=True).start()
results=[]
with sync_playwright() as p:
    for name in ('chromium','webkit'):
        browser=getattr(p,name).launch(executable_path=os.getenv('PHSR_CHROMIUM_EXECUTABLE') if name=='chromium' else None)
        for w,h in ((320,690),(375,812),(393,852)):
            page=browser.new_page(viewport={'width':w,'height':h},is_mobile=True,has_touch=True,service_workers='block')
            page.goto(f'http://127.0.0.1:{s.server_port}/');page.locator('#lenses li').first.wait_for()
            tokens=dict(prop.strip().split('=',1) for prop in page.locator('meta[name=viewport]').get_attribute('content').split(','))
            assert tokens.get('width')=='device-width' and tokens.get('viewport-fit')=='cover' and float(tokens['initial-scale'])==float(tokens['minimum-scale'])==1
            assert float(tokens['maximum-scale'])==1 and tokens['user-scalable']=='no'
            scale=lambda:page.evaluate('visualViewport.scale')
            layout=lambda:page.evaluate('[document.documentElement.clientWidth,document.documentElement.scrollWidth]')
            assert layout()==[w,w] and abs(scale()-1)<.01
            result=dict(engine=name,width=w,initialScale=scale(),layout=layout(),policy='1x fixed; only multi-touch/scale-gesture defaults canceled')
            guards=page.evaluate('''()=>{
                const events=(target,type,touches)=>{
                  const e=new Event(type,{bubbles:true,cancelable:true});
                  if(touches!==undefined)Object.defineProperty(e,'touches',{value:Array.from({length:touches},()=>({}))});
                  return !target.dispatchEvent(e);
                };
                const q=s=>document.querySelector(s), staticText=q('.indicator dt'), input=q('#salary'), link=q('.maker');
                const data={};
                for(const type of ['touchstart','touchmove']){
                  data[type+'One']=events(staticText,type,1);
                  data[type+'Two']=events(staticText,type,2);
                  data[type+'EditorOne']=events(input,type,1);
                  data[type+'EditorTwo']=events(input,type,2);
                }
                for(const type of ['gesturestart','gesturechange','gestureend'])data[type]=events(staticText,type);
                for(const type of ['contextmenu','selectstart']){
                  data[type+'Static']=events(staticText,type);
                  data[type+'Editor']=events(input,type);
                  data[type+'Link']=events(link,type);
                }
                return data;
            }''')
            assert all(v==('Two' in k or k.startswith('gesture') or k.endswith('Static')) for k,v in guards.items()),guards
            assert page.evaluate("getComputedStyle(document.documentElement).overscrollBehaviorY==='auto'")
            assert page.locator('html,body,.inputs,.input-row input').evaluate_all('es=>es.every(e=>getComputedStyle(e).touchAction==="auto")')
            assert page.locator('.dock,.hero,.scale,.app-foot').evaluate_all('es=>es.every(e=>getComputedStyle(e).touchAction==="pan-y")')
            # A selected editor survives document selection protection.
            page.locator('#salary').fill('10000')
            page.locator('#salary').focus()
            page.locator('#salary').evaluate("e=>e.setSelectionRange(1,4)")
            page.keyboard.insert_text('234')
            assert page.locator('#salary').input_value()=='12340'
            page.locator('#salary').blur()
            # A static DOM range cannot remain selected; wait for selectionchange.
            page.evaluate("""()=>{const r=document.createRange();r.selectNodeContents(document.querySelector('.indicator dt')); const s=getSelection();s.removeAllRanges();s.addRange(r);document.dispatchEvent(new Event('selectionchange'));}""")
            assert page.evaluate("getSelection().isCollapsed"),page.evaluate("({activeElement:document.activeElement.tagName,anchor:getSelection().anchorNode?.parentElement?.tagName,focus:getSelection().focusNode?.parentElement?.tagName})")
            page.evaluate("scrollTo(0,0)")
            result['guardCases']=guards
            if name=='chromium':
                c=page.context.new_cdp_session(page)
                def pinch(start,end):
                    # Supply two real independent contacts, not a script that
                    # writes pageScaleFactor or a synthetic DOM gesture event.
                    x,y=w//2,h//2
                    pts=lambda d:[{'id':n+1,'x':x+side*d,'y':y,'radiusX':3,'radiusY':3,'force':.5} for n,side in enumerate((-1,1))]
                    c.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':pts(start)})
                    for i in range(1,15):
                        c.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':pts(start+(end-start)*i/14)})
                        page.wait_for_timeout(18)
                    c.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
                    page.wait_for_timeout(160)
                    return scale()
                floor=pinch(85,24)
                enlarged=pinch(24,90)
                returned=pinch(105,15)
                assert all(.99<=v<=1.01 for v in (floor,enlarged,returned)),(floor,enlarged,returned)
                assert layout()==[w,w]
                result.update(touchPinch=[floor,enlarged,returned])
                # Actual single-touch scroll, not just synthetic DOM dispatch.
                page.set_viewport_size({'width':w,'height':480})
                page.evaluate('scrollTo(0,0)')
                origin=page.locator('.dock').bounding_box()['y']
                c.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'id':1,'x':w//2,'y':180}]})
                for i in range(1,12):
                    c.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'id':1,'x':w//2,'y':180-i*12}]})
                    page.wait_for_timeout(20)
                c.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
                page.wait_for_timeout(300)
                assert page.evaluate('scrollY')>45 and abs(page.locator('.dock').bounding_box()['y']-origin)<1
                result['singleTouchScroll']=page.evaluate('scrollY')

            else:
                assert page.locator('html,body').evaluate_all('es=>es.every(e=>getComputedStyle(e).touchAction==="auto")')
                result['touchPinch']='not emulated by desktop WebKit'
            results.append(result);print(result,flush=True);page.close()
        browser.close()
s.shutdown()
(out/'zoom-r6.json').write_text(json.dumps(results,indent=2))
