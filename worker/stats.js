// Your Belleville visit counter. It keeps one short row per visit and nothing that says who the visitor is:
// no name, address, IP address, cookie or lasting ID. The owner reads it at /stats with a password (secret STATS_KEY).
import page from './stats-page.js';
const SITE = /^https?:\/\/(www\.)?yourbelleville\.ca$/;
export const PAGES = ['My Street', 'Buses', 'Events', 'Politics', 'Safety', 'Help'];
const clean = (s, n) => String(s ?? '').replace(/[\u0000-\u001f<>]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, n);
const int = (x, hi) => Math.max(0, Math.min(hi, Math.floor(+x) || 0));

// Turns what the site sent into a row, or null if it does not look right.
export function row(b, now = Date.now()) {
  if (!b || typeof b !== 'object' || !/^[a-z0-9]{10,24}$/.test(b.i || '')) return null;
  const t = +b.t; if (!(t > now - 864e5 && t < now + 3e5)) return null;
  const p = {}, a = {};
  for (const k of PAGES) { const v = int(b.p?.[k], 36000); if (k in (b.p || {})) p[k] = v; }
  for (const [k, v] of Object.entries(b.a || {}).slice(0, 60)) { const c = clean(k, 110); if (c) a[c] = int(v, 500); }
  if (!Object.keys(p).length) return null;
  return [Math.floor(t / 36e5), b.i, Math.floor(t / 1000), Math.floor(now / 1000), int(b.n, 2), clean(b.s, 40) || 'Unknown', clean(b.g, 24), ['Phone', 'Tablet', 'Computer'].includes(b.d) ? b.d : 'Computer', int(b.v, 36000), JSON.stringify(p), JSON.stringify(a)];
}
const same = async (a, b) => { const h = async s => new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s))), [x, y] = [await h(a), await h(b)]; let d = 0; for (let i = 0; i < 32; i++) d |= x[i] ^ y[i]; return !d; };
const J = (o, status = 200, h = {}) => new Response(JSON.stringify(o), { status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', ...h } });

export class Stats {
  constructor(state, env) {
    this.sql = state.storage.sql; this.env = env; this.day = 0; this.writes = 0; this.miss = new Map();
    this.sql.exec('CREATE TABLE IF NOT EXISTS v(h INTEGER,i TEXT,t0 INTEGER,t1 INTEGER,n INTEGER,s TEXT,g TEXT,d TEXT,sec INTEGER,p TEXT,a TEXT,PRIMARY KEY(h,i)) WITHOUT ROWID');
  }
  async fetch(req) {
    const u = new URL(req.url), now = Date.now(), d = Math.floor(now / 864e5);
    if (d !== this.day) { this.day = d; this.writes = 0; this.miss.clear(); this.sql.exec('DELETE FROM v WHERE h<?', Math.floor(now / 36e5) - 400 * 24); }
    if (u.pathname === '/hit') {
      if (++this.writes > 60000) return J({ ok: 0 }, 429);            // stays inside the free plan
      let r; try { r = row(JSON.parse(await req.text()), now); } catch { }
      if (!r) return J({ ok: 0 }, 400);
      this.sql.exec('INSERT INTO v VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(h,i) DO UPDATE SET t1=excluded.t1,sec=MAX(sec,excluded.sec),p=excluded.p,a=excluded.a WHERE excluded.sec>=sec', ...r);
      return J({ ok: 1 });
    }
    // the dashboard's data, after the password check. Ten wrong tries from one place pause that place until tomorrow or a restart.
    const ip = req.headers.get('x-from') || '';
    if ((this.miss.get(ip) || 0) >= 10) return J({ wait: 1 }, 429);
    if (req.headers.get('x-right') !== '1') { if (req.headers.get('x-right') === '-') return J({ wrong: 1 }, 401); if (this.miss.size < 5000) this.miss.set(ip, (this.miss.get(ip) || 0) + 1); return J({ wrong: 1 }, 401); }
    this.miss.delete(ip);
    const days = Math.max(1, Math.min(400, +u.searchParams.get('days') || 7));
    const rows = [...this.sql.exec('SELECT t0,t1,n,s,g,d,sec,p,a FROM v WHERE h>=? ORDER BY h DESC LIMIT 40000', Math.floor(now / 36e5) - days * 24).raw()];
    return J({ now: Math.floor(now / 1000), rows, full: rows.length === 40000 });
  }
}
// How fresh each source is, for the dashboard. Each answer is kept for a minute.
async function health() {
  const raw = 'https://raw.githubusercontent.com/thomashaydon26-pixel/around-belleville/', one = async u => { try { const r = await fetch(u, { cf: { cacheTtl: 60, cacheEverything: true }, signal: AbortSignal.timeout(6000) }); return r.ok ? await r.json() : null; } catch { return null; } };
  const [s, a, t] = await Promise.all([one('https://yourbelleville.ca/status.json'), one(raw + 'alerts/alert.json'), one(raw + 'today/today.json')]), out = [];
  out.push(['Emergency alerts', a?.checked || '', 0.75, '']); out.push(['Weather, roads and news', t?.at || '', 2, '']);
  for (const j of Object.values(s?.jobs || {})) out.push([j.name, j.good || '', j.limit, j.error || j.note || '']);
  if (!s) out.push(['Daily update', '', 30, 'It did not answer']);
  return out;
}
// Handles the visit-counter addresses. Returns undefined for anything else.
export async function stats(req, env) {
  const u = new URL(req.url), o = req.headers.get('origin') || '';
  if (!['/hit', '/stats', '/stats/data'].includes(u.pathname) || !env.STATS) return;
  const box = () => env.STATS.get(env.STATS.idFromName('all'));
  if (u.pathname === '/hit') {
    if (req.method !== 'POST' || !SITE.test(o)) return new Response('Not allowed', { status: 403 });
    const b = await req.text(); if (b.length > 8000) return new Response('Too long', { status: 413 });
    const r = await box().fetch('https://x/hit', { method: 'POST', body: b });
    return new Response(null, { status: r.ok ? 204 : r.status, headers: { 'access-control-allow-origin': o, vary: 'origin' } });
  }
  if (req.method !== 'GET') return new Response('Not allowed', { status: 405 });
  if (u.pathname === '/stats/data') {
    const key = (env.STATS_KEY || '').trim(), got = (req.headers.get('authorization') || '').replace(/^Bearer /, '').trim();
    if (key.length < 10) return J({ setup: key ? 'short' : 'none' }, 503);
    const r = await box().fetch('https://x/data' + u.search, { headers: { 'x-right': !got ? '-' : await same(got, key) ? '1' : '0', 'x-from': req.headers.get('cf-connecting-ip') || '' } });
    return r.ok ? J({ ...await r.json(), health: await health() }) : r;
  }
  return new Response(page, { headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store', 'x-robots-tag': 'noindex', 'x-frame-options': 'DENY', 'referrer-policy': 'no-referrer', 'x-content-type-options': 'nosniff', 'content-security-policy': "default-src 'none';style-src 'unsafe-inline';script-src 'unsafe-inline';connect-src 'self';img-src data:;frame-ancestors 'none';base-uri 'none';form-action 'none'" } });
}
