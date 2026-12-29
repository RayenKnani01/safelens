// Page « Alertes » de DerrickSafe. Elle ne parle à aucun serveur : l'abonnement va du téléphone à l'application, qui le donne au serveur du site.
(() => {
  'use strict';

  /** Clé publique du serveur, si l'adresse de la page ne la donne pas. */
  const DEFAULT_KEY = 'BAEqZLs0gBYKXa6nS2IA6kKdsAegJbY3Nb42riGLhjArv_h1CDYZCMg9T4HsMRzwJMVYoJIMwRu4nSZVeDV3R2Q';

  const TEXTS = {
    fr: {
      title: 'Alertes', install: 'Ajoutez cette page à l’écran d’accueil', installWhy: 'C’est ce qui permet à l’iPhone de sonner, même DerrickSafe fermé et écran verrouillé.',
      s1: 'Touchez ••• puis Partager', s2: 'Choisissez « Sur l’écran d’accueil »', s3: 'Touchez Ajouter, sans rien changer', s4: 'Ouvrez la nouvelle icône Alertes',
      s2note: 'Vous ne voyez pas ce choix ? Touchez « En voir plus ».',
      allow: 'Autorisez les alertes', allowWhy: 'Le téléphone va vous demander l’accord. Touchez Autoriser.', allowButton: 'Autoriser les alertes', wait: 'Un instant…',
      link: 'Dernière étape', linkWhy: 'Reliez ce téléphone à votre compte. DerrickSafe s’ouvre et vous demande de confirmer.', linkButton: 'Relier à mon compte',
      done: 'Ce téléphone est prêt', doneWhy: 'Gardez cette icône : la supprimer arrête les alertes. Pour vérifier, dans DerrickSafe : Profil → Alertes sur le téléphone.', doneOther: 'Pour vérifier, dans DerrickSafe : Profil → Alertes sur le téléphone.', open: 'Ouvrir DerrickSafe', again: 'Relier à nouveau',
      denied: 'Les alertes sont refusées', deniedIos: 'Ouvrez Réglages → Notifications → Alertes, et autorisez-les. Puis revenez ici.', deniedOther: 'Touchez l’icône à gauche de l’adresse, puis autorisez les notifications. Rechargez ensuite la page.',
      old: 'Ce navigateur ne sait pas recevoir d’alertes', oldIos: 'Il faut iOS 16.4 ou plus récent.', oldOther: 'Essayez avec Chrome.',
      fromApp: 'Commencez dans DerrickSafe', fromAppWhy: 'Ouvrez DerrickSafe → Profil → Alertes sur le téléphone, puis suivez les étapes.',
      failed: 'Le téléphone n’a pas pu s’abonner. Vérifiez Internet, puis réessayez.',
      emergency: 'URGENCE sur votre site', drill: 'EXERCICE d’urgence', alerts: 'Nouvelle alerte', answer: 'Dites si vous êtes en sécurité.', detail: 'Le détail est dans DerrickSafe.', at: 'Reçue à {t}', settings: 'Réglages des alertes',
      private: 'Cette page n’envoie rien et ne garde aucune donnée sur vous.',
    },
    en: {
      title: 'Alerts', install: 'Add this page to your Home Screen', installWhy: 'This is what lets the iPhone ring, even with DerrickSafe closed and the screen locked.',
      s1: 'Tap ••• then Share', s2: 'Choose “Add to Home Screen”', s3: 'Tap Add, without changing anything', s4: 'Open the new Alerts icon',
      s2note: 'Can’t see it? Tap “View More”.',
      allow: 'Allow alerts', allowWhy: 'The phone will ask for your permission. Tap Allow.', allowButton: 'Allow alerts', wait: 'One moment…',
      link: 'Last step', linkWhy: 'Link this phone to your account. DerrickSafe opens and asks you to confirm.', linkButton: 'Link to my account',
      done: 'This phone is ready', doneWhy: 'Keep this icon: deleting it stops the alerts. To check, in DerrickSafe: Profile → Alerts on the phone.', doneOther: 'To check, in DerrickSafe: Profile → Alerts on the phone.', open: 'Open DerrickSafe', again: 'Link again',
      denied: 'Alerts are blocked', deniedIos: 'Open Settings → Notifications → Alerts and allow them. Then come back here.', deniedOther: 'Tap the icon left of the address, then allow notifications. Reload the page afterwards.',
      old: 'This browser cannot receive alerts', oldIos: 'You need iOS 16.4 or later.', oldOther: 'Try with Chrome.',
      fromApp: 'Start in DerrickSafe', fromAppWhy: 'Open DerrickSafe → Profile → Alerts on the phone, then follow the steps.',
      failed: 'The phone could not subscribe. Check the Internet connection, then try again.',
      emergency: 'EMERGENCY on your site', drill: 'Emergency DRILL', alerts: 'New alert', answer: 'Say if you are safe.', detail: 'The details are in DerrickSafe.', at: 'Received at {t}', settings: 'Alert settings',
      private: 'This page sends nothing and keeps no data about you.',
    },
    ar: {
      title: 'التنبيهات', install: 'أضف هذه الصفحة إلى الشاشة الرئيسية', installWhy: 'هذا ما يسمح للآيفون بالرنين حتى عندما يكون DerrickSafe مغلقًا والشاشة مقفلة.',
      s1: 'المس ••• ثم مشاركة', s2: 'اختر « إضافة إلى الشاشة الرئيسية »', s3: 'المس إضافة، دون تغيير أي شيء', s4: 'افتح الأيقونة الجديدة: التنبيهات',
      s2note: 'لا ترى هذا الخيار؟ المس « عرض المزيد ».',
      allow: 'اسمح بالتنبيهات', allowWhy: 'سيطلب الهاتف موافقتك. المس سماح.', allowButton: 'السماح بالتنبيهات', wait: 'لحظة…',
      link: 'الخطوة الأخيرة', linkWhy: 'اربط هذا الهاتف بحسابك. سيُفتح DerrickSafe ويطلب منك التأكيد.', linkButton: 'الربط بحسابي',
      done: 'هذا الهاتف جاهز', doneWhy: 'احتفظ بهذه الأيقونة: حذفها يوقف التنبيهات. للتحقق، في DerrickSafe: الملف الشخصي ← التنبيهات على الهاتف.', doneOther: 'للتحقق، في DerrickSafe: الملف الشخصي ← التنبيهات على الهاتف.', open: 'فتح DerrickSafe', again: 'الربط من جديد',
      denied: 'التنبيهات مرفوضة', deniedIos: 'افتح الإعدادات ← الإشعارات ← التنبيهات واسمح بها، ثم عد إلى هنا.', deniedOther: 'المس الأيقونة بجانب العنوان، ثم اسمح بالإشعارات وأعد تحميل الصفحة.',
      old: 'هذا المتصفح لا يستطيع استقبال التنبيهات', oldIos: 'يلزم iOS 16.4 أو أحدث.', oldOther: 'جرّب مع Chrome.',
      fromApp: 'ابدأ من DerrickSafe', fromAppWhy: 'افتح DerrickSafe ← الملف الشخصي ← التنبيهات على الهاتف، ثم اتبع الخطوات.',
      failed: 'تعذّر الاشتراك. تحقق من الإنترنت ثم أعد المحاولة.',
      emergency: 'حالة طوارئ في موقعك', drill: 'تمرين طوارئ', alerts: 'تنبيه جديد', answer: 'أخبرنا إن كنت في أمان.', detail: 'التفاصيل في DerrickSafe.', at: 'وصل في {t}', settings: 'إعدادات التنبيهات',
      private: 'هذه الصفحة لا ترسل شيئًا ولا تحتفظ بأي بيانات عنك.',
    },
  };

  // Icônes dessinées ici : « partager », « ajouter », « ouvrir », « fait ».
  const ICONS = {
    share: 'M12 15V3.5M8 7l4-4 4 4M7 10.5H5.5V21h13V10.5H17', add: 'M5 3.5h14A1.5 1.5 0 0 1 20.5 5v14a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 19V5A1.5 1.5 0 0 1 5 3.5ZM12 8v8M8 12h8',
    bell: 'M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 2h-15ZM10 21h4', check: 'M5 12.5l4.5 4.5L19 7.5', tap: 'M5 3.5h14v17H5ZM10 17.5h4',
  };

  const store = {
    get(k) { try { return localStorage.getItem(k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch { /* navigation privée */ } },
  };
  const query = new URLSearchParams(location.search);
  const language = [query.get('l'), store.get('l'), (navigator.language || '').slice(0, 2)].find((l) => l in TEXTS) || 'fr';
  const key = [query.get('k'), store.get('k'), DEFAULT_KEY].find((k) => /^B[A-Za-z0-9_-]{86}$/.test(k || '')) || '';
  store.set('l', language);
  if (key) store.set('k', key);

  const t = TEXTS[language];
  document.documentElement.lang = language;
  document.documentElement.dir = language === 'ar' ? 'rtl' : 'ltr';
  document.title = `DerrickSafe · ${t.title}`;
  document.querySelector('meta[name=apple-mobile-web-app-title]').content = t.title;
  document.querySelector('link[rel=manifest]').href = `${language}.webmanifest`;

  const ios = /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
  const installed = navigator.standalone === true || matchMedia('(display-mode: standalone)').matches;
  const able = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
  const view = document.getElementById('view');
  const ready = 'serviceWorker' in navigator ? navigator.serviceWorker.register('sw.js').then(() => navigator.serviceWorker.ready).catch(() => null) : Promise.resolve(null);
  let failed = false, settings = false;

  /** Petit constructeur : rien n'est jamais inséré comme du HTML. */
  function el(tag, props = {}, ...children) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) {
      if (k === 'on') e.addEventListener('click', v);
      else if (v != null) e.setAttribute(k, v);
    }
    e.append(...children.filter((c) => c != null));
    return e;
  }
  function icon(name) {
    const NS = 'http://www.w3.org/2000/svg', s = document.createElementNS(NS, 'svg'), p = document.createElementNS(NS, 'path');
    for (const [k, v] of Object.entries({ viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '1.8', 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true' })) s.setAttribute(k, v);
    p.setAttribute('d', ICONS[name]);
    s.append(p);
    return s;
  }
  const show = (...nodes) => view.replaceChildren(...nodes.filter((n) => n != null));
  const h1 = (text) => el('h1', {}, text), p = (text, c = 'muted') => el('p', { class: c }, text);
  const end = (...nodes) => el('div', { class: 'end' }, ...nodes);

  /** Alerte touchée : « #o=emergency&d=… ». Le sujet vient d'une liste fermée, jamais du lien. */
  function alertOf(hash) {
    const h = new URLSearchParams(hash.replace(/^#/, '')), kind = h.get('o');
    return ['emergency', 'drill', 'alerts'].includes(kind) ? { kind, at: Number(h.get('d')) || 0 } : null;
  }

  function showAlert(a) {
    const call = a.kind !== 'alerts', link = `safelens://${call ? 'emergency' : 'alerts'}`;
    document.body.className = a.kind === 'emergency' ? 'urgent' : a.kind === 'drill' ? 'drill' : '';
    view.className = call ? 'call' : '';
    const time = a.at ? new Date(a.at * 1000).toLocaleTimeString(language === 'ar' ? 'ar-TN' : language, { hour: '2-digit', minute: '2-digit' }) : '';
    show(h1(t[a.kind]), p(call ? t.answer : t.detail), time ? p(t.at.replace('{t}', time), 'muted small') : null,
      end(el('a', { class: 'button', href: link }, t.open), el('button', { class: 'button plain', type: 'button', on: () => { settings = true; render(); } }, t.settings)));
    // L'iPhone propose d'ouvrir l'application ; une seule fois par alerte, pour pouvoir revenir ici.
    const id = `${a.kind}-${a.at}`;
    if (ios && installed && store.get('opened') !== id) {
      store.set('opened', id);
      setTimeout(() => { location.href = link; }, 400);
    }
  }

  const step = (n, text, name) => el('li', {}, el('span', {}, String(n)), el('span', {}, text), icon(name));
  const url64 = (text) => btoa(text).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  const bytes = (b64) => Uint8Array.from(atob(b64.replace(/-/g, '+').replace(/_/g, '/')), (c) => c.charCodeAt(0));
  const sameKey = (sub) => {
    const k = sub.options && sub.options.applicationServerKey;
    return !k || url64(String.fromCharCode(...new Uint8Array(k))) === key;
  };

  async function subscribe(event) {
    const button = event.currentTarget;
    button.disabled = true;
    button.textContent = t.wait;
    failed = false;
    try {
      // D'abord l'accord : l'iPhone ne le demande que pendant l'appui sur le bouton.
      if ((await Notification.requestPermission()) === 'granted') {
        const reg = await ready, old = await reg.pushManager.getSubscription();
        if (old && !sameKey(old)) await old.unsubscribe();
        await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: bytes(key) });
      }
    } catch (e) {
      console.warn(e);
      failed = true;
    }
    render();
  }

  async function render() {
    const alert = settings ? null : alertOf(location.hash);
    if (alert) return showAlert(alert);
    document.body.className = view.className = '';
    if (ios && !installed) {
      return show(h1(t.install), p(t.installWhy), el('ol', {}, step(1, t.s1, 'share'), step(2, t.s2, 'add'), step(3, t.s3, 'check'), step(4, t.s4, 'tap')), p(t.s2note, 'muted small'), p(t.private, 'muted small'));
    }
    if (!able) return show(h1(t.old), p(ios ? t.oldIos : t.oldOther));
    if (Notification.permission === 'denied') return show(h1(t.denied), p(ios ? t.deniedIos : t.deniedOther));
    if (!key) return show(h1(t.fromApp), p(t.fromAppWhy));
    // Sans accord, il n'y a rien à attendre : le bouton s'affiche tout de suite.
    const reg = Notification.permission === 'granted' ? await ready : null;
    const sub = reg ? await reg.pushManager.getSubscription() : null;
    if (!sub || !sameKey(sub)) {
      return show(h1(t.allow), p(t.allowWhy), failed ? p(t.failed, 'error') : null, p(t.private, 'muted small'), end(el('button', { class: 'button', type: 'button', id: 'allow', on: subscribe }, t.allowButton)));
    }
    const { endpoint, keys } = sub.toJSON();
    const link = `safelens://push?d=${url64(JSON.stringify({ endpoint, keys: { p256dh: keys.p256dh, auth: keys.auth } }))}`;
    const linked = store.get('linked') === endpoint;
    const connect = el('a', { class: linked ? 'button plain' : 'button', id: 'link', href: link, on: () => { store.set('linked', endpoint); setTimeout(render, 1500); } }, linked ? t.again : t.linkButton);
    if (!linked) return show(h1(t.link), p(t.linkWhy), end(connect));
    const tick = el('div', { class: 'done' }, icon('check'));
    show(tick, h1(t.done), p(ios ? t.doneWhy : t.doneOther), end(el('a', { class: 'button', href: 'safelens://alerts' }, t.open), connect));
  }

  addEventListener('hashchange', () => { settings = false; render(); });
  if ('serviceWorker' in navigator) navigator.serviceWorker.addEventListener('message', (e) => {
    if (!e.data || !alertOf(e.data.hash || '')) return;
    if (location.hash === e.data.hash) { settings = false; render(); } else location.hash = e.data.hash;
  });
  // Retour des Réglages : l'accord a pu changer.
  document.addEventListener('visibilitychange', () => { if (!document.hidden && !alertOf(location.hash)) render(); });
  render();
})();
