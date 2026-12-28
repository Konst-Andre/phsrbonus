import { createToastFeedback } from './toast.mjs';
import { createNixieMotion } from './nixie-motion.mjs';
import { installUIMotion, changeThemeSmoothly } from './ui-motion.mjs';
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
export function applyUserTheme(target) {
  if (!['light','dark'].includes(target)) return;
  override = target;
  changeThemeSmoothly(setTheme);
  try { localStorage.setItem(themeKey, override); } catch {}
}

const digs={0:'M13 2C6 2 3 9 3 21S6 40 13 40 23 33 23 21 20 2 13 2Z',1:'M7 9L14 2V40M6 40H22',2:'M3 11c1-6 4-9 10-9 7 0 11 5 10 11-1 6-6 10-11 15l-9 11h21',3:'M3 8Q7 0 15 2Q28 4 20 16L13 20Q26 18 24 30Q23 40 12 40Q5 40 2 33',4:'M20 40V2L2 28h23',5:'M23 2H5L3 20Q20 11 23 26Q26 40 12 40Q5 40 2 34',6:'M21 3Q6 4 3 22Q0 40 13 40Q24 40 23 28Q21 15 9 19L3 23',7:'M2 2H24L9 40',8:'M7 17C1 11 6 2 13 2c8 0 12 9 6 15-3 3-11 4-14 9-4 7 0 14 8 14s13-8 8-14c-3-5-11-6-14-9Z',9:'M22 19c-2 5-6 7-10 7-6 0-10-4-10-11S6 2 13 2s10 6 10 14c0 9-5 17-13 24'};
let seq=0;
// Fine woven anode on a separate plane; only its wires catch reflected light.
// A slightly larger honeycomb on the small lamps survives a phone's pixel grid.
function gauze(id,mini,lens=false){
 const pitch=lens?4.6:mini?6.4:4.9, rise=pitch/1.732, height=rise*3;
 const web='M0 '+rise*.5+'L'+pitch*.5+' 0 '+pitch+' '+rise*.5+'v'+rise+'l-'+pitch*.5+' '+rise*.5+'L0 '+rise*1.5+'Zm'+pitch*.5+' '+rise*1.5+'V'+height;
 return '<pattern id="'+id+'mesh" width="'+pitch+'" height="'+height+'" patternUnits="userSpaceOnUse" patternTransform="rotate(-7)"><path d="'+web+'" fill="none" stroke="var(--mesh-metal)" stroke-width="'+(mini?.64:.51)+'"/></pattern>';
}
function tube(d,mini,off,groupEnd=false){
 const p='nt'+(++seq),darkGlass=vac?'#4a3325':'#213744',body=vac?'M7 94 4 75V34C4 17 13 7 24 7c12 0 21 10 21 27v41l-4 19Z':'M7 94 5 73V34C5 17 13 7 24 7s19 10 19 27v39l-3 21Z',metalA=vac?'#faf1d1':'#d3e1e5',metalB=vac?'#705338':'#354652',metalC=vac?'#ab8452':'#788b9a';
 return '<span class="socket'+(mini?' socket-mini':'')+(off?' socket-off':'')+(groupEnd?' group-end':'')+'" aria-hidden="true"><svg class="tube'+(mini?' mini':'')+(off?' off':'')+'" viewBox="0 0 48 108" data-glass="'+p+'" aria-hidden="true"><defs>'+
 '<linearGradient id="'+p+'glass" x1="0" x2="1"><stop stop-color="'+darkGlass+'" stop-opacity=".85"/><stop offset=".16" stop-color="'+darkGlass+'" stop-opacity=".60"/><stop offset=".45" stop-color="#161c20" stop-opacity=".85"/><stop offset=".83" stop-color="#24292b" stop-opacity=".87"/><stop offset="1" stop-color="'+darkGlass+'"/></linearGradient>'+
 '<radialGradient id="'+p+'fade" cx=".51" cy=".55" r=".65"><stop stop-color="#b65e24" stop-opacity=".36"/><stop offset="1" stop-color="#633e20" stop-opacity="0"/></radialGradient>'+
 '<linearGradient id="'+p+'metal"><stop stop-color="'+metalB+'"/><stop offset=".17" stop-color="'+metalA+'"/><stop offset=".36" stop-color="'+metalC+'"/><stop offset=".75" stop-color="'+metalC+'"/><stop offset="1" stop-color="'+metalB+'"/></linearGradient>'+
 '<linearGradient id="'+p+'reflect" x1="0" x2=".94" y1=".18" y2=".46"><stop stop-color="#fff" stop-opacity=".68"/><stop offset=".34" stop-color="#eefbff" stop-opacity=".23"/><stop offset="1" stop-color="#effaff" stop-opacity="0"/></linearGradient>'+
 '<linearGradient id="'+p+'edge" x1="0" y1="0" x2=".95" y2=".9"><stop stop-color="#d1cec2" stop-opacity=".84"/><stop offset=".44" stop-color="#a6a39b" stop-opacity=".64"/><stop offset="1" stop-color="#898278" stop-opacity=".46"/></linearGradient>'+
 gauze(p,mini)+'<clipPath id="'+p+'bore"><path d="M8 83V34C8 20 15 12 24 12s17 8 17 22v49Z"/></clipPath>'+
 '<filter id="'+p+'halo" x="-75%" y="-75%" width="250%" height="250%"><feGaussianBlur stdDeviation="2.35"/></filter></defs>'+
 '<ellipse cx="24" cy="103" rx="24" ry="4" fill="#0a0e10" opacity=".59"/><path class="tube-glass-outline" d="'+body+'" fill="url(#'+p+'glass)" style="--tube-edge-gradient:url(#'+p+'edge)" stroke="'+(vac?'#bd9874':'#829da9')+'" stroke-width="1.08"/>'+
 '<path class="mesh-face" d="M10.6 82V34C10.6 23.5 16.8 17 24 17s13.4 6.5 13.4 17v48Z" fill="url(#'+p+'mesh)" opacity="var(--mesh-base)"/>'+
 '<path d="M11 85V36C11 23 16 17 24 17c9 0 14 8 14 20v48" stroke="#8a806c" stroke-width=".54" opacity=".8" fill="none"/>'+
 (off?'':'<ellipse class="tube-live-gas" cx="24" cy="54" rx="18" ry="31" fill="url(#'+p+'fade)"/>')+
 '<g transform="translate(10 24) scale(1.07 1.25)" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="'+digs[8]+'" stroke="#8e806f" opacity=".54" stroke-width="1.15"/><path d="'+digs[6]+'" stroke="#756451" opacity=".54" stroke-width=".68"/>'+
 (off?'':'<path class="tube-cold-wire" d="'+digs[d]+'" stroke="var(--cold-wire)" stroke-width="1.35"/><path class="tube-live-halo" d="'+digs[d]+'" stroke="#fa671c" opacity=".9" stroke-width="5" filter="url(#'+p+'halo)"/><path class="tube-live-edge" d="'+digs[d]+'" stroke="#ff9550" stroke-width="2.55"/><path class="tube-live-core" d="'+digs[d]+'" stroke="#ffddb0" stroke-width=".94"/>')+'</g>'+
 '<path d="M7.4 44v-9.4C7.4 19 15 10 24 10c5.5 0 10.5 4.5 13.8 10.5-6-5.2-16.8-6.2-23 1.7-4.5 5.8-4.1 13.2-7.4 21.8Z" fill="url(#'+p+'reflect)"/>'+
 '<path d="M8.2 43v30l1.3 10M13 17c3-4.5 6.8-6 11.3-6" stroke="#f1faff" opacity=".42" stroke-linecap="round" fill="none"/>'+
 '<path class="tube-glass-side" d="M41 37V73l-2 11" stroke="'+(vac?'#ffe8ba':'#d7ecf5')+'" stroke-width="1.2" opacity=".25" fill="none"/>'+
 '<path d="M15 83v10m6-10v10m6-10v10m6-10v10" stroke="#d7ae78" stroke-width="1.1" opacity=".8"/>'+
 '<path d="M6 90h36v13H6Z" fill="url(#'+p+'metal)" stroke="'+metalB+'"/><path d="M4 93h40v2H4Z" fill="'+metalA+'" opacity=".7"/>'+
 '<path d="M4 101h40v4H4Z" fill="url(#'+p+'metal)" stroke="'+metalB+'" stroke-width=".75"/><path d="M10 96v4m4-4v4m4-4v4m4-4v4m4-4v4m4-4v4m4-4v4m4-4v4" stroke="'+metalB+'" opacity=".66" stroke-width=".7"/></svg></span>';
}
// These signs belong to the instrument, not to the UI font. The decimal pin
// marks the change in tube size; the currency sign is a cold stamped wire.
function hardwareMark(unit,lit){
 const d=unit?'M5.1 7.2C6.3 3.2 13.9 2.7 14.6 6.9c.6 3.3-7.2 5.2-8 8.5-.8 3.7 5.1 4.4 8.9 1.1M3.2 10h13.2M2.8 12.9H16':'M3.8 2.4c.3 1.8-.3 4.2-2 5.8';
 return '<span class="'+(unit?'unit':'comma')+' hardware-mark'+(lit?' lit':'')+'" aria-hidden="true"><svg viewBox="'+(unit?'0 0 20 23':'0 0 7 11')+'" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="'+d+'" transform="translate(0 .85)" class="mark-groove"/><path d="'+d+'" class="mark-metal"/></svg></span>';
}
function draw(value){
 const box=$('net'),amount=value===null?'':formatMoneyKop(value),parts=amount.split(','),whole=(parts[0]||'').replace(/\D/g,''),frac=parts[1]||'00';
 box.setAttribute('aria-label',value===null?'Результат відсутній':amount+' гривень');box.classList.toggle('empty',value===null);
 // Even the 9 whole digits attainable at the technical salary guard remain
 // individual lamps. Group only the new dense layout; ordinary 4–5 digits
 // retain the exact spacing/geometry of Mineral Lens.
 const dense=whole.length>5;
 box.toggleAttribute('data-dense',dense);
 const wholeTubes=Array.from(whole,(x,i)=>tube(x,false,false,dense&&i<whole.length-1&&(whole.length-i-1)%3===0));
 box.innerHTML=Array.from({length:Math.max(0,4-whole.length)},()=>tube(8,false,true)).join('')+wholeTubes.join('')+hardwareMark(false,value!==null)+Array.from(frac,x=>tube(x,true,value===null)).join('')+hardwareMark(true,value!==null);
}
function lens(rate){
 const p='ls-rate-'+rate,n=String(rate),s=n.length===2?.62:.79,step=27,left=32-((n.length-1)*step+26)*s/2;
 const centerY=n.length===2?30.8:28;
 const bore='url(#'+p+'bore)',gauzeFill='url(#'+p+'mesh)';
 let wires='',halos='';
 for(const [i,d] of [...n].entries()){
   const f='transform="translate('+(left+i*step*s)+' '+(centerY-21*s)+') scale('+s+')"';
   halos+='<path '+f+' d="'+digs[d]+'" stroke="#ff8433" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" data-halo-filter="url(#'+p+'halo)"/>';
   wires+='<g '+f+' fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="'+digs[d]+'" class="lens-filament" stroke="var(--sub)" stroke-width="1.95"/></g>';
 }
 // The aperture ends above the engraved unit, on a plane separate from the
 // gas and mesh. Static and replayed light both use this same clipped area.
 return '<svg class="lens" viewBox="0 0 64 64" aria-hidden="true" data-glass="'+p+'"><defs>'+gauze(p,false,true)+
 '<clipPath id="'+p+'bore"><path d="M11.875 45.8A24.4 24.4 0 1 1 52.125 45.8Z"/></clipPath>'+
 '<linearGradient id="'+p+'rim" x1="0" x2=".85" y1="0" y2="1"><stop stop-color="var(--top)"/><stop offset=".37" stop-color="var(--stroke)"/><stop offset=".6" stop-color="var(--top)"/><stop offset="1" stop-color="var(--stroke)"/></linearGradient>'+
 '<radialGradient id="'+p+'d" cx=".38" cy=".25" r=".78"><stop stop-color="var(--lens-face-a,var(--top))"/><stop offset=".72" stop-color="var(--lens-face-b,var(--across))"/><stop offset="1" stop-color="var(--stroke)"/></radialGradient>'+
 '<linearGradient id="'+p+'glass" x1=".06" y1=".06" x2=".82" y2=".64"><stop stop-color="#fff" stop-opacity=".85"/><stop offset=".54" stop-color="#f4f9f6" stop-opacity=".31"/><stop offset="1" stop-color="#f4f9f6" stop-opacity="0"/></linearGradient>'+
 '<filter id="'+p+'halo" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2"/></filter></defs>'+
 '<circle class="lens-ceramic-edge" cx="32" cy="32" r="30.5" fill="url(#'+p+'rim)" stroke="var(--stroke)"/>'+
 '<circle class="lens-ceramic-ticks" cx="32" cy="32" r="28.5" fill="none" stroke="var(--lens-tick,#fae6aa)" stroke-width="var(--lens-tick-width,.9)" stroke-dasharray=".5 2.1"/>'+
 '<circle class="lens-glass-seat" cx="32" cy="32" r="26.6" fill="var(--stroke)" stroke="var(--lens-seat,var(--stroke))" stroke-width="1.05"/>'+
 '<circle cx="32" cy="32" r="24.7" fill="url(#'+p+'d)"/>'+
 '<circle class="mesh-face lens-mesh" cx="32" cy="32" r="23.8" fill="'+gauzeFill+'" opacity="var(--mesh-lens)"/>'+
 '<path class="lens-glass-sheen" d="M8.8 31.9C9.5 18.7 19 9.1 32.1 8.7 22.8 11.7 15.9 18.9 13 27.8 11.6 31.5 10.2 32.9 8.8 31.9Z" fill="url(#'+p+'glass)"/>'+
 '<path class="lens-glass-top" d="M12 25A22 22 0 0 1 29 11" stroke="#e6f2f4" opacity=".52" stroke-width="1.1" fill="none" stroke-linecap="round"/>'+
 '<path class="lens-glass-gleam" d="M42 51Q49 48 51 42" stroke="#ffe4b0" opacity=".43" fill="none" stroke-linecap="round"/>'+
 '<g class="lens-filament-halo" clip-path="'+bore+'" fill="none">'+halos+'</g>'+wires+
 '<path class="lens-unit" d="M29.45 52.35L34.55 47.15M30.78 48.25a.95.95 0 1 1-1.9 0 .95.95 0 1 1 1.9 0ZM35.12 51.25a.95.95 0 1 1-1.9 0 .95.95 0 1 1 1.9 0Z" fill="none" stroke-linecap="round"/></svg>';
}

