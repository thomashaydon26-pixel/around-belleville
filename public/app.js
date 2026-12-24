/* Only for the phone app (Android and iPhone). The website never loads this file.
   Adds what a web page cannot do: garbage-night notifications, the phone's share sheet, saving to the calendar, and Back closing pop-ups. */
(() => {
  const C = window.Capacitor; if (!C?.isNativePlatform?.()) return;
  const call = (plugin, method, o = {}) => C.nativePromise(plugin, method, o), KEY = 'ab-remind', droid = C.getPlatform() === 'android';
  const on = () => { try { return localStorage.getItem(KEY) === '1' } catch { return false } }, set = v => { try { v ? localStorage.setItem(KEY, '1') : localStorage.removeItem(KEY) } catch {} };
  const clear = async () => { const p = await call('LocalNotifications', 'getPending'), n = (p.notifications || []).map(x => ({ id: x.id })); if (n.length) await call('LocalNotifications', 'cancel', { notifications: n }) };
  document.querySelector('link[rel=manifest]')?.remove();                     // already an app, so no "Add to Home Screen" tip
  window.YBApp = {
    on, label: () => on() ? 'Turn off reminders' : 'Remind me the night before',
    /* days: [the evening to remind, the pickup day in words]. A tap turns reminders on or off; opening the app tops them up. */
    async garbage(days, out, tap) {
      const say = t => { if (out) out.textContent = ' ' + t }, paint = () => { const b = document.getElementById('gcal'); if (b) b.textContent = YBApp.label() };
      try {
        if (tap && on()) { set(false); await clear(); paint(); return say('Reminders are off.') }
        if (tap) { const p = await call('LocalNotifications', 'requestPermissions'); if (p.display !== 'granted') return say('Notifications are off for this app. Turn them on in your phone’s settings.') }
        if (droid) await call('LocalNotifications', 'createChannel', { id: 'garbage', name: 'Garbage night', description: 'The evening before your pickup', importance: 4 });
        await clear();
        const list = days.map(([d, day], i) => ({ id: 100 + i, title: 'Garbage out tonight', body: `Pickup is ${day}. Out by 7 am.`, isExactNotification: false, ...(droid ? { channelId: 'garbage' } : {}), schedule: { at: new Date(d + 'T19:00:00').toISOString(), allowWhileIdle: true } })).filter(x => Date.parse(x.schedule.at) > Date.now()).slice(0, 50);
        if (list.length) await call('LocalNotifications', 'schedule', { notifications: list });
        set(true); paint(); if (tap) say('On. We’ll remind you at 7 pm the night before.');
      } catch (e) { console.error('reminders ' + (e?.message || e)); if (tap) say('That did not work. Try again.') }
    },
    async off() { if (on()) { set(false); try { await clear() } catch {} } },
    /* a calendar file: written to the phone, then handed to whichever app the person picks */
    async save({ filename, data }) {
      const f = await call('Filesystem', 'writeFile', { path: filename, data: await data.text(), directory: 'CACHE', encoding: 'utf8' });
      try { await call('Share', 'share', { title: 'Add to calendar', files: [f.uri] }) } catch (e) { if (!/cancel/i.test(e?.message || '')) throw e }
    }
  };
  navigator.share = async d => { try { await call('Share', 'share', { title: d.title, text: d.text, url: d.url }) } catch (e) { if (/cancel/i.test(e?.message || '')) throw new DOMException('Cancelled', 'AbortError'); throw e } };
  if (droid) C.nativeCallback('App', 'addListener', { eventName: 'backButton' }, () => {
    const d = [...document.querySelectorAll('dialog[open]')].pop(); if (d) return d.close();
    if (location.pathname !== '/') document.querySelector('nav a[href="/"]')?.click(); else call('App', 'minimizeApp');
  });
})();
