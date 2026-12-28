"""Canonical approved R18 20% daylight film/graphite ceramic; browser proof only."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import io,json,math,os,tempfile
from PIL import Image,ImageChops,ImageStat
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('PHSR_EVIDENCE_DIR') or tempfile.mkdtemp(prefix='phsr-grain-r18-'))
OUT.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=ROOT))
Thread(target=srv.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{srv.server_port}/'
def screen(p):return Image.open(io.BytesIO(p.screenshot())).convert('RGB')
def raw(p):return p.locator('form.inputs input').evaluate_all('es=>es.map(e=>e.value)')
def norm(p):return ''.join(p.locator('#net').get_attribute('aria-label').split())
def geom(p):
    return p.evaluate("""()=>Object.fromEntries(['.dock','.brand','.brand .r26-word','.r26-word path[fill$="ink)"]','.r26-word path[fill$="low)"]','#theme','.hero','#net','.inputs','#salary','#lenses','.app-foot'].map(s=>{const r=document.querySelector(s).getBoundingClientRect();return[s,[r.x,r.y,r.width,r.height].map(n=>Math.round(n*100)/100)]}))""")
def corner(p,img,dpr):
    color=p.evaluate("getComputedStyle(document.documentElement).backgroundColor")
    rgb=tuple(int(x) for x in color.removeprefix('rgb(').removesuffix(')').split(', '))
    assert img.crop((0,0,7*dpr,7*dpr)).getextrema()==tuple((x,x) for x in rgb)
    assert p.evaluate("getComputedStyle(document.body,'::after').backgroundColor===getComputedStyle(document.documentElement).backgroundColor")
def rms(img):
    vals=ImageStat.Stat(img).rms
    return round(math.sqrt(sum(x*x for x in vals)/len(vals)),3)
def metrics(a,b,dpr):
    d=ImageChops.difference(a,b);w,h=d.size;k=7*dpr
    boxes={'top':(20*dpr,0,w-20*dpr,k),'left':(0,20*dpr,k,h-20*dpr),
        'right':(w-k,20*dpr,w,h-20*dpr),'bottom':(20*dpr,h-k,w-20*dpr,h),
        'adjacent':(k,0,k*2,k)}
    out={n:rms(d.crop(box)) for n,box in boxes.items()}
    out['adjacentMax']=max(hi for lo,hi in d.crop(boxes['adjacent']).getextrema())
    return out
def flip_grain(p,enabled):
    p.evaluate("enabled=>{document.querySelector('link[href$=\"grain.css\"]').sheet.disabled=!enabled}",enabled)
    p.wait_for_timeout(80)
def image_ready(p,theme):
    name='grain-film-light.png' if theme=='light' else 'grain-ceramic-dark.png'
    p.evaluate("""async name=>{let i=new Image();i.src='assets/'+name;await i.decode();if(i.naturalWidth!==1152||i.naturalHeight!==1152)throw Error('texture size')}""",name)
    css=p.evaluate("""()=>{let a=getComputedStyle(document.documentElement),b=getComputedStyle(document.body);return {image:a.backgroundImage,attach:a.backgroundAttachment,filter:a.filter,bodyImage:b.backgroundImage,bodyColor:b.backgroundColor}}""")
    assert name in css['image'] and css['image'].count('linear-gradient(')==1 and 'fixed' not in css['attach'] and css['filter']=='none',css
    assert css['bodyImage']=='none' and css['bodyColor']=='rgba(0, 0, 0, 0)',css
    return name
reports=[]
with sync_playwright() as api:
  for engine in ('chromium','webkit'):
    b=getattr(api,engine).launch(executable_path=os.environ.get('PHSR_CHROMIUM_EXECUTABLE') if engine=='chromium' else None)
    for w,h,dpr in ((320,690,2),(375,812,2),(375,812,3)):
      for theme in ('light','dark'):
        p=b.new_page(viewport={'width':w,'height':h},device_scale_factor=dpr,is_mobile=True,has_touch=True,color_scheme=theme,reduced_motion='reduce',service_workers='block')
        errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto(URL);p.wait_for_selector('#lenses li');p.evaluate('document.fonts.ready')
        assert p.locator('link[href$="grain.css"]').count()==1
        assert p.locator('#grain-review,#grain-variant,#grain-strength').count()==0
        assert p.evaluate("!document.documentElement.hasAttribute('data-grain') && !document.documentElement.hasAttribute('data-xs-corner')")
        assert p.title()=='Pharma Bonus'
        assert p.locator('.brand .r26-word').get_attribute('aria-label')=='Pharma Bonus'
        assert p.locator('.brand').get_attribute('data-r26-mark')=='none' and p.locator('html').get_attribute('data-r28-ink')=='honeycomb'
        for id,v in [('salary','10000'),('tax','23'),('otc','98'),('iw','100')]:p.locator('#'+id).fill(v)
        p.locator('#iw').blur();p.wait_for_function("!document.documentElement.hasAttribute('data-optical-editing') && !document.documentElement.hasAttribute('data-mini-slot')")
        assert norm(p)=='2079,00гривень';values=raw(p)
        p.evaluate('scrollTo(0,0)');p.wait_for_timeout(60)
        selected=image_ready(p,theme);g=geom(p)
        brand,logo,word,suffix,dial=[g[s] for s in ('.brand','.brand .r26-word','.r26-word path[fill$="ink)"]','.r26-word path[fill$="low)"]','#theme')]
        assert logo[2]>=100 and word[3]>suffix[3] and word[1]+word[3]<=suffix[1]
        assert brand[0]+brand[2]+8<=dial[0] and dial[2]>=44 and dial[3]>=44,(brand,dial)
        assert p.evaluate('document.documentElement.scrollWidth===innerWidth')
        # Pixel reference: temporarily disable only approved grain stylesheet in the test.
        live=screen(p);corner(p,live,dpr)
        if w==375 and dpr==3:live.save(OUT/f'{engine}-{theme}-375x3.png')
        if w==320:live.crop((0,0,320*dpr,100*dpr)).save(OUT/f'{engine}-{theme}-header320.png')
        p.evaluate('scrollTo(0,document.documentElement.scrollHeight)');p.wait_for_timeout(70)
        scrolled=screen(p);corner(p,scrolled,dpr)
        if w==375 and dpr==3:scrolled.save(OUT/f'{engine}-{theme}-375x3-scroll.png')
        flip_grain(p,False);assert p.evaluate("getComputedStyle(document.documentElement).backgroundImage==='none'")
        flat_scrolled=screen(p);corner(p,flat_scrolled,dpr)
        p.evaluate('scrollTo(0,0)');p.wait_for_timeout(60)
        flat=screen(p);corner(p,flat,dpr)
        assert geom(p)==g and raw(p)==values and norm(p)=='2079,00гривень'
        d=ImageChops.difference(live,flat)
        x,y,ww,hh=g['#salary']
        box=tuple(int(z*dpr) for z in (x+5,y+5,x+ww-5,y+hh-5))
        assert d.crop(box).getbbox() is None # card interior must be pixel-exact
        x,y,ww,hh=g['#net']
        box=tuple(int(z*dpr) for z in (x+5,y+5,x+ww-5,y+hh-5))
        assert d.crop(box).getbbox() is None # all lamps/artwork unchanged
        m=metrics(live,flat,dpr);sm=metrics(scrolled,flat_scrolled,dpr)
        assert all(m[k]>.05 for k in ('top','left','right','bottom')),m
        # At full scroll opaque card may cover central top strip: compare exposed sides/bottom.
        assert all(sm[k]>.05 for k in ('left','right','bottom')),sm
        assert m['adjacentMax']<=4 and sm['adjacentMax']<=4,(m,sm)
        flip_grain(p,True);image_ready(p,theme)
        p.locator('#theme').tap();other='dark' if theme=='light' else 'light'
        p.wait_for_function("t=>document.documentElement.dataset.theme===t",arg=other)
        image_ready(p,other);assert raw(p)==values and norm(p)=='2079,00гривень'
        assert not errors,errors
        reports.append(dict(engine=engine,version=b.version,width=w,height=h,dpr=dpr,theme=theme,asset=selected,edge=m,scrollEdge=sm,headerGap=round(dial[0]-brand[0]-brand[2],2),fieldsPixelExact=True,lampsPixelExact=True,themeSwitch=True))
        print(engine,w,dpr,theme,'PASS',m,'headerGap',round(dial[0]-brand[0]-brand[2],1),flush=True);p.close()
    b.close()
srv.shutdown()
(OUT/'grain-qa.json').write_text(json.dumps(reports,indent=2))
print(len(reports),'canonical profiles PASS',flush=True)
