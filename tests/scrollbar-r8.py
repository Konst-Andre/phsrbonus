"""Verify the scrollable document's top-left pixel, not native iOS rubber-band."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from pathlib import Path
import io, os, json
from PIL import Image
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT));Thread(target=server.serve_forever,daemon=True).start()
results=[]
with sync_playwright() as play:
    for engine in ('chromium','webkit'):
        browser=getattr(play,engine).launch(executable_path=os.environ.get('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
        for theme in ('light','dark'):
            for width in (320,375,393):
                page=browser.new_page(viewport={'width':width,'height':690},device_scale_factor=2,is_mobile=True,has_touch=True,color_scheme=theme,service_workers='block')
                page.goto(f'http://127.0.0.1:{server.server_port}/');page.locator('#lenses li').first.wait_for();page.evaluate('document.fonts.ready');page.wait_for_timeout(120)
                r=page.evaluate('''()=>{const d=document.documentElement,s=getComputedStyle(d);return {width:d.clientWidth,scrollWidth:d.scrollWidth,height:d.scrollHeight,vertical:s.overscrollBehaviorY,color:s.scrollbarColor,coarse:matchMedia('(hover:none) and (pointer:coarse)').matches}}''')
                assert r['width']==r['scrollWidth']==width and r['height']>690 and r['vertical']=='auto',r
                assert r['coarse'] and r['color']!='auto',r
                im=Image.open(io.BytesIO(page.screenshot())).convert('RGB');corner=im.getpixel((0,0));base=im.getpixel((8,8));assert corner==base,(engine,theme,width,corner,base)
                page.evaluate('scrollTo(0,100)');page.wait_for_timeout(60);assert page.evaluate('scrollY')>0
                r.update(engine=engine,theme=theme,width=width,pixel=corner)
                results.append(r);print(r,flush=True);page.close()
        browser.close()
server.shutdown();print(f'{len(results)} checks passed; physical rubber-band not emulated')
