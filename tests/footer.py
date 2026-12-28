"""Actual document chrome and credit; native Safari bars are not in these frames."""
import json
import os
import tempfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_): pass

root = Path(__file__).resolve().parents[1]
out = Path(os.getenv("PHSR_EVIDENCE_DIR") or tempfile.mkdtemp(prefix="phsr-edges-"))
out.mkdir(parents=True, exist_ok=True)
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(root)))
Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/"
results = []
edge = {"dark": "#23272b", "light": "#deddd9"}

def assert_tint(page, theme):
    page.wait_for_function("""([name,color])=>{
       const html=document.documentElement, metas=[...document.querySelectorAll('meta[name="theme-color"]')];
       const first=metas.find(m=>!m.media||matchMedia(m.media).matches);
       return html.dataset.theme===name && first?.content===color &&
         getComputedStyle(html).getPropertyValue('--page-edge').trim()===color &&
         getComputedStyle(html).colorScheme===name;
    }""", arg=[theme,edge[theme]])

with sync_playwright() as p:
  for name in ("webkit","chromium"):
    browser = getattr(p,name).launch(executable_path=os.getenv("PHSR_CHROMIUM_EXECUTABLE") if name=="chromium" else None)
    for scheme in ("light","dark"):
      for width in (320,375,393):
        page = browser.new_page(viewport={"width":width,"height":812}, device_scale_factor=1, color_scheme=scheme,
                                reduced_motion="reduce", has_touch=True,is_mobile=True)
        page.goto(url)
        page.locator("#lenses li").first.wait_for()
        page.evaluate("document.fonts.ready"); assert_tint(page, scheme)
        credit = page.get_by_role("link", name="KonstAndre, розробник у Telegram")
        assert credit.get_attribute("href")=="https://t.me/Konst_Andre" and credit.inner_text()=="KonstAndre"
        release=json.loads((root/"release.json").read_text())
        assert page.get_by_role("contentinfo").is_visible() and page.locator(".build-id").inner_text()=="v"+release["version"]
        assert credit.bounding_box()["height"] >= 44
        vp=page.locator('meta[name=viewport]').get_attribute('content')
        assert 'viewport-fit=cover' in vp and 'maximum-scale=1' in vp and 'user-scalable=no' in vp
        for id,v in [('salary','10000'),('otc','99'),('iw','100')]: page.locator('#'+id).fill(v)
        page.locator('#iw').blur()
        # Inject synthetic insets to exercise nonzero branches on both engines,
        # without drawing fake device UI or claiming hardware evidence.
        page.add_style_tag(content=":root{--inset-top:44px;--inset-bottom:34px}")
        geo=page.evaluate("""() => {let box=e=>e.getBoundingClientRect(), q=s=>document.querySelector(s),
          dock=box(q('.dock')),footer=box(q('.app-foot')),link=box(q('.maker')),ver=box(q('.build-id'));
          return [dock.top+scrollY,footer.bottom+scrollY,document.documentElement.scrollHeight,
                  document.documentElement.scrollWidth,link.right<=ver.left,
                  getComputedStyle(q('.app-foot')).paddingBottom, link.left>=0&&ver.right<=innerWidth]}""")
        assert geo[0]==58 and abs(geo[1]-geo[2])<=1 and geo[3]==width and geo[4:] == [True,"42px",True],geo
        if width==375:
            page.screenshot(path=out/f'{name}-{scheme}-edges.png',full_page=True)
        other="light" if scheme=="dark" else "dark"
        page.emulate_media(color_scheme=other); assert_tint(page,other)
        page.locator("#theme").click(); assert_tint(page,scheme)
        page.reload(); assert_tint(page,scheme)  # explicit choice beats opposite system
        assert page.locator('#salary').input_value()==""
        results.append(dict(engine=name,version=browser.version,theme=scheme,width=width,geometry=geo))
        page.close()
    browser.close()
server.shutdown()
(out/"footer-results.json").write_text(json.dumps(results,indent=2))
print(f"{len(results)} cases passed: initial/system/explicit/persisted tint, footer, synthetic 44/34 insets. Evidence {out}")
