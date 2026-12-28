"""R6 Socket optics: actual renderer, all stations and discharge phases.
Run through tools/bootstrap-browser-tests.py. PHSR_LENS_OUT enables PNG/JSON.
"""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

ENTRY = Path(__file__).resolve().parent.parent
OUT = os.environ.get('PHSR_LENS_OUT')
RATES = {'0': 0, '95': 3, '96': 6, '97': 9, '98': 12, '100': 15}
PLANS = ('94.99', '95', '96', '97', '98', '100')

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

# The centerline of the percent is the optical center of the aperture, not
# the bbox of the differently-shaped cathodes. All distances include stroke.
INSPECT = """() => [...document.querySelectorAll('#lenses li')].map(li=>{
  const s=li.querySelector('.lens'), unit=s.querySelector('.lens-unit');
  const box=unit.getBBox(), r=unit.getBoundingClientRect(), outer=s.getBoundingClientRect();
  const stroke=p=>parseFloat(getComputedStyle(p).strokeWidth)/2;
  const clip=el=>document.querySelector(el.getAttribute('clip-path').slice(4,-1)).firstElementChild;
  const points=(p,m)=>Array.from({length:121},(_,i)=>{
    const q=p.getPointAtLength(p.getTotalLength()*i/120);
    const q2=m?q.matrixTransform(m):q; return [q2.x,q2.y];
  });
  const paths=[...s.querySelectorAll(':scope > g[stroke-linecap]')].map(g=>{
     const p=g.lastElementChild,m=g.transform.baseVal.consolidate().matrix;
     return {pts:points(p,m),half:stroke(p)*m.a};
  });
  const aria=li.getAttribute('aria-label'), unitPoints=points(unit), unitHalf=stroke(unit);
  const contact=(q,h)=>Math.min(...q.flatMap(([a,b])=>
    unitPoints.map(([x,y])=>Math.hypot(a-x,b-y)-h-unitHalf)));
  const glassClearance=24.7-Math.max(...unitPoints.map(([x,y])=>Math.hypot(x-32,y-32)+unitHalf));
  const numeralBottom=Math.max(...paths.flatMap(p=>p.pts.map(([,y])=>y+p.half)));
  const numeralEdge=24.7-Math.max(...paths.flatMap(p=>p.pts.map(([x,y])=>Math.hypot(x-32,y-32)+p.half)));
  const glareClearance=Math.min(...[...s.querySelectorAll('.lens-glass-top,.lens-glass-gleam')].map(
    p=>contact(points(p),stroke(p))
  ));
  const staticLight=clip(s.querySelector('.lens-filament-halo')).getBBox();
  const pulse=s.querySelector('.nixie-transient');
  const motionLight=pulse&&clip(pulse).getBBox();
  const top=box.y-unitHalf;
  return {
    tier:li.dataset.tier,aria,active:li.dataset.active==='true',
    centerError:Math.abs(r.x+r.width/2-outer.x-outer.width/2),
    digitGap:top-numeralBottom, numeralEdge, glassClearance, glareClearance,
    staticGap:top-staticLight.y-staticLight.height,
    motionGap:motionLight&&top-motionLight.y-motionLight.height,
    pathCount:paths.length, pulseChannels:pulse?.querySelectorAll('.discharge-core').length,
    specular:Number(getComputedStyle(s.querySelector('.lens-glass-sheen')).opacity),
    unitColor:getComputedStyle(unit).stroke, width:outer.width
  };
})"""

def inspect(page, theme, expected, phase=None):
    stations = page.evaluate(INSPECT)
    assert {x['tier'] for x in stations if x['active']} == set(expected)
    assert len(stations) == 6
    for rec in stations:
        tier, active = rec['tier'], rec['active']
        rate = RATES[tier]
        assert f'бонус {rate} відсотків' in rec['aria'], rec
        assert rec['pathCount'] == len(str(rate)), rec
        assert rec['centerError'] < .10, rec
        assert rec['digitGap'] > 2.2 and rec['numeralEdge'] > 3.6, rec
        assert rec['glassClearance'] > 2.4 and rec['glareClearance'] > 4, rec
        assert rec['staticGap'] > .8, rec
        assert rec['width'] in (56, 64), rec
        assert rec['unitColor'] == ('rgb(255, 225, 179)' if active else
                                    'rgb(200, 209, 204)' if theme == 'dark' else 'rgb(71, 81, 78)'), rec
        assert rec['specular'] == (0 if theme == 'dark' else .61 if active else .87), rec
        if phase is not None and active and rate:
            assert rec['pulseChannels'] == rec['pathCount'] and rec['motionGap'] > .8, rec
        else:
            assert rec['motionGap'] is None, rec
    return stations

