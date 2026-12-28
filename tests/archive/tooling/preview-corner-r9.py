"""Generate optional same-scope XS check from the *exact* preview being published.

Usage: python make-corner.py <preview-directory>. No hosting or repository action.
Changes only the preview's index.html plus corner-r9.html. Idempotent.
"""
import pathlib,sys,re
d=pathlib.Path(sys.argv[1])
src=(d/'index.html').read_text()
head='''<!-- xs-corner:begin --><script>
(() => {
  const mode=new URLSearchParams(location.search).get('corner');
  if(!['b','c','d','e'].includes(mode))return;
  document.documentElement.dataset.xsCorner=mode;
  if(mode==='c'||mode==='d'){
    const sheet=document.createElement('style');
    // D cancels only filters on HTML boxes and *outer* SVGs. SVG-internal
    // presentation attributes stay active. C cancels both groups.
    const r='html[data-xs-corner="'+mode+'"]';
    const node=r+(mode==='d'?' :not(svg *)':' *');
    sheet.textContent=[r,node,node+'::before',node+'::after'].join(',')+
      '{filter:none!important;-webkit-filter:none!important;backdrop-filter:none!important;-webkit-backdrop-filter:none!important}';
    document.head.append(sheet);
  }
  if(mode==='c'||mode==='e'){
    // E removes SVG filter attributes only. The CSS drop shadows remain.
    const strip=n=>{
      if(n.nodeType!==1)return;
      if(n.matches('svg[filter],svg [filter]'))n.removeAttribute('filter');
      n.querySelectorAll('svg[filter],svg [filter]').forEach(e=>e.removeAttribute('filter'));
    };
    const ob=new MutationObserver(records=>{
      for(const r of records){
        if(r.type==='attributes')strip(r.target);
        else r.addedNodes.forEach(strip);
      }
    });
    ob.observe(document.documentElement,{subtree:true,childList:true,attributes:true,attributeFilter:['filter']});
    document.addEventListener('DOMContentLoaded',()=>strip(document.documentElement),{once:true});
  }
  document.addEventListener('DOMContentLoaded',()=>{
    const foot=document.querySelector('.app-foot');
    if(!foot)return;
    const nav=document.createElement('nav');nav.id='xs-corner-nav';
    nav.setAttribute('aria-label','Перевірка лівого краю');
    nav.style.cssText='max-width:380px;margin:0 auto;padding:12px 24px max(18px,env(safe-area-inset-bottom));font:15px/1.5 system-ui;color:var(--text);';
    const stand=matchMedia('(display-mode: standalone)').matches||navigator.standalone===true;
    const names={b:'B · звичайний без маски',c:'C · усі фільтри вимкнено',d:'D · зовнішні CSS-тіні вимкнено',e:'E · внутрішні SVG-фільтри вимкнено'};
    const label=document.createElement('strong');label.textContent=names[mode]+' · '+(stand?'З домашнього екрана':'У браузері');
    const text=document.createElement('p');text.textContent='На початку сторінки потягни вниз. Чи видно чорну точку зліва?';nav.append(label,text);
    for(const [name,url] of [['A · чиста','./corner-r9.html'],['B · без маски','./index.html?corner=b'],['C · без усіх фільтрів','./index.html?corner=c'],['D · без CSS-тіней','./index.html?corner=d'],['E · без SVG-фільтрів','./index.html?corner=e'],['Вийти','./index.html']]){
      const a=document.createElement('a');a.href=url;a.textContent=name;a.style.cssText='display:inline-block;color:inherit;margin-right:14px;padding-block:7px;';nav.append(a);
    }
    foot.after(nav);
  },{once:true});
})();</script><!-- xs-corner:end -->'''
src=re.sub(r'<!-- xs-corner:begin -->.*?<!-- xs-corner:end -->','',src,flags=re.S)
src=src.replace('</head>',head+'</head>',1)
# Same-scope entry from the existing installed icon; same 44px text hit area as footer.
pat=r'<(?:span|a) class="build-id"(?: [^>]*)?>([^<>]+)</(?:span|a)>'
src,n=re.subn(pat,r'<a class="build-id" href="./corner-r9.html" style="display:inline-flex;align-items:center;min-height:44px;color:inherit;text-decoration:none" aria-label="Перевірка лівого краю на iPhone: відкрити">\1</a>',src,count=1)
if n!=1:raise SystemExit('Could not locate build-id footer in this exact app build')
(d/'index.html').write_text(src)
(d/'corner-r9.html').write_text('''<!doctype html><html lang="uk"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,minimum-scale=1,viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="theme-color" content="#deddd9"><title>Перевірка краю · A</title>
<style>
html{background:#deddd9;color:#24292d;font:17px/1.5 system-ui}html.dark{background:#23272b;color:#eeefed}body{margin:0;min-height:170vh;padding:calc(95px + env(safe-area-inset-top)) 20px 20px;box-sizing:border-box}main{max-width:24rem;margin:auto}a{display:block;color:inherit;padding:10px 0;line-height:24px}h1{font-size:22px;margin:.75rem 0}p{margin:.75rem 0}small{display:block}
</style><script>
let choice;try{choice=localStorage.getItem('phsr_theme')}catch{}
const dark=choice==='dark'||(choice!=='light'&&matchMedia('(prefers-color-scheme:dark)').matches);
document.documentElement.classList.toggle('dark',dark);
if(dark)document.querySelector('meta[name="theme-color"]').content='#23272b';
document.addEventListener('DOMContentLoaded',()=>{document.getElementById('mode').textContent=(matchMedia('(display-mode:standalone)').matches||navigator.standalone===true)?'З домашнього екрана':'У браузері'});
</script></head><body><main><small id="mode"></small><h1>A · Чиста сторінка</h1>
<p>Потягни сторінку вниз від самого початку. Чи видно чорну точку зліва?</p>
<a href="./index.html?corner=b">B · Звичайний калькулятор без маски</a>
<a href="./index.html?corner=c">C · Без усіх фільтрів і маски</a>
<a href="./index.html?corner=d">D · Без зовнішніх CSS-тіней</a>
<a href="./index.html?corner=e">E · Без внутрішніх SVG-фільтрів</a>
<a href="./index.html">Вийти з перевірки / звичайна версія з маскою</a>
<p><strong>Примірка розпалу R13:</strong></p>
<a href="./index.html?ignition=natural">Natural · 4 коливання</a>
<a href="./index.html?ignition=rich">Rich · 5 коливань</a>
<a href="./index.html?ignition=cinema">Cinema · 6 коливань</a>
<p><small>Для порівняння відкривай варіанти в одному режимі. Вводити дані не потрібно.</small></p>
</main></body></html>''')
