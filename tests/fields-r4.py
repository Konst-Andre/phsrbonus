"""R4 inlaid control and Ukrainian typography checks in Chromium/WebKit.

Run: python3 tools/bootstrap-browser-tests.py -- python3 tests/fields-r4.py
Optional PHSR_FIELDS_DIR emits full phone and font-comparison screenshots.
"""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = Path(os.environ["PHSR_FIELDS_DIR"]).resolve() if "PHSR_FIELDS_DIR" in os.environ else None
DATA = (("salary", "Оклад брутто", "₴"), ("tax", "Податки", "%"),
        ("otc", "План OTC", "%"), ("iw", "План IW", "%"))
FONT_OPTIONS = (("Exo", "instrument"), ("Plex", "editorial"), ("PlexMono", "lab"))


class QuietServer(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def snapshot(page, engine, theme, keep_fonts):
    page.locator("#salary").fill("10000")
    page.locator("#otc").fill("98")
    page.locator("#iw").fill("100")
    page.locator("#iw").blur()
    page.evaluate("document.fonts.ready")
    page.screenshot(path=OUTPUT / f"{engine}-{theme}-phone.png", full_page=True)
    if keep_fonts:
        for name, variant in FONT_OPTIONS:
            page.evaluate(
                """async (font) => {
                    document.documentElement.style.setProperty('--phsr-lettering', font + ', sans-serif');
                    await document.fonts.load('550 12px ' + font, 'Оклад брутто План Нараховано');
                    await document.fonts.ready;
                }""", name)
            page.locator(".inputs").screenshot(path=OUTPUT / f"{engine}-{theme}-{variant}.png")
        page.evaluate("document.documentElement.style.removeProperty('--phsr-lettering')")


def check_controls(page):
    for id, label, unit in DATA:
        field = page.get_by_role("textbox", name=label, exact=True)
        expect(field).to_be_visible()
        geometry = field.evaluate("""(input) => {
          const row = input.closest('.input-row'), cap = row.querySelector('.field-legend'),
                symbol = row.querySelector('.field-unit'), a = row.getBoundingClientRect(),
                b = cap.getBoundingClientRect(), c = symbol.getBoundingClientRect(),
                style = getComputedStyle(input);
          const numeralStart = input.getBoundingClientRect().top + parseFloat(style.paddingTop);
          return {
            inside: a.top < b.top && a.left < b.left && a.right > b.right && a.bottom > c.bottom,
            native: input.tagName === 'INPUT' && input.inputMode === 'decimal' && !input.disabled,
            numberHeight: input.getBoundingClientRect().height,
            fontSize: parseFloat(style.fontSize),
            font: style.fontFamily,
            capFont: getComputedStyle(cap).fontFamily,
            capAboveNumber: b.bottom <= numeralStart + 5,
            symbol: symbol.textContent,
            decorative: symbol.getAttribute('aria-hidden'),
          };
        }""")
        assert geometry["inside"] and geometry["capAboveNumber"] and geometry["native"], geometry
        assert geometry["numberHeight"] >= 44 and geometry["fontSize"] >= 16, geometry
        assert geometry["font"].startswith("NixieWire") and geometry["capFont"].startswith("Exo"), geometry
        assert geometry["symbol"] == unit and geometry["decorative"] == "true", geometry
        assert field.get_attribute("aria-describedby") == f"{id}Unit {id}Error"
        description={"salary":"У гривнях","tax":"У відсотках. Типове значення калькулятора: 23%. Можна змінити."}.get(id,"У відсотках")
        expect(field).to_have_accessible_description(description)
    button = page.get_by_role("button", name="Очистити введені дані", exact=True)
    box = button.bounding_box()
    assert box["width"] >= 44 and box["height"] >= 44, box
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check_editing(page):
    salary = page.get_by_role("textbox", name="Оклад брутто", exact=True)
    page.locator(".field-legend").first.tap(position={"x": 15, "y": 5}, force=True)
    expect(salary).to_be_focused()
    assert salary.evaluate("""e => getComputedStyle(e.closest('.input-row'), '::after').boxShadow !== 'none'""")
    salary.fill("10000")
    page.get_by_role("textbox", name="План OTC", exact=True).fill("98")
    page.get_by_role("textbox", name="План IW", exact=True).fill("100")
    assert page.locator("#net").get_attribute("aria-label").replace("\xa0", " ").replace(" ", "") == "2079,00гривень"
    page.get_by_role("textbox", name="План IW", exact=True).fill("no")
    expect(page.locator("#iwError")).to_have_text("Введіть число")
    expect(page.get_by_role("textbox", name="План IW", exact=True)).to_have_attribute("aria-invalid", "true")
    expect(page.locator("#iw")).to_have_accessible_description("У відсотках Введіть число")
    page.get_by_role("button", name="Очистити введені дані", exact=True).tap()
    expect(salary).to_have_value("")
    expect(page.locator("#otc")).to_have_value("")
    expect(page.locator("#iw")).to_have_value("")
    expect(page.locator("#tax")).to_have_value("23")
    expect(page.locator("#iwError")).to_have_text("")


def main():
    if OUTPUT:
        OUTPUT.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietServer, directory=ROOT))
    Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/"
    try:
        with sync_playwright() as playwright:
            for engine in ("chromium", "webkit"):
                browser = getattr(playwright, engine).launch(
                    executable_path=os.environ.get("PHSR_CHROMIUM_EXECUTABLE") if engine == "chromium" else None,
                )
                for theme in ("light", "dark"):
                    for width in (320, 375, 393):
                        page = browser.new_page(viewport={"width": width, "height": 690 if width == 320 else 812},
                                                device_scale_factor=2, is_mobile=True, has_touch=True,
                                                color_scheme=theme, reduced_motion="reduce")
                        page.goto(url)
                        page.wait_for_selector("#lenses li")
                        page.evaluate("document.fonts.ready")
                        check_controls(page)
                        check_editing(page)
                        if OUTPUT and width == 375:
                            snapshot(page, engine, theme, engine == "webkit")
                        page.close()
                        print(f"{engine} {browser.version}, {theme}, {width}px: R4 fields PASS", flush=True)
                    keyboard = browser.new_page(viewport={"width": 375, "height": 812}, color_scheme=theme)
                    keyboard.goto(url)
                    keyboard.wait_for_selector("#lenses li")
                    keyboard.locator("#clear").focus()
                    keyboard.keyboard.press("Tab")
                    expect(keyboard.get_by_role("textbox", name="Оклад брутто", exact=True)).to_be_focused()
                    keyboard.keyboard.press("Tab")
                    expect(keyboard.get_by_role("textbox", name="Податки", exact=True)).to_be_focused()
                    assert keyboard.locator("#tax").evaluate(
                        "(e) => e.matches(':focus-visible') && getComputedStyle(e.closest('.input-row'), '::after').boxShadow !== 'none'"
                    )
                    keyboard.close()
                    print(f"{engine}, {theme}: R4 keyboard PASS", flush=True)
                browser.close()
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
