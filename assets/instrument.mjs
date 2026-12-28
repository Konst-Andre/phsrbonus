import { BONUS_TIERS, DEFAULT_TAX, calculateBonus, formatMoneyKop } from '../calculator.mjs';

// Selected Mineral Lens renderer: these SVG cathode paths also supply the Nixie Wire font.
const $ = id => document.getElementById(id);
const html = document.documentElement;
const vac = true;
const preference = matchMedia('(prefers-color-scheme: dark)');
const themeKey = 'phsr_theme';
let override = null;
try { const saved = localStorage.getItem(themeKey); if (['light','dark'].includes(saved)) override = saved; } catch {}
function setTheme() {
  const dark = override ? override === 'dark' : preference.matches;
  html.classList.toggle('dark', dark);
  html.dataset.theme = dark ? 'dark' : 'light';
  $('theme').setAttribute('aria-pressed', String(dark));
}
setTheme();
preference.addEventListener('change', setTheme);
$('theme').addEventListener('click', () => {
  override = html.classList.contains('dark') ? 'light' : 'dark';
  try { localStorage.setItem(themeKey, override); } catch {}
  setTheme();
});

const digs={0:'M13 2C6 2 3 9 3 21S6 40 13 40 23 33 23 21 20 2 13 2Z',1:'M7 9L14 2V40M6 40H22',2:'M3 11c1-6 4-9 10-9 7 0 11 5 10 11-1 6-6 10-11 15l-9 11h21',3:'M3 8Q7 0 15 2Q28 4 20 16L13 20Q26 18 24 30Q23 40 12 40Q5 40 2 33',4:'M20 40V2L2 28h23',5:'M23 2H5L3 20Q20 11 23 26Q26 40 12 40Q5 40 2 34',6:'M21 3Q6 4 3 22Q0 40 13 40Q24 40 23 28Q21 15 9 19L3 23',7:'M2 2H24L9 40',8:'M7 17C1 11 6 2 13 2c8 0 12 9 6 15-3 3-11 4-14 9-4 7 0 14 8 14s13-8 8-14c-3-5-11-6-14-9Z',9:'M22 19c-2 5-6 7-10 7-6 0-10-4-10-11S6 2 13 2s10 6 10 14c0 9-5 17-13 24'};
let seq=0;
function tube(d,mini,off){
 const p='nt'+(++seq),darkGlass=vac?'#4a3325':'#213744',body=vac?'M7 94 4 75V34C4 17 13 7 24 7c12 0 21 10 21 27v41l-4 19Z':'M7 94 5 73V34C5 17 13 7 24 7s19 10 19 27v39l-3 21Z',metalA=vac?'#faf1d1':'#d3e1e5',metalB=vac?'#705338':'#354652',metalC=vac?'#ab8452':'#788b9a';
 return '<span class="socket'+(mini?' socket-mini':'')+(off?' socket-off':'')+'" aria-hidden="true"><svg class="tube'+(mini?' mini':'')+(off?' off':'')+'" viewBox="0 0 48 108" aria-hidden="true"><defs>'+
 '<linearGradient id="'+p+'glass" x1="0" x2="1"><stop stop-color="'+darkGlass+'" stop-opacity=".85"/><stop offset=".16" stop-color="'+darkGlass+'" stop-opacity=".60"/><stop offset=".45" stop-color="#161c20" stop-opacity=".85"/><stop offset=".83" stop-color="#24292b" stop-opacity=".87"/><stop offset="1" stop-color="'+darkGlass+'"/></linearGradient>'+
 '<radialGradient id="'+p+'fade" cx=".51" cy=".55" r=".65"><stop stop-color="#b65e24" stop-opacity=".36"/><stop offset="1" stop-color="#633e20" stop-opacity="0"/></radialGradient>'+
 '<linearGradient id="'+p+'metal"><stop stop-color="'+metalB+'"/><stop offset=".17" stop-color="'+metalA+'"/><stop offset=".36" stop-color="'+metalC+'"/><stop offset=".75" stop-color="'+metalC+'"/><stop offset="1" stop-color="'+metalB+'"/></linearGradient>'+
 '<linearGradient id="'+p+'reflect" x1="0" x2=".94" y1=".18" y2=".46"><stop stop-color="#fff" stop-opacity=".68"/><stop offset=".34" stop-color="#eefbff" stop-opacity=".23"/><stop offset="1" stop-color="#effaff" stop-opacity="0"/></linearGradient>'+
 '<pattern id="'+p+'mesh" width="3.2" height="3.2" patternUnits="userSpaceOnUse"><path d="M0 0h3.2M0 0v3.2" fill="none" stroke="#e7d5ac" stroke-opacity=".24" stroke-width=".6"/></pattern>'+
 '<filter id="'+p+'halo" x="-75%" y="-75%" width="250%" height="250%"><feGaussianBlur stdDeviation="2.35"/></filter></defs>'+
 '<ellipse cx="24" cy="103" rx="24" ry="4" fill="#0a0e10" opacity=".59"/><path d="'+body+'" fill="url(#'+p+'glass)" stroke="'+(vac?'#bd9874':'#829da9')+'" stroke-width="1.08"/>'+
 '<path d="M12 79V34C12 24 17 18 24 18c8 0 13 6 13 16v45Z" fill="url(#'+p+'mesh)" opacity=".8"/>'+
 '<path d="M11 85V36C11 23 16 17 24 17c9 0 14 8 14 20v48" stroke="#8a806c" stroke-width=".54" opacity=".8" fill="none"/>'+
 (off?'':'<ellipse cx="24" cy="54" rx="18" ry="31" fill="url(#'+p+'fade)"/>')+
 '<g transform="translate(10 24) scale(1.07 1.25)" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="'+digs[8]+'" stroke="#8e806f" opacity=".54" stroke-width="1.15"/><path d="'+digs[6]+'" stroke="#756451" opacity=".54" stroke-width=".68"/>'+
 (off?'':'<path d="'+digs[d]+'" stroke="#fa671c" opacity=".9" stroke-width="5" filter="url(#'+p+'halo)"/><path d="'+digs[d]+'" stroke="#ff9550" stroke-width="2.55"/><path d="'+digs[d]+'" stroke="#ffddb0" stroke-width=".94"/>')+'</g>'+
 '<path d="M7.4 44v-9.4C7.4 19 15 10 24 10c5.5 0 10.5 4.5 13.8 10.5-6-5.2-16.8-6.2-23 1.7-4.5 5.8-4.1 13.2-7.4 21.8Z" fill="url(#'+p+'reflect)"/>'+
 '<path d="M8.2 43v30l1.3 10M13 17c3-4.5 6.8-6 11.3-6" stroke="#f1faff" opacity=".42" stroke-linecap="round" fill="none"/>'+
 '<path d="M41 37V73l-2 11" stroke="'+(vac?'#ffe8ba':'#d7ecf5')+'" stroke-width="1.2" opacity=".25" fill="none"/>'+
 '<path d="M15 83v10m6-10v10m6-10v10m6-10v10" stroke="#d7ae78" stroke-width="1.1" opacity=".8"/>'+
 '<path d="M6 90h36v13H6Z" fill="url(#'+p+'metal)" stroke="'+metalB+'"/><path d="M4 93h40v2H4Z" fill="'+metalA+'" opacity=".7"/>'+
 '<path d="M4 101h40v4H4Z" fill="url(#'+p+'metal)" stroke="'+metalB+'" stroke-width=".75"/><path d="M10 96v4m4-4v4m4-4v4m4-4v4m4-4v4m4-4v4m4-4v4m4-4v4" stroke="'+metalB+'" opacity=".66" stroke-width=".7"/></svg></span>';
}
function draw(value){
 const box=$('net'),amount=value===null?'':formatMoneyKop(value),parts=amount.split(','),whole=(parts[0]||'').replace(/\D/g,''),frac=parts[1]||'00';
 box.setAttribute('aria-label',value===null?'Результат відсутній':amount+' гривень');box.classList.toggle('empty',value===null);
 if(whole.length>5){box.innerHTML='<span class="numeric" aria-hidden="true">'+amount+' ₴</span>';return}
 box.innerHTML=Array.from({length:Math.max(0,4-whole.length)},()=>tube(8,false,true)).join('')+Array.from(whole,x=>tube(x,false,false)).join('')+'<span class="comma" aria-hidden="true">,</span>'+Array.from(frac,x=>tube(x,true,value===null)).join('')+'<span class="unit" aria-hidden="true">₴</span>';
}
function lens(rate,on){
 const p='ls'+(++seq),n=String(rate),s=n.length===2?.78:.83,left=32-n.length*27*s/2;let o='';
 n.split('').forEach((d,i)=>{let f='transform="translate('+(left+i*27*s)+' '+(31-20*s)+') scale('+s+')" fill="none" stroke-linecap="round" stroke-linejoin="round"';o+='<g '+f+'>'+(on?'<path d="'+digs[d]+'" stroke="#ff8433" stroke-width="6" opacity=".85" filter="url(#'+p+'halo)"/>':'')+'<path d="'+digs[d]+'" stroke="'+(on?'#ffe1ad':'var(--sub)')+'" stroke-width="'+(on?'2.4':'1.95')+'"/></g>'});
 return '<svg class="lens" viewBox="0 0 64 64" aria-hidden="true"><defs><linearGradient id="'+p+'rim" x1="0" x2=".85" y1="0" y2="1"><stop stop-color="'+'var(--top)'+'"/><stop offset=".37" stop-color="'+ 'var(--stroke)' +'"/><stop offset=".6" stop-color="'+ 'var(--top)' +'"/><stop offset="1" stop-color="'+ 'var(--stroke)' +'"/></linearGradient><radialGradient id="'+p+'d" cx=".38" cy=".25" r=".78"><stop stop-color="'+(on?'#66503d':'var(--top)')+'"/><stop offset=".72" stop-color="'+(on?'#332921':'var(--across)')+'"/><stop offset="1" stop-color="var(--stroke)"/></radialGradient><filter id="'+p+'halo" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2"/></filter></defs>'+
 '<circle cx="32" cy="32" r="30.5" fill="url(#'+p+'rim)" stroke="'+ 'var(--stroke)' +'"/><circle cx="32" cy="32" r="28.5" fill="none" stroke="'+(on?'#d99345':vac?'#fae6aa':'#f3f9fa')+'" stroke-width="'+(on?'1.5':'0.9')+'" stroke-dasharray=".5 2.1"/><circle cx="32" cy="32" r="26.6" fill="var(--stroke)" stroke="'+(on?'#c68e52':'var(--stroke)')+'" stroke-width="1.05"/><circle cx="32" cy="32" r="24.7" fill="url(#'+p+'d)"/><path d="M12 25a22 22 0 0 1 17-14" stroke="#e6f2f4" opacity=".52" stroke-width="1.1" fill="none" stroke-linecap="round"/><path d="M42 51q7-3 9-9" stroke="#ffe4b0" opacity=".43" fill="none" stroke-linecap="round"/>'+o+(on?'<circle cx="32" cy="51" r="1.5" fill="#ffe0aa"/>':'')+'</svg>';
}

