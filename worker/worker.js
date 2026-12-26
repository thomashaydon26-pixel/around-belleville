// Your Belleville live bus relay.
// Reads Belleville Transit's live feed, keeps only Belleville's buses, and hands them to the site as a small file.
// The feed is read at most once every 20 seconds per location, however many people are looking.
import { stats, Stats } from './stats.js';
import { events } from './events.js';
import { poll } from './poll.js';
import { trains } from './trains.js';
export { Stats };
const REPO = 'thomashaydon26-pixel/around-belleville';
const FEED = 'https://metrolinx.tmix.se/gtfs-realtime-belleville/';
const BOX = [44.05, 44.35, -77.65, -77.15];           // the feed also carries other towns
const text = new TextDecoder();

// A small reader for the feed's file format (protocol buffers). It yields [field number, value].
function* fields(b, i = 0, end = b.length) {
  const num = () => { let r = 0, m = 1, c; do { if (i >= end) throw Error('cut short'); c = b[i++]; r += (c & 127) * m; m *= 128; } while (c > 127); return r; };
  while (i < end) {
    const k = num(), f = Math.floor(k / 8), t = k & 7;
    if (t === 0) yield [f, num()];
    else if (t === 2) { const n = num(); if (i + n > end) throw Error('cut short'); yield [f, b.subarray(i, i + n)]; i += n; }
    else if (t === 5) { yield [f, new DataView(b.buffer, b.byteOffset + i, 4).getFloat32(0, true)]; i += 4; }
    else if (t === 1) { yield [f, null]; i += 8; }
    else throw Error('unknown format');
  }
}
// Finds one field without building a list, which keeps the relay inside the free plan's time limit.
function one(b, want) {
  if (!b) return; let i = 0; const end = b.length;
  while (i < end) {
    let k = 0, m = 1, c; do { if (i >= end) throw Error('cut short'); c = b[i++]; k += (c & 127) * m; m *= 128; } while (c > 127);
    const f = Math.floor(k / 8), t = k & 7; let n = 0; m = 1;
    if (t === 0 || t === 2) do { if (i >= end) throw Error('cut short'); c = b[i++]; n += (c & 127) * m; m *= 128; } while (c > 127);
    if (t === 0) { if (f === want) return n; }
    else if (t === 2) { if (f === want) return b.subarray(i, i + n); i += n; }
    else if (t === 5) { if (f === want) return new DataView(b.buffer, b.byteOffset + i, 4).getFloat32(0, true); i += 4; }
    else if (t === 1) i += 8; else throw Error('unknown format');
  }
}
const str = v => v ? text.decode(v) : '';
const trip = b => ({ id: str(one(b, 1)), s: str(one(b, 2)), d: str(one(b, 3)), r: str(one(b, 5)) });

