"""Browser SW/offline checks; not the OS-driven iPhone Add to Home Screen flow."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urljoin, urlparse
import json, os, shutil, socket, tempfile, time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = Path(os.environ.get('PHSR_EVIDENCE_DIR', tempfile.mkdtemp(prefix='phsr-pwa-proof-')))
EVIDENCE.mkdir(parents=True, exist_ok=True)

REVISION = 'r' + json.loads((ROOT/'release.json').read_text())['build']
NEXT_REVISION = REVISION + '.next'
META = f'''<meta name="phsr-pwa-shell" content="{REVISION}">
<link rel="manifest" href="./manifest.webmanifest?v={REVISION}">
<link rel="apple-touch-icon" sizes="180x180" href="./assets/icons/apple-touch-180.png?v={REVISION}">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<script type="module" src="./assets/pwa.mjs"></script>'''

def fixture(directory):
    directory.mkdir()
    for name in ('sw.js','manifest.webmanifest','calculator.mjs'):
        shutil.copyfile(ROOT / name, directory / name)
    shutil.copytree(ROOT/'assets', directory/'assets')
    markup = (ROOT / 'index.html').read_text()
    # A staged root test may not yet carry the owner's final head integration.
    if 'name="phsr-pwa-shell"' not in markup:
        markup = markup.replace('</head>', META + '\n</head>')
    markup = markup.replace('<html ', f'<html data-test-version="{REVISION}" ', 1)
    (directory/'index.html').write_text(markup)

def bump(directory):
    for name in ('sw.js','manifest.webmanifest','index.html','assets/pwa.mjs'):
        path = directory/name
        path.write_text(path.read_text().replace(REVISION,NEXT_REVISION))

guard_checks = []

class FixtureHandler(SimpleHTTPRequestHandler):
    app_disconnected = False
    def do_GET(self):
        if self.app_disconnected and self.path.startswith('/test-prefix/r4/'):
            # GTK WPE Playwright context.set_offline blocks the navigation
            # before the SW sees it. Physically drop the app-server connection.
            self.close_connection=True
            self.connection.shutdown(socket.SHUT_RDWR)
            return
        super().do_GET()
    def log_message(self,*args): pass
    def end_headers(self):
        if self.path == '/guard/index.html':
            guard_checks.append(self.path)
            self.send_header('Cache-Control','private, no-store')
        super().end_headers()

def offline(context, engine, mode):
    if engine == 'chromium':
        context.set_offline(mode)
    else:
        FixtureHandler.app_disconnected = mode

def eventually(page, predicate, arg=None, timeout=20):
    # Playwright's wait_for_function is a sync-predicate poller. It treats a
    # returned Promise as truthy before awaiting the value, so poll explicitly.
    deadline = time.monotonic()+timeout
    while time.monotonic()<deadline:
        if page.evaluate(predicate,arg):
            return
        page.wait_for_timeout(50)
    raise AssertionError('Condition not met: '+predicate)

states = []
with tempfile.TemporaryDirectory(prefix='phsr-pwa-test-') as temp, sync_playwright() as p:
    public = Path(temp)
    app, guard = public/'test-prefix'/'r4', public/'guard'
    app.parent.mkdir()
    fixture(app)
    fixture(guard)
    (app/'not-app.html').write_text('<p>not the calculator shell</p>')
    (public/'outside.html').write_text('<p>another app</p>')
    server = ThreadingHTTPServer(('127.0.0.1',0),partial(FixtureHandler,directory=public))
    Thread(target=server.serve_forever,daemon=True).start()
    origin = f'http://127.0.0.1:{server.server_port}'
    href = origin+'/test-prefix/r4/'
    for engine in ('chromium','webkit'):
        if NEXT_REVISION in (app/'sw.js').read_text():
            for name in ('sw.js','manifest.webmanifest','index.html','assets/pwa.mjs'):
                path = app/name
                path.write_text(path.read_text().replace(NEXT_REVISION,REVISION))
        browser = getattr(p,engine).launch(executable_path=os.getenv('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
        context = browser.new_context(is_mobile=True, has_touch=True,
            color_scheme='dark', viewport={'width':375,'height':812},service_workers='allow')
        page = context.new_page()
        errors = []
        page.on('pageerror',lambda error: errors.append(str(error)))
        page.goto(href)
        page.locator('#lenses li').first.wait_for()
        manifest_url = urljoin(href, page.locator('link[rel="manifest"]').get_attribute('href'))
        manifest = context.request.get(manifest_url).json()
        assert manifest['display']=='standalone'
        assert manifest['name']==manifest['short_name']=='Pharma Bonus'
        assert urljoin(manifest_url,manifest['scope'])==href
        assert urljoin(manifest_url,manifest['start_url'])==href+'index.html'
        assert urljoin(manifest_url,manifest['id'])==href
        for icon in manifest['icons']:
            result = context.request.get(urljoin(manifest_url,icon['src']))
            assert result.ok and result.headers['content-type'].startswith('image/png')
            head=result.body()[16:24]
            expected=tuple(map(int,icon['sizes'].split('x')))
            assert tuple(int.from_bytes(head[i:i+4],'big') for i in (0,4))==expected
        touch_url = urljoin(href, page.locator('link[rel="apple-touch-icon"]').get_attribute('href'))
        touch = context.request.get(touch_url)
        assert touch.ok and touch.body()[16:24]==bytes.fromhex('000000b4000000b4')
        page.wait_for_function("navigator.serviceWorker.controller !== null",timeout=20000)
        assert page.evaluate("navigator.serviceWorker.controller.scriptURL") == href+'sw.js'
        # Fresh installs must not claim an update.
        page.wait_for_timeout(300)
        assert 'Застосунок оновлено' not in page.locator('.toast-title').text_content()
        cache_details = page.evaluate("""async () => {
          const keys = await caches.keys();
          return {names:keys, urls: (await (await caches.open(keys[0])).keys()).map(r=>r.url)};
        }""")
        assert cache_details['names']==['phsr-bonus-shell:'+href+':'+REVISION],cache_details
        assert all(url.startswith(href) for url in cache_details['urls'])
        assert (href+'index.html') in cache_details['urls']
        assert all(href+'assets/'+asset in cache_details['urls'] for asset in ('toast.css','toast.mjs','grain.css','grain-film-light.png','grain-ceramic-dark.png'))
        for path in (href+'not-app.html',href+'index.html?unrecognized=1',origin+'/outside.html'):
            assert page.evaluate('(url) => fetch(url).then(r=>r.ok)',path)
        after = page.evaluate("""async () => (await (await caches.open((await caches.keys())[0])).keys()).map(r=>r.url)""")
        assert after==cache_details['urls'],after
        for name,val in (('salary','10000'),('otc','100'),('iw','99,99')):
            page.locator('#'+name).fill(val)
        assert page.locator('#net').get_attribute('aria-label').replace(' ','').replace('\xa0','')=='2079,00гривень'
        assert page.evaluate("Object.keys(localStorage).filter(k=>k!=='phsr_theme')")==[]
        offline(context,engine,True)
        page.reload(wait_until='domcontentloaded')
        page.locator('#lenses li').first.wait_for()
        page.evaluate('document.fonts.ready')
        assert page.locator('#salary').input_value()==''
        # Both fixed materials must load and switch offline.
        page.locator('#theme').click()
        page.wait_for_function("document.documentElement.dataset.theme === 'light'")
        assert 'grain-film-light.png' in page.locator('html').evaluate("(e)=>getComputedStyle(e).backgroundImage")
        page.locator('#theme').click()
        page.wait_for_function("document.documentElement.dataset.theme === 'dark'")
        assert 'grain-ceramic-dark.png' in page.locator('html').evaluate("(e)=>getComputedStyle(e).backgroundImage")
        for name,val in (('salary','10000'),('otc','100'),('iw','99,99')):
            page.locator('#'+name).fill(val)
        assert page.locator('#net').get_attribute('aria-label').replace(' ','').replace('\xa0','')=='2079,00гривень'
        assert page.locator('html').get_attribute('data-test-version')==REVISION
        assert page.evaluate('(url) => fetch(url).then(()=>false,()=>true)',href+'not-app.html')
        page.locator('#iw').blur()
        page.screenshot(path=EVIDENCE/f'{engine}-offline.png',full_page=True,animations='disabled')
        offline(context,engine,False)
        page.evaluate("caches.open('unrelated-app-cache')")
        page.evaluate("(href)=>caches.open('phsr-bonus-shell:'+href+':old')",href)
        bump(app)
        page.evaluate("navigator.serviceWorker.getRegistration().then(r=>r.update())")
        eventually(page,"""async()=> !!(await navigator.serviceWorker.getRegistration())?.waiting""")
        assert page.locator('html').get_attribute('data-test-version')==REVISION
        assert page.locator('#salary').input_value()=='10000'
        # A query-bearing navigation must still receive the old coherent shell,
        # not the network HTML mixed with the active worker's cached assets.
        parallel = context.new_page()
        parallel.goto(href+'index.html?source=shared')
        assert parallel.locator('html').get_attribute('data-test-version')==REVISION
        assert parallel.locator('#salary').input_value()==''
        assert 'Застосунок оновлено' not in parallel.locator('.toast-title').text_content()
        parallel.close()
        observer = context.new_page()
        observer.goto(origin+'/outside.html')
        page.close() # only after the user's open calculation is gone may the update take over
        eventually(observer,"""async (href) => {
          const r=await navigator.serviceWorker.getRegistration(href);
          return r?.active?.state === 'activated' && !r.waiting
             && (await caches.keys()).includes('phsr-bonus-shell:'+href+':{NEXT_REVISION}')
             && !(await caches.keys()).includes('phsr-bonus-shell:'+href+':{REVISION}');
        }""".replace("{REVISION}", REVISION).replace("{NEXT_REVISION}", NEXT_REVISION),href)
        observer.close()
        page = context.new_page()
        page.goto(href+'index.html')
        page.wait_for_function("document.documentElement.dataset.testVersion === "+json.dumps(NEXT_REVISION),timeout=20000)
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        page.wait_for_function("document.querySelector('.toast-title').textContent.includes('Застосунок оновлено')",timeout=10000)
        assert page.locator('#salary').input_value()==''
        assert page.evaluate("Object.keys(localStorage).filter(k=>k!=='phsr_theme')")==[]
        eventually(page,"""async(href) => {
          const keys=await caches.keys();
          return keys.includes('unrelated-app-cache') && keys.includes('phsr-bonus-shell:'+href+':{NEXT_REVISION}')
             && !keys.includes('phsr-bonus-shell:'+href+':{REVISION}') && !keys.includes('phsr-bonus-shell:'+href+':old');
        }""".replace("{REVISION}", REVISION).replace("{NEXT_REVISION}", NEXT_REVISION),href)
        offline(context,engine,True)
        page.reload(wait_until='domcontentloaded')
        page.locator('#lenses li').first.wait_for()
        assert page.locator('html').get_attribute('data-test-version')==NEXT_REVISION
        # A real update is announced once, not on every subsequent launch.
        page.wait_for_timeout(700)
        assert 'Застосунок оновлено' not in page.locator('.toast-title').text_content()
        offline(context,engine,False)
        # An authenticated host that rejects persistent storage must not get an offline shell.
        start_guard_checks = len(guard_checks)
        guarded = context.new_page()
        guarded.goto(origin+'/guard/')
        deadline=time.monotonic()+10
        while len(guard_checks)==start_guard_checks and time.monotonic()<deadline:
            guarded.wait_for_timeout(50)
        assert len(guard_checks)>start_guard_checks, 'worker never checked protected shell'
        eventually(guarded,"""async () => {
          const r=await navigator.serviceWorker.getRegistration();
          return !r || (!r.installing && !r.waiting && !r.active);
        }""")
        assert guarded.evaluate("navigator.serviceWorker.controller === null")
        assert not any('/guard/' in key for key in guarded.evaluate("caches.keys()"))
        assert not errors,errors
        result={'engine':engine,'version':browser.version,'cached_asset_count':len(after),
            'manifest':'relative installation path and three exact-size icon variants',
            'offline':'local shell reload; calculation after reload; no input persistence',
            'network_cut':'context offline' if engine=='chromium' else 'app server disconnect',
            'update':'waiting while old tab is active, query navigation coherent, activation toast exactly once; fresh version offline after close; foreign cache survives',
            'guard':'private/no-store shell rejected; unknown routes never cached'}
        states.append(result); print(json.dumps(result,ensure_ascii=False),flush=True)
        context.close()
        browser.close()
    server.shutdown()
(EVIDENCE/'pwa-checks.json').write_text(json.dumps(states,ensure_ascii=False,indent=2))
print('PWA browser checks PASS (standalone iOS home-screen launch not simulated).', EVIDENCE)
