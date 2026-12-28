"""Real plan range feedback at field focus; no synthetic visual viewport or input event."""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*_): pass
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT))
Thread(target=srv.serve_forever,daemon=True).start()
try:
    with sync_playwright() as pw:
        for engine in ('chromium','webkit'):
            b=getattr(pw,engine).launch(executable_path=os.getenv('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
            for width in (320,375):
                for theme in ('light','dark'):
                    p=b.new_page(viewport={'width':width,'height':690 if width==320 else 812},
                                 is_mobile=True,has_touch=True,color_scheme=theme,service_workers='block')
                    errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
                    p.goto(f'http://127.0.0.1:{srv.server_port}/')
                    p.wait_for_selector('#lenses li');p.evaluate('document.fonts.ready')
                    for k,v in [('salary','10000'),('otc','98'),('iw','100')]:
                        p.locator('#'+k).fill(v)
                    p.locator('#iw').blur()
                    toast=p.locator('.phsr-toast')
                    for key in ('iw','otc'):
                        field=p.locator('#'+key)
                        field.tap();field.fill('569')
                        assert field.input_value()=='569' and field.get_attribute('aria-invalid')=='true'
                        assert p.locator('#net').get_attribute('aria-label')=='Результат відсутній'
                        assert all(p.locator('#'+x).inner_text()=='—' for x in ('gross','withheld','panelRate'))
                        expect(toast).to_have_attribute('data-state','shown',timeout=8000)
                        expect(toast).to_be_visible()
                        expect(toast).to_have_attribute('data-kind','error')
                        expect(p.locator('.toast-title')).to_have_text('План '+key.upper())
                        expect(p.locator('.toast-description')).to_have_text('Від 0 до 100%')
                        assert p.evaluate('document.activeElement.id')==key
                        # Repeated impossible digits don't restart or alter the visible notice.
                        field.fill('5690')
                        expect(p.locator('.toast-description')).to_have_text('Від 0 до 100%')
                        assert field.input_value()=='5690'
                        field.fill('100' if key=='iw' else '98');field.blur()
                        expect(toast).to_be_hidden(timeout=8000)
                        assert ''.join(p.locator('#net').get_attribute('aria-label').split())=='2079,00гривень'
                    assert not errors,errors
                    print(engine,theme,width,'actual range feedback PASS',flush=True);p.close()
            b.close()
finally:srv.shutdown()