def this_run(browser, engine, theme, width, base, out):
    page = browser.new_page(viewport={'width': width, 'height': 812 if width>320 else 690},
                            device_scale_factor=2, is_mobile=True, has_touch=True, color_scheme=theme)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(base+'?review=motion&tempo=2500')
    page.wait_for_selector('#lenses li')
    page.evaluate("""() => {
      window.fill=(otc,iw)=>{for(const [id,x] of Object.entries({salary:'10000',otc,iw})){
        const e=document.getElementById(id); e.value=x; e.dispatchEvent(new Event('input',{bubbles:true}));
      }};
      window.scrollScale=()=>document.getElementById('lenses').scrollIntoView({block:'center'});
      window.replay=()=>document.dispatchEvent(new Event('phsr:replay-motion'));
      window.freeze=(at)=>{
        for(const g of document.querySelectorAll('.lens .nixie-transient')) {
          const a=g.getAnimations()[0], t=a.effect.getTiming(); a.pause(); a.currentTime=t.delay+t.duration*at;
        }
      };
      window.scrollScale();
    }""")
    # Establish off styling and baseline for exactly six station DOM identities.
    page.evaluate("window.baseline=[...document.querySelectorAll('#lenses .lens')]")
    static = inspect(page, theme, [])
    tag = f'{engine}-{theme}-{width}'
    if out:
        page.locator('#lenses').screenshot(path=out / f'{tag}-off.png')
    observations = []
    # One zero station followed by pairs; section always scrolled back to view.
    for pair in ((PLANS[0], PLANS[0]), PLANS[1:3], PLANS[3:5], (PLANS[5],PLANS[5]), PLANS[4:6]):
        keys = sorted({'0' if x=='94.99' else x for x in pair})
        page.evaluate("([x,y])=>{window.fill(x,y);window.scrollScale();window.replay();}", pair)
        if keys == ['0']:
            observations.extend(inspect(page, theme, keys))
            continue
        page.wait_for_function("n=>document.querySelectorAll('.lens .nixie-transient').length===n", arg=len(keys))
        for at in (.12,.43,.85):
            page.evaluate('at=>freeze(at)', at)
            observations.extend(inspect(page, theme, keys, at))
            if out and pair == PLANS[4:6] and at==.43:
                page.locator('#lenses').screenshot(path=out / f'{tag}-crest.png')
    page.evaluate("for(const g of document.querySelectorAll('.nixie-transient'))g.getAnimations()[0]?.finish()")
    page.wait_for_function("!document.querySelector('.lens .nixie-transient')")
    settled = inspect(page, theme, ['98','100'])
    if out:
        page.locator('#lenses').screenshot(path=out / f'{tag}-settled.png')
        if width==375:
            page.screenshot(path=out / f'{tag}-full.png', full_page=True)
    assert page.evaluate("baseline.every((n,i)=>n===document.querySelectorAll('#lenses .lens')[i])")
    assert page.evaluate("document.documentElement.scrollWidth===innerWidth")
    assert not errors, errors
    page.close()
    items = static + observations + settled
    rec = dict(engine=engine, version=browser.version, theme=theme, width=width,
               observations=len(items), active=sorted({x['tier'] for x in items if x['active']}),
               digit_gap=min(r['digitGap'] for r in items), inner_clearance=min(r['numeralEdge'] for r in items),
               unit_clearance=min(r['glassClearance'] for r in items),
               glare_clearance=min(r['glareClearance'] for r in items),
               motion_gap=min(r['motionGap'] for r in items if r['motionGap'] is not None))
    print(f'{tag}: PASS ({rec["observations"]} station observations; min numeral air {rec["digit_gap"]:.2f}; discharge air {rec["motion_gap"]:.2f} SVG units)',flush=True)
    return rec

if __name__=='__main__':
    out = Path(OUT) if OUT else None
    if out:
        out.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(('127.0.0.1',0), partial(Quiet, directory=ENTRY))
    Thread(target=server.serve_forever, daemon=True).start()
    results = []
    try:
        with sync_playwright() as pw:
            for engine in ('chromium','webkit'):
                browser = getattr(pw,engine).launch(executable_path=os.environ.get('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
                for theme in ('light','dark'):
                    for width in (320,375,393):
                        results.append(this_run(browser,engine,theme,width,f'http://127.0.0.1:{server.server_port}/',out))
                browser.close()
    finally:
        server.shutdown()
    if out:
        (out / 'results.json').write_text(json.dumps(results, indent=2) + '\n')
