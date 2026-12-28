"""Device-shaped browser checks. A resized viewport is NOT an iOS software keyboard."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json, os, tempfile
from playwright.sync_api import sync_playwright

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

root=Path(__file__).resolve().parents[1]
evidence=Path(os.environ.get("PHSR_EVIDENCE_DIR",tempfile.mkdtemp(prefix="phsr-ios-")))
evidence.mkdir(parents=True,exist_ok=True)
server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(root)))
Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/"
results=[]
with sync_playwright() as p:
    for engine in ("chromium","webkit"):
        browser=getattr(p,engine).launch(executable_path=os.getenv("PHSR_CHROMIUM_EXECUTABLE") if engine=="chromium" else None)
        for theme in ("light","dark"):
            for w,h in [(320,690),(375,812),(393,852)]:
                page=browser.new_page(is_mobile=True,has_touch=True,color_scheme=theme,
                                      viewport={"width":w,"height":h},device_scale_factor=2)
                page.goto(url);page.locator("#lenses li").first.wait_for()
                page.evaluate("document.fonts.ready")
                assert not page.locator(".portrait-hint").is_visible()
                viewport=page.locator('meta[name="viewport"]').get_attribute("content")
                assert "viewport-fit=cover" in viewport and "user-scalable=no" in viewport and "maximum-scale=1" in viewport
                assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
                assert page.get_by_role("heading", name="Поверніть телефон вертикально").count()==0
                assert page.locator(".brand").evaluate("e=>(getComputedStyle(e).userSelect || getComputedStyle(e).webkitUserSelect)")== "none"
                assert page.locator("input").evaluate_all("""es=>es.length===4&&es.every(e=>
                    parseFloat(getComputedStyle(e).fontSize)>=16&&(getComputedStyle(e).userSelect || getComputedStyle(e).webkitUserSelect)==='text'&&
                    e.inputMode==='decimal'&&!e.spellcheck&&e.getAttribute('autocapitalize')==='off')""")
                for id,num in (("salary","10000"),("tax","23"),("otc","99,99"),("iw","100")):page.locator("#"+id).fill(num)
                page.locator("#salary").focus()
                page.locator("#salary").evaluate("e=>e.setSelectionRange(1,4)")
                page.keyboard.insert_text("234")
                assert page.locator("#salary").input_value()=="12340" # replace selected text, not append
                page.locator("#salary").fill("10000")
                for id in ("tax","otc","iw"):
                    page.keyboard.press("Enter");assert page.evaluate("document.activeElement.id")==id
                page.keyboard.press("Enter");assert page.evaluate("document.activeElement.id")!="iw"
                assert page.locator("#net").get_attribute("aria-label").replace(" ","").replace("\xa0","")=="2079,00гривень"
                # A truly shortened portrait layout (e.g. embedded webviews), not an OS keyboard.
                page.locator("#iw").focus()
                short={320:260,375:330,393:335}[w]
                page.set_viewport_size({"width":w,"height":short})
                # Headless WebKit delivers synthetic resize/scroll events late;
                # R30 and release both eventually rescue (4.4–5 s observed).
                # Keep the exact geometry gate with a bounded 8 s allowance.
                page.wait_for_function("""() => {const e=document.querySelector('#iw').getBoundingClientRect();
                  return e.bottom<=innerHeight+1 && e.top>=-1}""",timeout=8000)
                assert page.evaluate("document.activeElement.id")=="iw" and not page.locator(".portrait-hint").is_visible()
                scroll=page.evaluate("scrollY");page.wait_for_timeout(250);assert page.evaluate("scrollY")==scroll
                if w==375:page.screenshot(path=evidence/f"{engine}-{theme}-keyboard-resize.png")
                page.set_viewport_size({"width":w,"height":h})
                page.wait_for_timeout(200)
                assert page.locator("#iw").input_value()=="100" and page.evaluate("document.activeElement.id")=="iw"
                page.locator("#iw").blur()
                for landscape in [(568,320),(844,390),(932,430)]:
                    page.set_viewport_size(dict(zip(("width","height"),landscape)))
                    assert page.locator(".portrait-hint").is_visible() and not page.locator(".shell").is_visible()
                    assert page.get_by_role("heading", name="Поверніть телефон вертикально").is_visible()
                if w==375:page.screenshot(path=evidence/f"{engine}-{theme}-rotation.png")
                page.set_viewport_size({"width":w,"height":h});assert page.locator(".shell").is_visible()
                assert page.locator("#otc").input_value()=="99,99" and page.locator("#iw").input_value()=="100"
                results.append((engine,browser.version,theme,w,short))
                page.close()
        desktop=browser.new_page(is_mobile=False,has_touch=False,viewport={"width":812,"height":375})
        desktop.goto(url);assert desktop.locator(".shell").is_visible() and not desktop.locator(".portrait-hint").is_visible()
        desktop.close();browser.close()
server.shutdown()
print(json.dumps(results,ensure_ascii=False))
print("12 mobile cases + 2 mouse landscape controls PASS; OS keyboard not simulated; artifacts:",evidence)
