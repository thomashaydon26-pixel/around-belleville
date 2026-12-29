// "Add an Event": a resident fills in the form, confirms by email, an agent recommends, and the owner decides.
// Contact details are kept privately so someone is answerable for each event. They are shown only if the person asks.
// Needs secrets RESEND_KEY (to send email) and, for the agent's opinion, ANTHROPIC_API_KEY. Without RESEND_KEY the form stays closed.
// EVENTS_AUTO = "yes" lets the agent publish and refuse by itself. Without it, every event waits for the owner.
import RULES from './moderation.js';
export const TOWNS = ['Belleville', 'Trenton', 'Quinte West', 'Frankford', 'Stirling', 'Foxboro', 'Corbyville', 'Shannonville', 'Tyendinaga', 'Deseronto', 'Napanee', 'Picton', 'Wellington', 'Bloomfield', 'Prince Edward County', 'Brighton', 'Tweed', 'Madoc', 'Marmora'];
export const KINDS = ['Music & shows', 'Seasonal & markets', 'Sports', 'Kids & family', 'Art & film', 'Classes & talks', 'Clubs & social', 'Food & drink', 'Health & outdoors', 'Community & causes', 'Pets & animals', 'Other'];
const FROM = 'Your Belleville <events@yourbelleville.ca>', SITE = 'https://yourbelleville.ca', REPO = 'thomashaydon26-pixel/around-belleville';
const J = (o, status = 200, h = {}) => new Response(JSON.stringify(o), { status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', ...h } });
const clean = (s, n) => String(s ?? '').replace(/[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff<>]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, n);
const esc = s => String(s).replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
const sha = async s => [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)))].map(b => b.toString(16).padStart(2, '0')).join('');
const rand = () => [...crypto.getRandomValues(new Uint8Array(20))].map(b => b.toString(16).padStart(2, '0')).join('');
export const today = (plus = 0) => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Toronto' }).format(new Date(Date.now() + plus * 864e5));
const nice = d => new Date(d + 'T12:00:00Z').toLocaleDateString('en-CA', { weekday: 'long', month: 'long', day: 'numeric', timeZone: 'UTC' });
const hm = t => { const [h, m] = t.split(':').map(Number); return `${h % 12 || 12}${m ? ':' + String(m).padStart(2, '0') : ''} ${h < 12 ? 'am' : 'pm'}`; };
const whenText = w => w.map(([d, a, b]) => `${nice(d)}, ${hm(a)}${b ? ' to ' + hm(b) : ''}`).join('; ');

