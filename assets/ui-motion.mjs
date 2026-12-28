// UI motion for the selected #38 material. Calculation and Nixie renderers
// remain independent. The observer sees their already-committed DOM updates.
const FIELD_NAMES = Object.freeze({
  salary: 'Оклад брутто', tax: 'Податки', otc: 'План OTC', iw: 'План IW',
});

// [duration in ms, peak opacity]. Separate values for each destination material.
const SPEC = Object.freeze({
  satin: {
    light: { ready:[1800,.45], zero:[1600,.46], invalid:[1600,.56], clear:[1200,.41] },
    dark:  { ready:[1600,.37], zero:[1400,.34], invalid:[1600,.51], clear:[1200,.32] },
  },
  pulse: {
    light: { ready:[345,.58], zero:[285,.66], invalid:[400,.69], clear:[190,.50] },
    dark:  { ready:[420,.51], zero:[340,.42], invalid:[450,.59], clear:[230,.39] },
  },
  glaze: {
    light: { ready:[590,.64], zero:[535,.56], invalid:[480,.63], clear:[320,.52] },
    dark:  { ready:[670,.51], zero:[595,.34], invalid:[535,.55], clear:[365,.35] },
  },
});

// Swap the live material once, synchronously. In particular, do not snapshot
// the entire page or run a masked transition over the lamps on mobile Safari.
export function changeThemeSmoothly(apply) { apply(); }

export const UI_MOTION_VARIANTS = Object.freeze(Object.keys(SPEC));
let activeInstallation;