export function vehicles(b) {
  const out = [];
  for (const [f, e] of fields(b)) if (f === 2) {
    const v = one(e, 4), p = v && one(v, 2), tb = v && one(v, 1); if (!p || !tb) continue;
    const la = one(p, 1), lo = one(p, 2); if (la < BOX[0] || la > BOX[1] || lo < BOX[2] || lo > BOX[3]) continue;
    out.push({ ...trip(tb), p: [+la.toFixed(5), +lo.toFixed(5)], t: one(v, 5) || 0, q: one(v, 3) || 0, n: str(one(v, 7)) });
  }
  return out;
}
export function times(b, want) {
  const out = {};
  for (const [f, e] of fields(b)) if (f === 2) {
    const u = one(e, 3), tb = u && one(u, 1); if (!tb) continue;
    const id = str(one(tb, 1)); if (!want.has(id)) continue;
    const L = [];
    for (const [g, s] of fields(u)) if (g === 2) {
      if (one(s, 5)) continue;                          // this stop is skipped, or has no prediction
      const t = one(one(s, 3), 2) || one(one(s, 2), 2); if (t) L.push([one(s, 1) || 0, t]);
    }
    out[id] = L;
  }
  return out;
}
export function notices(b, now) {
  const out = [], tr = x => { for (const [f, v] of x ? fields(x) : []) if (f === 1) return str(one(v, 1)).trim(); return ''; };
  for (const [f, e] of fields(b)) if (f === 2) {
    const a = one(e, 5); if (!a) continue;
    const when = [...fields(a)].filter(x => x[0] === 1).map(x => [one(x[1], 1) || 0, one(x[1], 2) || 9e9]);
    const h = tr(one(a, 10)), d = tr(one(a, 11));
    if (h && d && (!when.length || when.some(w => w[0] <= now && now <= w[1]))) out.push([h, d]);
  }
  return out;
}
export async function build(get = fetch, now = Date.now() / 1000) {
  const load = async n => { const r = await get(FEED + n + '.pb', { headers: { 'user-agent': 'YourBelleville/1.0 (community site)' }, signal: AbortSignal.timeout(8000) }); if (!r.ok) throw Error(n + ' ' + r.status); return new Uint8Array(await r.arrayBuffer()); };
  const [v, t, a] = await Promise.all([load('vehiclepositions'), load('tripupdates').catch(() => null), load('alerts').catch(() => null)]);
  const V = vehicles(v).filter(x => now - x.t < 180), T = t ? times(t, new Set(V.map(x => x.id))) : {};
  return { at: Math.round(now), buses: V.map(({ id, ...x }) => ({ ...x, u: T[id] || [] })), notes: a ? notices(a, now) : [] };
}
const head = { 'content-type': 'application/json; charset=utf-8', 'access-control-allow-origin': '*', 'cache-control': 'public, max-age=15' };
export default {
  async fetch(req, env, ctx) {
    const s = await events(req, env) || await poll(req, env) || await stats(req, env) || await trains(req, ctx); if (s) return s;                    // the visit counter, and live trains
    if (req.method !== 'GET') return new Response('Not allowed', { status: 405 });
    if (new URL(req.url).pathname !== '/buses.json') return new Response('Your Belleville live bus relay', { status: 404 });
    const key = new Request(new URL('/buses.json', req.url)), back = new Request(new URL('/buses-last.json', req.url)), kept = await caches.default.match(key);
    if (kept) return kept;
    try {
      const res = new Response(JSON.stringify(await build()), { headers: { ...head, 'cache-control': 'public, max-age=20' } });
      const spare = new Response(res.clone().body, { headers: { ...head, 'cache-control': 'public, max-age=80' } });
      ctx.waitUntil(Promise.all([caches.default.put(key, res.clone()), caches.default.put(back, spare)])); return res;
    } catch (e) {
      const last = await caches.default.match(back);                                   // a short hiccup: use the last good answer, up to 80 seconds old
      if (last) return new Response(last.body, { headers: head });
      const res = new Response('{"at":0,"buses":[],"notes":[]}', { headers: head });   // the site then shows the timetable
      ctx.waitUntil(caches.default.put(key, res.clone())); return res;
    }
  },
  // Every 5 minutes: starts the City alert check on time. It also starts the health check every 2 hours, and the daily
  // update if it has not run for 26 hours, because GitHub's own timers can be late or skip. Needs a secret named GH_TOKEN.
  async scheduled(ev, env) {
    if (!env.GH_TOKEN) return;
    const start = async w => { const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${w}/dispatches`, { method: 'POST', headers: { authorization: 'Bearer ' + env.GH_TOKEN, accept: 'application/vnd.github+json', 'user-agent': 'your-belleville' }, body: '{"ref":"main"}', signal: AbortSignal.timeout(15000) }); if (!r.ok) throw Error(w + ': GitHub said ' + r.status); };
    const t = new Date(ev.scheduledTime), m = t.getUTCMinutes(), h = t.getUTCHours(), jobs = [start('alerts.yml')];
    if (m === 40 && h % 2 === 1) jobs.push(start('health.yml'));
    if (m === 10 && h % 3 === 0) jobs.push((async () => { let old = 99; try { const s = await (await fetch('https://yourbelleville.ca/status.json?t=' + Date.now(), { signal: AbortSignal.timeout(10000) })).json(); old = (Date.now() - Date.parse(s.at)) / 36e5; } catch { } if (old > 26) await start('daily.yml'); })());
    const bad = (await Promise.allSettled(jobs)).filter(x => x.status === 'rejected'); if (bad.length) throw Error(bad.map(x => x.reason.message).join('; '));
  },
};
