// Live VIA Rail trains that stop in Belleville. Used with VIA Rail's permission (verbal, December 2026; written confirmation to follow).
// VIA's file is read at most once a minute per location, however many people are looking. To turn this off, set ON to false.
const ON = true, SRC = 'https://tsimobile.viarail.ca/data/allData.json';
const head = { 'content-type': 'application/json; charset=utf-8', 'access-control-allow-origin': '*' };
const time = x => { const t = Date.parse(x); return Number.isFinite(t) ? Math.round(t / 1000) : 0; }, words = (x, n) => typeof x === 'string' ? x.replace(/\s+/g, ' ').trim().slice(0, n) : '';
export function pick(all, now) {
  const out = [];
  for (const [k, v] of Object.entries(all || {})) {
    const b = Array.isArray(v?.times) && v.times.find(x => x?.code === 'BLVL'), n = k.match(/^\d{1,4}/)?.[0]; if (!b || !n || !/^\d{4}-\d\d-\d\d$/.test(v.instance)) continue;
    const s = time(b.departure?.scheduled || b.scheduled), e = time(b.departure?.estimated || b.estimated); if (!s || Math.abs(s - now) > 20 * 3600) continue;
    const fresh = now - time(v.poll) < 600 && v.lat > 42 && v.lat < 47 && v.lng > -83 && v.lng < -71;
    out.push({ n, s, e: Math.abs(e - s) < 12 * 3600 ? e : 0, go: v.departed === true, end: v.arrived === true, p: fresh ? [+v.lat.toFixed(4), +v.lng.toFixed(4)] : null, v: fresh ? Math.round(v.speed) || 0 : 0,
      m: (Array.isArray(v.alerts) ? v.alerts : []).slice(0, 2).map(a => words(a?.description?.en || a?.header?.en, 400)).filter(Boolean) });
  }
  return out;
}
export async function trains(req, ctx, get = fetch) {
  if (new URL(req.url).pathname !== '/trains.json') return;
  if (req.method !== 'GET') return new Response('Not allowed', { status: 405 });
  const none = () => new Response('{"at":0,"trains":[]}', { headers: { ...head, 'cache-control': 'public, max-age=60' } }); if (!ON) return none();
  const key = new Request(new URL('/trains.json', req.url)), back = new Request(new URL('/trains-last.json', req.url)), kept = await caches.default.match(key); if (kept) return kept;
  let res;
  try {
    const r = await get(SRC, { headers: { 'user-agent': 'YourBelleville/1.0 (+https://yourbelleville.ca)' }, signal: AbortSignal.timeout(8000) }); if (!r.ok) throw Error(r.status);
    const now = Date.now() / 1000, at = time(r.headers.get('last-modified')) || Math.round(now); if (now - at > 600) throw Error('old');       // VIA's own file has stopped updating
    res = new Response(JSON.stringify({ at, trains: pick(await r.json(), now) }), { headers: { ...head, 'cache-control': 'public, max-age=60' } });
    ctx.waitUntil(caches.default.put(back, new Response(res.clone().body, { headers: { ...head, 'cache-control': 'public, max-age=240' } })));
  } catch { const last = await caches.default.match(back); res = last ? new Response(last.body, { headers: { ...head, 'cache-control': 'public, max-age=60' } }) : none(); }
  ctx.waitUntil(caches.default.put(key, res.clone())); return res;
}