export function installUIMotion({variant = 'satin'} = {}) {
  if (!Object.hasOwn(SPEC, variant)) throw new RangeError('Unknown motion variant');
  activeInstallation?.destroy();
  const html = document.documentElement;
  const form = document.querySelector('.inputs');
  const net = document.getElementById('net');
  const rate = document.getElementById('panelRate');
  const fields = Object.keys(FIELD_NAMES).map(id => document.getElementById(id));
  const notices = document.createElement('p');
  notices.className = 'ui-motion-sr';
  notices.setAttribute('role', 'status');
  notices.setAttribute('aria-atomic', 'true');
  form.after(notices);
  const motionPreference = matchMedia('(prefers-reduced-motion: reduce)');
  const effects = new Map();
  const control = new AbortController();
  const theme = () => html.dataset.theme === 'dark' ? 'dark' : 'light';
  let lastTheme = theme();
  let lastResultAt = -Infinity;
  let lastValidationAt = -Infinity;
  let stopped = false;

  function resultState() {
    const errors = fields.filter(input => input.getAttribute('aria-invalid') === 'true');
    if (errors.length) return ['invalid', errors];
    if (!net.hasAttribute('aria-label') || net.classList.contains('empty')) return ['incomplete', errors];
    const bonusRate = Number.parseInt(rate.textContent, 10);
    return [bonusRate === 0 ? 'zero' : 'ready', errors];
  }

  let [state, errors] = resultState();
  let errorKey = errors.map(input => input.id).join(' ');
  let resultKey = rate.textContent;
  html.dataset.uiMotionState = state;

  function remove(host) {
    const effect = effects.get(host);
    if (!effect) return;
    effects.delete(host);
    effect.animation.cancel();
    effect.el.remove();
  }

  function cue(host, name) {
    // Retarget an in-flight material glow from its current intensity, not black.
    const previous=effects.get(host);
    const carry=previous ? Math.max(0, Number(getComputedStyle(previous.el).opacity) || 0) : 0;
    remove(host);
    // The optical controller now owns actual etched readout warmth on
    // editor exit; never stack the old whole-ceramic cue over that envelope.
    if(host.classList.contains('indicator')&&(html.hasAttribute('data-optical-editing')||
      host.querySelector('[data-indicator-handoff],[data-ignition-pending]')))return;
    if (stopped || motionPreference.matches || document.hidden || !('animate' in host)) return;
    const [base, peak] = SPEC[variant][theme()][name];
    const duration=base;
    const el = document.createElement('span');
    el.className = 'ui-motion-effect';
    el.dataset.cue = name;
    el.dataset.uiVariant = variant;
    el.setAttribute('aria-hidden', 'true');
    host.append(el);
    // A smooth single pulse; no repeated flashes or animated filters/shadows.
    // For Glaze only, shift the tiny local gradient to suggest grazing light.
    const sweep = variant === 'glaze' && ['ready','clear'].includes(name);
    const keys = sweep
      ? [{opacity:0,backgroundPosition:'100% 0%'},{opacity:peak,backgroundPosition:'55% 0%',offset:.34},{opacity:0,backgroundPosition:'0% 0%'}]
      : [{opacity:Math.min(carry,peak),easing:'ease-in-out'},
         {opacity:peak,offset:.34,easing:'ease-in-out'},
         {opacity:peak*.9,offset:.51,easing:'cubic-bezier(.37,0,.36,1)'},{opacity:0}];
    const animation = el.animate(keys, {duration, easing:'linear'});
    const effect = {animation, el};
    effects.set(host, effect);
    animation.finished.then(() => {
      if (effects.get(host) === effect) {
        effects.delete(host);
        el.remove();
      }
    }).catch(() => {});
  }

  const summary = {
    incomplete: 'Щоб побачити розрахунок, заповніть усі чотири поля.',
    zero: 'Розрахунок завершено. Бонусна ставка 0%, обидва плани нижчі за 95%.',
  };
  function syncResult() {
    const [next, invalid] = resultState();
    const invalidKey = invalid.map(input => input.id).join(' ');
    const newRate = rate.textContent;
    const changedState = state !== next;
    const changedErrors = invalidKey !== errorKey;
    const now = performance.now();
    if (!changedState && !changedErrors && newRate === resultKey) return;
    const previousErrors = errorKey.split(' ');
    // Stop an old cue on a semantic change so errors and successes cannot overlap.
    if (changedState && next !== 'ready' && next !== 'zero') {
      for (const indicator of document.querySelectorAll('.indicator')) remove(indicator);
    }
    for (const input of fields) {
      if (previousErrors.includes(input.id) && !invalid.includes(input)) {
        remove(input.closest('.input-row'));
      }
    }
    if (next === 'invalid' && changedErrors && now - lastValidationAt >= 360) {
      lastValidationAt = now;
      for (const input of invalid) {
        if (!previousErrors.includes(input.id)) cue(input.closest('.input-row'), 'invalid');
      }
    }
    if ((next === 'ready' || next === 'zero') && !html.hasAttribute('data-optical-editing') && now - lastResultAt >= 360) {
      lastResultAt = now;
      for (const indicator of document.querySelectorAll('.indicator')) cue(indicator, next);
    }
    if (changedState || changedErrors) {
      notices.textContent = next === 'invalid'
        ? 'Перевірте поля: ' + invalid.map(input => FIELD_NAMES[input.id]).join(', ') + '.'
        : summary[next] || '';
    }
    state = next;
    errorKey = invalidKey;
    resultKey = newRate;
    html.dataset.uiMotionState = state;
  }

  const observer = new MutationObserver(records => {
    if (records.some(record => record.target === html) && theme() !== lastTheme) {
      lastTheme = theme();
      // Theme change never restarts or delays the calculator.
      for (const host of effects.keys()) remove(host);
    }
    if (records.some(record => record.target !== html)) syncResult();
  });
  observer.observe(html, {attributes:true, attributeFilter:['data-theme']});
  observer.observe(net, {attributes:true, attributeFilter:['aria-label']});
  observer.observe(rate, {childList:true, characterData:true, subtree:true});
  for (const field of fields) observer.observe(field, {attributes:true, attributeFilter:['aria-invalid']});
  // Clear contact light is owned by touch-motion; no second pulse.
  document.addEventListener('phsr:edit-optics',event=>{
    if(event.detail.open)for(const indicator of document.querySelectorAll('.indicator'))remove(indicator);
  },{signal:control.signal});
  const cancelOnPreference = () => {
    if (motionPreference.matches) for (const host of effects.keys()) remove(host);
  };
  const cancelOnHide = () => {
    if (document.hidden) for (const host of effects.keys()) remove(host);
  };
  motionPreference.addEventListener('change', cancelOnPreference);
  document.addEventListener('visibilitychange', cancelOnHide, {signal:control.signal});
  const instance = {
    destroy() {
      stopped = true;
      observer.disconnect();
      control.abort();
      motionPreference.removeEventListener('change', cancelOnPreference);
      for (const host of effects.keys()) remove(host);
      notices.remove();
      delete html.dataset.uiMotionState;
      if (activeInstallation === instance) activeInstallation = undefined;
    },
  };
  activeInstallation = instance;
  return instance;
}
