// Same-origin, versioned shell. The current calculation is never forcibly
// reloaded; the browser activates a new worker when old clients have closed.
const base = new URL('../', import.meta.url);
const shell = new URL('index.html', base);
const manifest = document.querySelector('link[rel="manifest"]');
const marker = document.querySelector('meta[name="phsr-pwa-shell"]');
const ownDocument = (location.origin === base.origin &&
  (location.pathname === base.pathname || location.pathname === shell.pathname));
if (window.top === window && ownDocument && window.isSecureContext &&
    'serviceWorker' in navigator && manifest &&
    new URL(manifest.href).pathname === new URL('manifest.webmanifest', base).pathname &&
    document.querySelector('meta[name="phsr-pwa-shell"][content="r33.1"]')) {
  const revision = marker.content;
  const service = navigator.serviceWorker;
  const script = new URL('sw.js', base).href;
  let registration, lastCheck = 0, checkedController, pending = false, retry = false;
  function probe() {
    if (pending) { retry = true; return; }
    const controller = service.controller;
    if (!controller || controller.scriptURL !== script || checkedController === controller) return;
    pending = true;
    const channel = new MessageChannel();
    const finish = () => {
      clearTimeout(timer); channel.port1.close(); pending = false;
      if (retry) { retry = false; probe(); }
    };
    const timer = setTimeout(finish, 2500);
    channel.port1.onmessage = ({data}) => {
      checkedController = controller;
      if (data?.revision === revision && data.updated === true) {
        window.dispatchEvent(new Event('phsr:updated'));
      }
      finish();
    };
    try { controller.postMessage({type:'PHARMA_BONUS_SHELL', revision}, [channel.port2]); }
    catch { finish(); }
  }
  function check() {
    if (!registration || navigator.onLine === false || document.visibilityState !== 'visible' ||
        Date.now() - lastCheck < 60000) return;
    lastCheck = Date.now();
    registration.update().catch(() => {});
    probe();
  }
  function register() {
    service.addEventListener('controllerchange', probe);
    service.register(script, {scope:base.pathname, updateViaCache:'none'}).then(r => {
      registration = r; check(); probe();
    }).catch(() => {});
    window.addEventListener('online', check);
    document.addEventListener('visibilitychange', check);
    window.addEventListener('pageshow', check);
  }
  if (document.readyState === 'complete') register();
  else window.addEventListener('load', register, {once:true});
}
