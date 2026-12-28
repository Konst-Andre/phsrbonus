"""Exercise all UI-motion presets against the real #38 entrypoint."""
import re
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from PIL import Image, ImageChops
from pathlib import Path
from threading import Thread
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright

PROJECT = Path(__file__).resolve().parent.parent
PRESETS = ('satin', 'pulse', 'glaze')
NET = '#net'
PREVIEW_INJECT = '<link rel="stylesheet" href="./assets/ui-motion.css">'

class Server(SimpleHTTPRequestHandler):
    # Keep calculation/rendering intact, but isolate the UI-motion controller
    # from the default motion wiring after the two modules are integrated.
    # Baseline receives neither controller; preview receives exactly one
    # selected UI controller. The integrated app has separate end-to-end tests.
    def send_text(self, body, content_type):
        payload = body.encode()
        self.send_response(200)
        self.send_header('Content-Type', content_type + '; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        return BytesIO(payload)

    def log_message(self, *args):
        pass

    def send_head(self):
        request = urlparse(self.path)
        if request.path in ('/', '/index.html'):
            variant = parse_qs(request.query).get('ui-motion', [''])[0]
            body = re.sub(
                r'<link[^>]+href="\./assets/ui-motion\.css"[^>]*>|<script[^>]*>[^<]*installUIMotion[^<]*</script>',
                '', (PROJECT/'index.html').read_text()
            )
            if variant in PRESETS:
                body = body.replace('</head>', PREVIEW_INJECT + '</head>').replace(
                    '</body>', '<script type="module">import {installUIMotion} '
                    'from "./assets/ui-motion.mjs"; '
                    f'window.previewMotion = installUIMotion({{variant:{variant!r}}});'
                    '</script></body>'
                )
            return self.send_text(body, 'text/html')
        if request.path == '/assets/instrument.mjs':
            body = (PROJECT/'assets/instrument.mjs').read_text()
            body = re.sub(
                r"^ *(?:import\s+\{\s*(?:installUIMotion(?:, changeThemeSmoothly)?|createNixieMotion)\s*\}.*;|"
                r"const lampMotion = createNixieMotion\(.*;|"
                r"lampMotion\.update\(.*;|document\.addEventListener\('phsr:edit-optics'.*;|(?:const uiMotion=)?installUIMotion\(.*;) *$",
                '', body, flags=re.M
            )
            body = "import {changeThemeSmoothly} from './ui-motion.mjs';\n" + body
            return self.send_text(body, 'text/javascript')
        return super().send_head()

def serve():
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Server, directory=PROJECT))
    Thread(target=server.serve_forever, daemon=True).start()
    return server, f'http://127.0.0.1:{server.server_port}/'

def web(page, base, preset):
    page.goto(base + '?ui-motion=' + preset)
    page.wait_for_function('window.previewMotion !== undefined')
    page.evaluate('document.fonts.ready')

def settle(page):
    page.wait_for_function('!document.querySelector(".ui-motion-effect,.ui-motion-veil")')

def ready(page, plan1='95', plan2='94.99'):
    for id, value in [('salary','10000'), ('otc',plan1), ('iw',plan2)]:
        page.locator('#' + id).fill(value)

def assert_state(page, state):
    assert page.locator('html').get_attribute('data-ui-motion-state') == state