const ids = ['salary','tax','otc','iw'];
const messages = {
  format: 'Введіть число',
  precision: 'Забагато десяткових знаків',
  range: { salary:'Від 0,01 до 1 млрд ₴', tax:'Від 0 до 100%', otc:'Від 0 до 999%', iw:'Від 0 до 999%' }
};
function update() {
  seq = 0;
  const { errors, lines, totals } = calculateBonus(Object.fromEntries(ids.map(id => [id, $(id).value])));
  for (const id of ids) {
    const error = errors[id];
    $(id).setAttribute('aria-invalid', String(Boolean(error)));
    $(id+'Error').textContent = !error ? '' : (error === 'range' ? messages.range[id] : messages[error] || 'Некоректне значення');
  }
  draw(totals?.netKop ?? null);
  $('gross').textContent = totals ? formatMoneyKop(totals.grossKop)+' ₴' : '—';
  $('withheld').textContent = totals ? (totals.taxKop ? '−' : '')+formatMoneyKop(totals.taxKop)+' ₴' : '—';
  $('panelRate').textContent = totals ? totals.rate+'%' : '—';
  for (const id of ['gross','withheld','panelRate']) $(id).classList.toggle('long', $(id).textContent.length > 12);
  $('lenses').innerHTML = BONUS_TIERS.map(({tier,rate}) => {
    const active = [lines.otc?.tier === tier ? 'OTC' : '', lines.iw?.tier === tier ? 'IW' : ''].filter(Boolean);
    const label = tier ? 'від '+tier : 'менше 95';
    const aria = 'Виконання '+label+' відсотків, бонус '+rate+' відсотків'+(active.length ? ', '+active.join(' та ') : '');
    return '<li data-active="'+Boolean(active.length)+'" aria-label="'+aria+'">'+lens(rate,Boolean(active.length))+
        '<span class="threshold" aria-hidden="true">'+(tier ? label : '&lt;95')+'</span></li>';
  }).join('');
}
document.querySelector('form').addEventListener('submit', e => e.preventDefault());
ids.forEach(id => $(id).addEventListener('input',update));
$('clear').addEventListener('click', () => {
  for (const id of ['salary','otc','iw']) $(id).value='';
  update(); $('salary').focus();
});
$('tax').defaultValue = DEFAULT_TAX;
update();