const lampMotion = createNixieMotion({readout:$('net'), lenses:$('lenses'), variant:'ember'});
// Optical editing begins at first editor focus, independently of OS keyboard.
document.addEventListener('phsr:edit-optics', e=>lampMotion.setKeyboard(e.detail.open,e.detail.transfer));
const ids = ['salary','tax','otc','iw'];
const fieldNames={salary:'Оклад брутто',tax:'Податки',otc:'План OTC',iw:'План IW'};
const messages = {
  format: 'Введіть число',
  precision: 'До 2 знаків після коми',
  range: { salary:'Від 0,01 до 1 млрд ₴', tax:'Від 0 до 100%', otc:'Від 0 до 100%', iw:'Від 0 до 100%' }
};
// Six physical stations have one identity for the entire session. Inputs change
// their electrical state, never their position, label nodes, mesh or glass.
const stations=BONUS_TIERS.map(({tier,rate})=>{
  const li=document.createElement('li'), text=tier?'від '+tier:'менше 95';
  li.dataset.active='false';li.dataset.tier=String(tier);
  li.innerHTML=lens(rate)+'<span class="threshold" aria-hidden="true">'+(tier?text:'&lt;95')+'</span>';
  $('lenses').append(li);
  return {tier,li,halos:[...li.querySelectorAll('.lens-filament-halo [data-halo-filter]')],release:0,label:'Виконання '+text+' відсотків, бонус '+rate+' відсотків'};
});
let lastDrawn=undefined;
// Unselected stations keep all glass/cathode geometry but allocate no static
// SVG blur. On release leave the filter in place until the existing 270 ms
// opacity fade has finished; reselecting cancels a pending release.
const reduceStationMotion = matchMedia('(prefers-reduced-motion: reduce)');
function setStationActive(station, active) {
  const {li,halos}=station;
  if ((li.dataset.active==='true')===active) return;
  clearTimeout(station.release);
  if (active) for (const path of halos) path.setAttribute('filter',path.dataset.haloFilter);
  li.dataset.active=String(active);
  if (!active) {
    const release=()=>{if(li.dataset.active==='false')for(const path of halos)path.removeAttribute('filter');};
    if(reduceStationMotion.matches)release();
    else station.release=setTimeout(release,320);
  }
}
function update() {
  const { errors, lines, totals } = calculateBonus(Object.fromEntries(ids.map(id => [id, $(id).value])));
  const issues={};
  for (const id of ids) {
    const error = errors[id];
    $(id).setAttribute('aria-invalid', String(Boolean(error)));
    // Native input retains the complete editable string. Compact only longer
    // entries, never below the 16px mobile focus threshold.
    $(id).classList.toggle('long-input',$(id).value.length>9);
    const below=!error && lines[id]?.tier===0;
    const detail=error ? (error==='range'?messages.range[id]:messages[error]||'Некоректне значення') :
      below?'нижче 95% · ставка 0%':'';
    $(id+'Error').textContent=detail;
    if(detail) {
      // A salary range error is either valid syntax for zero or above the
      // technical guard; the precise limit stays in the field's accessible
      // description and is not presented as a company compensation rule.
      const salaryRange=id==='salary'&&error==='range';
      const salaryZero=salaryRange&&/^0+$/.test($(id).value.replace(/[\s.,]/g,''));
      issues[id]={field:id,key:id+':'+(error||'below')+(salaryRange?(salaryZero?':zero':':large'):''),
        kind:error?'error':'info',title:below?id.toUpperCase():fieldNames[id],
        detail:salaryRange?(salaryZero?'Оклад має бути більшим за нуль':'Завелика сума окладу'):detail};
    }
  }
  feedback.sync(issues);
  const net=totals?.netKop ?? null;
  if(net!==lastDrawn){seq=0;draw(net);lastDrawn=net;}
  $('gross').textContent = totals ? formatMoneyKop(totals.grossKop)+' ₴' : '—';
  $('withheld').textContent = totals ? (totals.taxKop ? '−' : '')+formatMoneyKop(totals.taxKop)+' ₴' : '—';
  $('panelRate').textContent = totals ? totals.rate+'%' : '—';
  for (const id of ['gross','withheld','panelRate']) $(id).classList.toggle('long', $(id).textContent.length > 12);
  for(const station of stations) {
    const {tier,li,label}=station;
    const names=[lines.otc?.tier===tier?'OTC':'',lines.iw?.tier===tier?'IW':''].filter(Boolean);
    setStationActive(station,names.length>0);
    li.setAttribute('aria-label',label+(names.length?', '+names.join(' та '):''));
  }
  lampMotion.update({netKop:totals?.netKop ?? null, rate:totals?.rate ?? 0});
}
document.querySelector('form').addEventListener('submit', e => e.preventDefault());
ids.forEach(id => $(id).addEventListener('input',update));
$('clear').addEventListener('click', () => {
  feedback.reset();
  for (const id of ['salary','otc','iw']) $(id).value='';
  update(); // Clearing is not an edit: do not reopen the iOS keyboard.
});
// One editable estimate default, not a claim about current legal rates.
$('tax').defaultValue = DEFAULT_TAX;
$('tax').placeholder = 'Типово ' + DEFAULT_TAX;
$('taxUnit').textContent = 'У відсотках. Типове значення калькулятора: ' + DEFAULT_TAX + '%. Можна змінити.';
const feedback=createToastFeedback(ids.map(id=>$(id)));
update();
installUIMotion({variant:'satin'});
