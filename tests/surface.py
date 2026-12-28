"""Check the Mineral Lens touch surfaces in Chromium and WebKit.

Run via tools/bootstrap-browser-tests.py. Optional PHSR_SURFACE_DIR writes
375 px screenshots; PHSR_BASELINE_CSS adds corresponding before captures.
"""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


class QuietServer(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = Path(os.environ["PHSR_SURFACE_DIR"]) if "PHSR_SURFACE_DIR" in os.environ else None
BASELINE = os.environ.get("PHSR_BASELINE_CSS")
if OUTPUT:
    OUTPUT.mkdir(parents=True, exist_ok=True)

server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietServer, directory=ROOT))
Thread(target=server.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{server.server_port}/"
CASE = """
() => {
  const get = (q) => document.querySelector(q);
  const box = (q) => get(q).getBoundingClientRect();
  const row = get('#salary').closest('.input-row');
  const view = getComputedStyle(row, '::after');
  const btnFace = getComputedStyle(get('#theme'), '::before');
  const lens = get('.lens'), lensStyle = getComputedStyle(lens);
  const pad = getComputedStyle(lens.parentElement, '::before');
  return {
    outline: getComputedStyle(get('#salary')).outlineStyle,
    shadow: view.boxShadow,
    ringInset: view.top,
    ringPointerEvents: view.pointerEvents,
    radiusMatches: view.borderRadius === getComputedStyle(row).borderRadius,
    focusHasUnit: row.matches(':focus-within') && !!row.querySelector('.field-unit'),
    inputFont: parseFloat(getComputedStyle(get('#salary')).fontSize),
    dockMatches: box('.dock').width === box('.hero').width && box('.dock').left === box('.hero').left,
    buttonDiameter: box('#theme').width,
    buttonHeight: box('#theme').height,
    buttonRadius: btnFace.borderRadius,
    buttonInset: btnFace.top,
    buttonBackground: btnFace.backgroundImage,
    buttonMode: document.documentElement.dataset.themeSwitch,
    lens: parseFloat(lensStyle.width),
    pad: parseFloat(pad.width),
    lensCenterOffset: Math.abs((lens.getBoundingClientRect().left - lens.parentElement.getBoundingClientRect().left) + parseFloat(lensStyle.width)/2 - lens.parentElement.getBoundingClientRect().width/2),
    lensTop: lens.getBoundingClientRect().top - lens.parentElement.getBoundingClientRect().top,
    lensBottom: lens.getBoundingClientRect().bottom - lens.parentElement.getBoundingClientRect().top,
    labelTop: lens.parentElement.querySelector('.threshold').getBoundingClientRect().top - lens.parentElement.getBoundingClientRect().top,
    labelBottom: lens.parentElement.querySelector('.threshold').getBoundingClientRect().bottom - lens.parentElement.getBoundingClientRect().top,
    footHeight: parseFloat(pad.height),
    footMode: document.documentElement.dataset.threshold,
    lensTint: getComputedStyle(lens.querySelector('radialGradient > stop')).stopColor,
    hasOverflow: document.body.scrollWidth > innerWidth
  };
}
"""


def open_card(browser, theme, width, touch=True, baseline=False):
    page = browser.new_page(
        viewport={"width": width, "height": 690 if width == 320 else 812},
        device_scale_factor=2, is_mobile=touch, has_touch=touch,
        color_scheme=theme, reduced_motion="reduce",
    )
    if baseline:
        page.route("**/assets/mineral-lens.css",
                   lambda route: route.fulfill(path=BASELINE, content_type="text/css"))
    page.goto(URL)
    page.wait_for_selector("#lenses li")
    page.evaluate("document.fonts.ready")
    for name, value in (("salary", "10000"), ("otc", "98"), ("iw", "100")):
        page.locator("#" + name).fill(value)
    page.locator("#iw").blur()
    return page


with sync_playwright() as playwright:
    for engine in ("chromium", "webkit"):
        browser = getattr(playwright, engine).launch(
            executable_path=os.environ.get("PHSR_CHROMIUM_EXECUTABLE") if engine == "chromium" else None,
        )
        for theme in ("light", "dark"):
            for width in (320, 375, 393):
                page = open_card(browser, theme, width)
                if OUTPUT and width == 375:
                    page.screenshot(path=OUTPUT / f"{engine}-{theme}-after.png", full_page=True)
                page.locator("#salary").tap()
                result = page.evaluate(CASE)
                assert result["outline"] == "none", result
                assert "1px" in result["shadow"] and result["radiusMatches"] and result["focusHasUnit"], result
                assert result["ringInset"] == "0px" and result["ringPointerEvents"] == "none", result
                assert result["inputFont"] >= 16 and not result["hasOverflow"], result
                assert result["dockMatches"] and result["buttonDiameter"] == result["buttonHeight"] == 44, result
                assert result["buttonMode"] == "lens23" and result["buttonRadius"] == "0px" and result["buttonInset"] == "0px" and "url(" in result["buttonBackground"], result
                assert result["footMode"] == "socket" and result["pad"] - result["lens"] == 4 and result["lensCenterOffset"] < .5, result
                assert result["lensTop"]>=0 and result["lensBottom"]<=result["labelTop"] and result["labelBottom"]<=result["footHeight"]+1, result
                assert result["lensTint"] == ("rgb(246, 247, 239)" if theme == "light" else "rgb(72, 81, 83)"), result
                if OUTPUT and width == 375:
                    page.locator(".inputs").screenshot(path=OUTPUT / f"{engine}-{theme}-after-focus.png")
                print(f"{engine} {browser.version}, {theme}, {width}px: touch surfaces PASS", flush=True)
                page.close()

            desktop = open_card(browser, theme, 375, touch=False)
            desktop.locator("#salary").focus()
            desktop.keyboard.press("Tab")
            assert desktop.locator("#tax").evaluate(
                "(e) => document.activeElement === e && e.matches(':focus-visible') "
                "&& getComputedStyle(e.closest('.input-row'), '::after').boxShadow !== 'none'"
            )
            desktop.close()
            if OUTPUT and BASELINE:
                old = open_card(browser, theme, 375, baseline=True)
                old.screenshot(path=OUTPUT / f"{engine}-{theme}-before.png", full_page=True)
                old.locator("#salary").tap()
                old.locator(".inputs").screenshot(path=OUTPUT / f"{engine}-{theme}-before-focus.png")
                old.close()
        browser.close()
server.shutdown()