// Checks what the form sent. Returns { ev, who } or { error } in words the person can act on.
export function check(b, day = today()) {
  if (!b || typeof b !== 'object') return { error: 'Something went wrong. Please try again.' };
  if (b.website2) return { error: 'Something went wrong. Please try again.' };          // a hidden box that only robots fill in
  const ev = { t: clean(b.t, 80), d: clean(b.d, 500), org: clean(b.org, 80), place: clean(b.place, 80), addr: clean(b.addr, 100), town: clean(b.town, 40), cat: clean(b.cat, 40), cost: clean(b.cost, 40), link: clean(b.link, 300), biz: b.biz === true, when: [] };
  const who = { name: clean(b.name, 60), email: clean(b.email, 120).toLowerCase(), phone: clean(b.phone, 30), show: { name: false, email: false, phone: false } };
  if (ev.t.length < 4) return { error: 'Add the event name.' };
  if (!Array.isArray(b.when) || !b.when.length || b.when.length > 10) return { error: 'Add the date and start time. You can add up to 10 dates.' };
  for (const w of b.when) {
    const [d, a, z] = Array.isArray(w) ? w : [];
    if (!/^\d{4}-\d\d-\d\d$/.test(d || '') || isNaN(Date.parse(d)) || !/^([01]\d|2[0-3]):[0-5]\d$/.test(a || '')) return { error: 'Add a date and a start time for each date.' };
    if (d < day) return { error: 'That date has already passed.' };
    if (d > today(183)) return { error: 'We list events up to six months ahead. Please add it closer to the date.' };
    if (z && (!/^([01]\d|2[0-3]):[0-5]\d$/.test(z) || z <= a)) return { error: 'The end time must be after the start time. Leave it empty if you are not sure.' };
    ev.when.push([d, a, z || null]);
  }
  ev.when.sort((x, y) => (x[0] + x[1]).localeCompare(y[0] + y[1]));
  if (ev.place.length < 2 || ev.addr.length < 3) return { error: 'Add the name of the place and its street address.' };
  if (!TOWNS.includes(ev.town)) return { error: 'Choose a town from the list.' };
  if (!KINDS.includes(ev.cat)) return { error: 'Choose what kind of event it is.' };
  if (!ev.cost) return { error: 'Say what it costs, or choose Free.' };
  if (ev.d.length < 10) return { error: 'Add a sentence or two about the event.' };
  if (ev.link && (!/^https?:\/\/[a-z0-9.-]+\.[a-z]{2,}(\/\S*)?$/i.test(ev.link) || /["'`\\]/.test(ev.link))) return { error: 'The link should start with https:// and be a full web address. You can also leave it empty.' };
  if (ev.org.length < 2) return { error: 'Say who is organizing it.' };
  if (who.name.replace(/[^a-z]/gi, '').length < 3 || /^(.)\1+$/i.test(who.name.replace(/\s/g, ''))) return { error: 'Add your full name.' };
  if (!/^[^\s@]+@[^\s@]+\.[a-z]{2,}$/i.test(who.email)) return { error: 'Check your email address.' };
  let p = who.phone.replace(/\D/g, ''); if (p.length === 11 && p[0] === '1') p = p.slice(1);
  if (p.length !== 10 || /^[01]/.test(p) || /^(\d)\1+$/.test(p) || p.slice(3) === '5550100') return { error: 'Add a 10-digit phone number, with the area code.' };
  who.phone = `${p.slice(0, 3)}-${p.slice(3, 6)}-${p.slice(6)}`;
  if (b.public !== true) return { error: 'Tick the box to confirm the event is open to the public.' };
  if (b.show && b.show.on === true) for (const k of ['name', 'email', 'phone']) who.show[k] = b.show[k] === true;
  if (b.show && b.show.on === true && !Object.values(who.show).some(Boolean)) return { error: 'Tick which details to show, or choose Only Your Belleville.' };
  return { ev, who };
}

const norm = s => String(s).toLowerCase().replace(/[^a-z0-9 ]/g, ' ').replace(/\b(the|st|street|ave|avenue|rd|road|dr|drive|blvd|e|w|n|s|east|west|north|south|unit|suite|belleville|on|ontario)\b/g, ' ').replace(/\s+/g, ' ').trim();
// The agent's opinion: fixed rules first, then the AI if there is a key. Any failure means "ask the owner".
export async function judge(env, ev, who) {
  const why = [], notes = []; let rec = 'publish', known = false, linkOk = false, page = '';
  try {
    const s = await (await fetch(env.SITE_EVENTS || SITE + '/events.json', { signal: AbortSignal.timeout(8000) })).json();
    const hit = Object.entries(s.venues).filter(([, v]) => norm(v[0]) === norm(ev.place) || v[1] && norm(v[1]) && norm(v[1]) === norm(ev.addr)).map(([k]) => k); known = hit.length > 0;
    const clash = s.events.filter(e => hit.includes(e.v) && e.when.some(w => ev.when.some(x => x[0] === w[0] && x[1] === w[1]))), W = norm(ev.t).split(' ').filter(w => w.length > 2);
    if (clash.some(e => W.filter(w => norm(e.t).split(' ').includes(w)).length >= Math.max(1, W.length / 2))) return { rec: 'refuse', why: ['It is already listed.'], fix: {}, ai: false };
    if (clash.length) notes.push(`Something else is listed at that place and time: ${clash[0].t}.`);
  } catch { notes.push('The site’s list could not be read, so duplicates were not checked.'); }
  if (ev.link) try {
    const u = new URL(ev.link); if (/^[\d.:\[\]]+$/.test(u.hostname) || !u.hostname.includes('.')) throw 0;
    const r = await fetch(u, { headers: { 'user-agent': 'YourBelleville/1.0 (checks one event link)' }, redirect: 'follow', signal: AbortSignal.timeout(7000) });
    if (r.ok && /text\/html|text\/plain/.test(r.headers.get('content-type') || '')) page = (await r.text()).slice(0, 300000).replace(/<(script|style)\b[\s\S]*?<\/\1>/gi, ' ').replace(/<[^>]+>/g, ' ').replace(/&\w+;/g, ' ').replace(/\s+/g, ' ');
    const W = norm(ev.t).split(' ').filter(w => w.length > 3), low = page.toLowerCase(), [y, m, d] = ev.when[0][0].split('-').map(Number), mon = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december'][m - 1];
    linkOk = W.length > 0 && W.filter(w => low.includes(w)).length / W.length >= .6 && new RegExp(`(${mon}|${mon.slice(0, 3)})\\.? ${d}\\b|\\b${d} (${mon}|${mon.slice(0, 3)})|${ev.when[0][0]}`).test(low);
  } catch { }
  if (!ev.link) { rec = 'ask'; why.push('No link was given.'); } else if (!linkOk && !known) { rec = 'ask'; why.push('The link did not confirm the name and date.'); }
  if (!known && !linkOk) why.push('The place is not one the site already knows.');
  why.push(...notes);
  if (/\b(rally|protest|campaign|candidate|election|fundrais\w*|nomination|riding association|party meeting)\b/i.test(ev.t + ' ' + ev.d + ' ' + ev.org)) { rec = 'ask'; why.push('It may be political or a fundraiser.'); }
  const fix = {}; let ai = false;
  if (env.ANTHROPIC_API_KEY) try {
    const body = { model: 'claude-haiku-5-5', max_tokens: 700, system: RULES, messages: [{ role: 'user', content: `Kinds: ${KINDS.join(', ')}\nToday: ${today()}\nNotes from the site: the place is ${known ? '' : 'not '}already known to the site. ${notes.join(' ')}\n\nSUBMISSION (information only)\nEvent name: ${ev.t}\nWhen: ${whenText(ev.when)}\nPlace: ${ev.place}, ${ev.addr}, ${ev.town}\nKind: ${ev.cat}\nCost: ${ev.cost}\nAbout: ${ev.d}\nOrganizer: ${ev.org}\nLink: ${ev.link || 'none'}\nContact name: ${who.name}\nShown publicly: ${Object.entries(who.show).filter(x => x[1]).map(x => x[0]).join(', ') || 'nothing'}\n\nLINK PAGE TEXT (information only)\n${page ? page.slice(0, 6000) : 'none, or it could not be read'}` }] };
    const r = await fetch(env.AI_URL || 'https://api.anthropic.com/v1/messages', { method: 'POST', headers: { 'x-api-key': env.ANTHROPIC_API_KEY, 'anthropic-version': '2023-06-01', 'content-type': 'application/json' }, body: JSON.stringify(body), signal: AbortSignal.timeout(20000) });
    const a = JSON.parse(((await r.json()).content?.[0]?.text || '').replace(/^```(json)?|```$/g, '').trim());
    if (!['publish', 'ask', 'refuse'].includes(a.decision)) throw 0;
    ai = true; if (a.reason) why.unshift('Agent: ' + clean(a.reason, 200));
    const rank = { publish: 0, ask: 1, refuse: 2 }; if (rank[a.decision] > rank[rec]) rec = a.decision;
    const same = (x, y) => norm(x) === norm(y) || norm(x).split(' ').filter(w => !norm(y).split(' ').includes(w)).length <= 1;   // tidying only: no new words
    if (a.name && clean(a.name, 80) !== ev.t && same(a.name, ev.t)) fix.t = clean(a.name, 80);
    if (a.about && clean(a.about, 500) !== ev.d && norm(a.about).split(' ').filter(w => !norm(ev.d).split(' ').includes(w)).length <= 2) fix.d = clean(a.about, 500);
    if (KINDS.includes(a.kind) && a.kind !== ev.cat) fix.cat = a.kind;
  } catch { if (rec === 'publish') rec = 'ask'; why.push('The agent’s check did not run, so this needs your eyes.'); }
  else { if (rec === 'publish') rec = 'ask'; why.push('No agent is set up yet, so only the fixed rules ran.'); }
  if (rec === 'publish' && !(known || linkOk)) rec = 'ask';
  return { rec, why, fix, ai };
}

async function mail(env, to, subject, lines) {
  const html = '<div style="font:16px/1.5 system-ui,sans-serif;color:#12242c;max-width:560px">' + lines.map(l => Array.isArray(l) ? `<p><a href="${esc(l[1])}" style="display:inline-block;background:#b8381f;color:#fff;padding:12px 18px;border-radius:8px;text-decoration:none;font-weight:600">${esc(l[0])}</a></p><p style="font-size:14px;color:#54656d">Or copy this link: ${esc(l[1])}</p>` : `<p>${esc(l)}</p>`).join('') + '<p style="font-size:14px;color:#54656d">Your Belleville is run by a Belleville resident, not the City. This address does not read replies.</p></div>';
  const text = lines.map(l => Array.isArray(l) ? `${l[0]}: ${l[1]}` : l).join('\n\n') + '\n\nYour Belleville is run by a Belleville resident, not the City. This address does not read replies.';
  const r = await fetch(env.MAIL_URL || 'https://api.resend.com/emails', { method: 'POST', headers: { authorization: 'Bearer ' + env.RESEND_KEY, 'content-type': 'application/json' }, body: JSON.stringify({ from: env.MAIL_FROM || FROM, to: [to], subject, html, text }), signal: AbortSignal.timeout(15000) });
  if (!r.ok) throw Error('mail ' + r.status);
}
const start = async (env, w) => { if (!env.GH_TOKEN) return; try { await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${w}/dispatches`, { method: 'POST', headers: { authorization: 'Bearer ' + env.GH_TOKEN, accept: 'application/vnd.github+json', 'user-agent': 'your-belleville' }, body: '{"ref":"main"}', signal: AbortSignal.timeout(15000) }); } catch { } };
const pageOf = (title, body) => new Response(`<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>${esc(title)}</title><body style="margin:0;font:18px/1.5 system-ui,sans-serif;color:#12242c;background:#f2f0ea"><div style="background:#0d5470;color:#fff;padding:18px 20px;font-weight:600">Your Belleville</div><div style="max-width:560px;margin:auto;padding:28px 20px"><h1 style="font-size:28px;line-height:1.2;margin:0 0 12px">${esc(title)}</h1>${body}<p><a href="${SITE}/#all-events" style="color:#0d5470">Back to Your Belleville</a></p></div></body></html>`, { headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store', 'x-robots-tag': 'noindex', 'referrer-policy': 'no-referrer', 'x-frame-options': 'DENY', 'x-content-type-options': 'nosniff', 'content-security-policy': "default-src 'none';style-src 'unsafe-inline';form-action 'self';frame-ancestors 'none';base-uri 'none'" } });

export const evInit = sql => sql.exec('CREATE TABLE IF NOT EXISTS sub(id TEXT PRIMARY KEY,t0 INTEGER,state TEXT,ev TEXT,who TEXT,tok TEXT,ip TEXT,rec TEXT,last TEXT,note TEXT)');
// Old records are removed: unconfirmed after 2 days, refused after 30 days, everything else 30 days after the event's last date.
export const evTidy = sql => { const now = Math.floor(Date.now() / 1000); sql.exec("DELETE FROM sub WHERE (state='new' AND t0<?) OR (state IN('no','gone') AND t0<?) OR last<?", now - 2 * 86400, now - 30 * 86400, today(-30)); };
const open = env => !!env.RESEND_KEY;
const rows = (sql, q, ...a) => [...sql.exec(q, ...a)].map(r => ({ ...r, ev: JSON.parse(r.ev), who: JSON.parse(r.who), rec: r.rec ? JSON.parse(r.rec) : null }));
const pub = r => ({ id: 'res-' + r.id.slice(0, 10), t: r.ev.t, d: r.ev.d, cat: r.ev.cat, cost: r.ev.cost, place: r.ev.place, addr: r.ev.addr, town: r.ev.town, when: r.ev.when, link: r.ev.link, org: r.ev.org, ...(typeof r.ev.biz === 'boolean' ? { biz: r.ev.biz } : {}), pc: Object.fromEntries(Object.entries(r.who.show).filter(x => x[1]).map(([k]) => [k, r.who[k]])) });
export const evList = sql => ({ wait: rows(sql, "SELECT id,t0,ev,who,rec FROM sub WHERE state='wait' ORDER BY t0"), live: rows(sql, "SELECT id,t0,ev,who,rec FROM sub WHERE state='live' AND last>=? ORDER BY last", today()) });

// The owner's own copy of every record, for safekeeping. Links and place markers that could unlock a record are left out.
export const evAll = sql => rows(sql, 'SELECT id,t0,state,ev,who,rec,last,note FROM sub ORDER BY t0');

// Runs inside the visit counter's database object. `me` is that object.
export async function evHandle(me, req, u) {
  const { sql, env } = me, p = u.pathname, base = req.headers.get('x-base') || '', now = Math.floor(Date.now() / 1000);
  if (p === '/ev/open') return J({ open: open(env), waiting: [...sql.exec("SELECT COUNT(*) n FROM sub WHERE state='wait'")][0].n });
  if (p === '/ev/added') return J(rows(sql, "SELECT id,ev,who,rec FROM sub WHERE state='live' AND last>=? ORDER BY last", today()).map(pub));
  if (p === '/ev/new') {
    if (!open(env)) return J({ error: 'Adding events is not open yet.' }, 503);
    let b; try { b = JSON.parse(await req.text()); } catch { return J({ error: 'Something went wrong. Please try again.' }, 400); }
    const c = check(b); if (c.error) return J({ error: c.error }, 400);
    const ip = (await sha((env.STATS_KEY || 'yb') + (req.headers.get('x-from') || ''))).slice(0, 16);
    const n = [...sql.exec('SELECT SUM(ip=?) a,SUM(json_extract(who,\'$.email\')=?) b,COUNT(*) c FROM sub WHERE t0>?', ip, c.who.email, now - 86400)][0];
    if (n.a >= 5 || n.b >= 3 || n.c >= 200) return J({ error: 'That is the most events we can take from one person in a day. Please try again tomorrow.' }, 429);
    const id = rand().slice(0, 24), k = rand();
    try { await mail(env, c.who.email, `Confirm your event: ${c.ev.t}`, [`Hi ${c.who.name},`, `Thanks for adding “${c.ev.t}” to Your Belleville. Please confirm your email address so we can review it.`, ['Confirm my event', `${base}/event/confirm?id=${id}&k=${k}`], 'The link works for two days. If you did not add this event, ignore this email and nothing will be listed.']); }
    catch { return J({ error: 'We could not send the confirmation email. Check the address, or try again in a few minutes.' }, 502); }
    sql.exec('INSERT INTO sub VALUES(?,?,?,?,?,?,?,?,?,?)', id, now, 'new', JSON.stringify(c.ev), JSON.stringify(c.who), await sha(k), ip, '', c.ev.when.at(-1)[0], '');
    return J({ ok: 1 });
  }
  const find = async () => { const r = rows(sql, 'SELECT * FROM sub WHERE id=?', u.searchParams.get('id') || '')[0]; return r && r.tok === await sha(u.searchParams.get('k') || '') ? r : null; };
  if (p === '/ev/confirm') {
    const r = await find(); if (!r) return pageOf('That link did not work', '<p>It may be more than two days old. Please add your event again.</p>');
    if (r.state !== 'new') return pageOf('Already confirmed', `<p>${r.state === 'live' ? 'Your event is listed.' : r.state === 'wait' ? 'Your event is waiting to be reviewed. We will email you.' : 'This event is not listed.'}</p>`);
    const rec = await judge(env, r.ev, r.who), auto = env.EVENTS_AUTO === 'yes', state = auto && rec.rec === 'publish' ? 'live' : auto && rec.rec === 'refuse' ? 'no' : 'wait';
    if (state === 'live') Object.assign(r.ev, rec.fix);
    sql.exec('UPDATE sub SET state=?,rec=?,ev=? WHERE id=?', state, JSON.stringify(rec), JSON.stringify(r.ev), r.id);
    if (state === 'wait') { await start(env, 'health.yml'); return pageOf('Thanks. Your event is being reviewed', `<p>“${esc(r.ev.t)}” will be checked by a person before it is listed. We will email you either way, usually within a day or two.</p>`); }
    await done(sql, env, r, state, rec.why.find(w => w.startsWith('Agent: '))?.slice(7) || rec.why[0] || '', base);
    return state === 'live' ? pageOf('Your event is approved', `<p>“${esc(r.ev.t)}” will show on the Events page within a few minutes.</p>`) : pageOf('We could not list this event', `<p>${esc(rec.why[0] || '')}</p>`);
  }
  if (p === '/ev/remove') {
    const r = await find(); if (!r || !['live', 'wait'].includes(r.state)) return pageOf('Nothing to remove', '<p>This event is not listed.</p>');
    if (req.method !== 'POST') return pageOf('Remove this event?', `<p>“${esc(r.ev.t)}” will come off Your Belleville.</p><form method="post"><button style="font:inherit;font-weight:600;background:#b8381f;color:#fff;border:0;border-radius:8px;padding:12px 18px;cursor:pointer">Remove my event</button></form>`);
    sql.exec("UPDATE sub SET state='gone',t0=? WHERE id=?", now, r.id); await start(env, 'daily.yml'); return pageOf('Your event is removed', '<p>It will be gone from the Events page within a few minutes.</p>');
  }
  if (p === '/ev/act') {                                          // the owner's decision, from the dashboard
    let b; try { b = JSON.parse(await req.text()); } catch { return J({}, 400); }
    const r = rows(sql, 'SELECT * FROM sub WHERE id=?', String(b.id || ''))[0]; if (!r) return J({ error: 'Not found' }, 404);
    if (b.do === 'approve' && r.state === 'wait') { if (b.tidy) Object.assign(r.ev, r.rec?.fix || {}); if (KINDS.includes(b.cat)) r.ev.cat = b.cat; if (typeof b.biz === 'boolean') r.ev.biz = b.biz; for (const [k, n, min] of [['t', 80, 4], ['d', 500, 10], ['place', 80, 2]]) { const x = clean(b[k], n); if (x.length >= min) r.ev[k] = x; } sql.exec("UPDATE sub SET state='live',ev=? WHERE id=?", JSON.stringify(r.ev), r.id); await done(sql, env, r, 'live', '', base); }
    else if (b.do === 'refuse' && r.state === 'wait') { sql.exec("UPDATE sub SET state='no',t0=?,note=? WHERE id=?", now, clean(b.why, 200), r.id); await done(sql, env, r, 'no', clean(b.why, 200), base); }
    else if (b.do === 'remove' && r.state === 'live') { sql.exec("UPDATE sub SET state='gone',t0=?,note=? WHERE id=?", now, clean(b.why, 200), r.id); await done(sql, env, r, 'gone', clean(b.why, 200), base); }
    else if (b.do === 'side' && r.state === 'live' && typeof b.biz === 'boolean') { r.ev.biz = b.biz; sql.exec('UPDATE sub SET ev=? WHERE id=?', JSON.stringify(r.ev), r.id); await start(env, 'daily.yml'); }     // moved between Community and Local Business. Nobody is emailed
    else return J({ error: 'Nothing to do' }, 409);
    return J({ ok: 1 });
  }
  return J({}, 404);
}
// Tells the submitter what happened, and starts a site update when the list changed.
async function done(sql, env, r, state, why, base) {
  let m;
  if (state === 'live') {
    const k = rand(); sql.exec('UPDATE sub SET tok=? WHERE id=?', await sha(k), r.id);     // a fresh private link, so they can take it down themselves
    m = [`Your event is on Your Belleville: ${r.ev.t}`, [`Good news. “${r.ev.t}” is approved and will show on the Events page within a few minutes.`, ['See the Events page', SITE + '/#all-events'], 'If plans change, you can take it down yourself. Keep this email.', ['Remove my event', `${base}/event/remove?id=${r.id}&k=${k}`], 'We keep your contact details until 30 days after the event, in case there is a problem.']];
  } else if (state === 'no') m = [`About your event: ${r.ev.t}`, [`Thanks for sending “${r.ev.t}”. We are not able to list it.`, why ? 'The reason: ' + why : 'It did not fit the rules for events on the site.', 'You are welcome to add it again if something was wrong or missing.']];
  else m = [`Your event was removed: ${r.ev.t}`, [`“${r.ev.t}” was taken off Your Belleville.`, why ? 'The reason: ' + why : 'If this is a surprise, you are welcome to add it again.']];
  try { await mail(env, r.who.email, m[0], m[1]); } catch { }
  if (state !== 'no') await start(env, 'daily.yml');
}

// The public addresses. Returns undefined for anything else.
export async function events(req, env) {
  const u = new URL(req.url), o = req.headers.get('origin') || '', p = u.pathname;
  if (!env.STATS || !(p === '/event' || p.startsWith('/event/') || p === '/events/added.json')) return;
  const box = env.STATS.get(env.STATS.idFromName('all')), h = { 'x-base': u.origin, 'x-from': req.headers.get('cf-connecting-ip') || '' }, cors = { 'access-control-allow-origin': '*' };
  const to = async (path, init = {}) => box.fetch('https://x' + path + u.search, { ...init, headers: h });
  if (p === '/event/open' && req.method === 'GET') { const r = await to('/ev/open'); return J(await r.json(), 200, cors); }
  if (p === '/events/added.json' && req.method === 'GET') { const r = await to('/ev/added'); return J(await r.json(), 200, { ...cors, 'cache-control': 'public, max-age=60' }); }
  if (p === '/event') {
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: { 'access-control-allow-origin': o, 'access-control-allow-headers': 'content-type', 'access-control-max-age': '86400' } });
    if (req.method !== 'POST' || !/^https?:\/\/(www\.)?yourbelleville\.ca$/.test(o)) return new Response('Not allowed', { status: 403 });
    const b = await req.text(); if (b.length > 6000) return J({ error: 'That is too long.' }, 413, { 'access-control-allow-origin': o });
    const r = await to('/ev/new', { method: 'POST', body: b }); return J(await r.json(), r.status, { 'access-control-allow-origin': o, vary: 'origin' });
  }
  if (p === '/event/confirm' && req.method === 'GET') return to('/ev/confirm');
  if (p === '/event/remove' && ['GET', 'POST'].includes(req.method)) return to('/ev/remove', { method: req.method });
  return new Response('Not found', { status: 404 });
}