def unt(preset, browser, base, theme, width):
    context = browser.new_context(viewport={'width':width, 'height':812},
                                  device_scale_factor=1, has_touch=True, is_mobile=True,
                                  service_workers='block', color_scheme=theme)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda e:errors.append(str(e)))
    web(page, base, preset)
    assert_state(page, 'incomplete')
    assert page.locator(NET).get_attribute('aria-label') == 'Результат відсутній'
    assert page.locator('html').get_attribute('data-theme') == theme
    assert page.locator('.ui-motion-effect,.ui-motion-veil').count() == 0
    # Same engine, viewport, theme, initial and settled calculation, pixel equality.
    baseline = context.new_page()
    baseline.goto(base)
    baseline.wait_for_selector('#lenses li')
    baseline.evaluate('document.fonts.ready')
    baseline.wait_for_function("document.readyState==='complete'")
    # Compare visible settled font paint, not a font-display:block frame in
    # a background tab. Only negligible compositor rounding is tolerated.
    def settled_image(tab):
        tab.bring_to_front()
        tab.evaluate("async()=>{await document.fonts.load('565 11px Exo','Оклад брутто Податки План OTC IW');await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}")
        return tab.screenshot()
    compared=settled_image(page);reference=settled_image(baseline)
    if compared!=reference and os.getenv('PHSR_UI_MOTION_OUT'):
        root=Path(os.environ['PHSR_UI_MOTION_OUT']);root.mkdir(parents=True,exist_ok=True)
        (root/f'{preset}-{theme}-{width}-motion.png').write_bytes(compared)
        (root/f'{preset}-{theme}-{width}-plain.png').write_bytes(reference)
    if compared!=reference:
        a,b=(Image.open(BytesIO(x)).convert('RGB') for x in (compared,reference))
        assert a.size==b.size
        d=ImageChops.difference(a,b)
        largest=max(max(channel) for channel in d.getextrema())
        differing=sum(max(px)>1 for px in d.getdata())
        assert largest<=5 and differing<=a.width*a.height*.0001,(largest,differing,a.size)

    baseline.close()
    page.bring_to_front()
    page.locator('#salary').focus()
    assert page.locator('.input-row .ui-motion-effect').count() == 0
    assert page.locator('#salary').evaluate("e=>e===document.activeElement && getComputedStyle(e.closest('.input-row'), '::after').boxShadow !== 'none'")
    ready(page, '94.99', '89')
    assert_state(page, 'zero')
    assert page.locator('#panelRate').text_content() == '0%'
    assert page.locator(NET).get_attribute('aria-label') == '0,00 гривень'
    assert '0%' in page.get_by_role('status').filter(has_text='Розрахунок завершено').text_content()
    assert page.locator('.indicator [data-cue=zero]').count() == 3
    settle(page)
    page.wait_for_timeout(125)  # Minimum per-surface cue interval, not calculation delay.
    page.locator('#otc').fill('95')
    assert_state(page, 'ready')
    assert page.locator('#panelRate').text_content() == '3%'
    assert page.locator(NET).get_attribute('aria-label') == '231,00 гривень'
    assert page.locator('.indicator [data-cue=ready]').count() == 3
    # Invalid, incomplete and no bonus never leave stale numeric totals.
    page.locator('#iw').fill('foo')
    assert_state(page, 'invalid')
    assert page.locator('[aria-invalid=true]').count() == 1
    assert page.locator(NET).get_attribute('aria-label') == 'Результат відсутній'
    assert page.locator('#gross').text_content() == '—'
    assert 'План IW' in page.locator('.ui-motion-sr').text_content()
    assert page.locator('.indicator .ui-motion-effect').count() == 0
    assert page.locator('.input-row [data-cue=invalid]').count() == 1
    page.locator('#iw').fill('')
    assert_state(page, 'incomplete')
    assert page.locator('.input-row [data-cue=invalid]').count() == 0
    # This rapid sequence must calculate latest values immediately.
    for v in ('1','10','100','-1','0','96','99.99','100'):
        page.locator('#iw').fill(v)
    assert_state(page, 'ready')
    assert page.locator('#iw').input_value() == '100'
    assert page.locator('#panelRate').text_content() == '18%'
    assert page.locator(NET).get_attribute('aria-label').replace('\u00a0',' ') == '1 386,00 гривень'
    page.locator('#tax').fill('100')
    assert_state(page, 'ready')
    assert page.locator(NET).get_attribute('aria-label') == '0,00 гривень'
    assert 'нижчі' not in page.locator('.ui-motion-sr').text_content()

    page.locator('#theme').click()
    end_theme = 'light' if theme == 'dark' else 'dark'
    page.wait_for_function('t=>document.documentElement.dataset.theme===t',arg=end_theme)
    assert page.locator('html').evaluate('(e)=>getComputedStyle(e).getPropertyValue("--ui-ready-tint").trim()') == (
        '#ffcd91' if end_theme == 'light' else '#e88046'
    )
    assert page.evaluate("!document.querySelector('.ui-motion-veil') && !document.documentElement.dataset.uiThemeSwap")
    assert page.locator('#iw').input_value() == '100'
    assert page.locator('#tax').input_value() == '100'
    page.locator('#clear').click()
    assert_state(page, 'incomplete')
    assert page.locator('#tax').input_value() == '100'
    assert [page.locator('#'+id).input_value() for id in ('salary','otc','iw')] == ['', '', '']
    assert page.evaluate('Object.keys(localStorage)') == ['phsr_theme']
    assert page.evaluate('document.documentElement.scrollWidth === innerWidth')
    settle(page)
    assert not errors,errors
    context.close()

def reduced(browser, base, preset, theme):
    page = browser.new_page(viewport={'width':320,'height':812}, color_scheme=theme,
                            reduced_motion='reduce', is_mobile=True, has_touch=True)
    web(page, base, preset)
    ready(page)
    page.locator('#iw').fill('bad')
    assert_state(page,'invalid')
    assert page.locator('#iwError').text_content() == 'Введіть число'
    page.locator('#iw').fill('94.99')
    page.locator('#otc').fill('94.99')
    assert_state(page,'zero')
    page.locator('#theme').click()
    assert page.locator('.ui-motion-effect,.ui-motion-veil').count() == 0
    assert page.evaluate('document.getAnimations().length') == 0
    page.close()

def main():
    server, base = serve()
    full = reduced_count = 0
    with sync_playwright() as p:
        for engine in ('chromium','webkit'):
            browser = getattr(p, engine).launch(
                executable_path=os.getenv('PHSR_CHROMIUM_EXECUTABLE') if engine == 'chromium' else None
            )
            smoke = os.environ.get('PHSR_UI_MOTION_SMOKE') == '1'
            for variant in (('satin',) if smoke else PRESETS):
                for theme in ('light','dark'):
                    for width in ((375,) if smoke else (320,375,393)):
                        unt(variant,browser,base,theme,width)
                        full += 1
                        print(engine, variant, theme, width, 'PASS', flush=True)
                    reduced(browser,base,variant,theme)
                    reduced_count += 1
            browser.close()
    print(f'PASS: {full} full profiles, {reduced_count} reduced-motion profiles')
    server.shutdown()

if __name__ == '__main__':
    main()
