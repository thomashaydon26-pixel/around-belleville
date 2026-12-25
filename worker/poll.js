// "How would you vote?": counts yes and no for each council question. It costs nothing to run on the free plan.
// Only totals are kept. To stop one connection voting over and over, a scrambled code of the connection and the question is kept
// for 30 days, on its own, with no record of how that person voted.
const SITE = 'https://yourbelleville.ca', EACH = 6;                 // votes per question from one connection: a household shares one
const J = (o, status = 200, h = {}) => new Response(JSON.stringify(o), { status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', ...h } });
const sha = async s => [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)))].slice(0, 12).map(b => b.toString(16).padStart(2, '0')).join('');
export const pInit = sql => { sql.exec('CREATE TABLE IF NOT EXISTS pv(id TEXT PRIMARY KEY,y INTEGER,n INTEGER)'); sql.exec('CREATE TABLE IF NOT EXISTS pw(h TEXT PRIMARY KEY,c INTEGER,t INTEGER)'); };
export const pTidy = sql => sql.exec('DELETE FROM pw WHERE t<?', Math.floor(Date.now() / 864e5) - 30);
export const totals = sql => Object.fromEntries([...sql.exec('SELECT id,y,n FROM pv')].map(r => [r.id, [r.y, r.n]]));
// The questions that exist, read from the site and kept for ten minutes
async function known(me) {
  if (me.pq && Date.now() - me.pqt < 6e5) return me.pq;
  try { const r = await fetch((me.env.SITE_DATA || SITE) + '/polls.json', { signal: AbortSignal.timeout(8000) }); if (!r.ok) throw 0; me.pq = new Set((await r.json()).map(q => q.id)); me.pqt = Date.now(); } catch { }
  return me.pq || new Set();
}
// Runs inside the visit counter's database object
export async function pHandle(me, req, u) {
  const { sql, env } = me; if (u.pathname === '/po/all') return J({ t: totals(sql) });
  let b; try { b = JSON.parse(await req.text()); } catch { return J({ error: 'Something went wrong. Please try again.' }, 400); }
  if (!b || typeof b.id !== 'string' || b.v !== 0 && b.v !== 1) return J({ error: 'Something went wrong. Please try again.' }, 400);
  const Q = await known(me); if (!Q.size) return J({ error: 'Voting is not available right now. Please try again soon.' }, 503); if (!Q.has(b.id)) return J({ error: 'This question is closed.' }, 404);
  const h = await sha((env.STATS_KEY || 'yb') + '|poll|' + b.id + '|' + (req.headers.get('x-from') || '')), c = [...sql.exec('SELECT c FROM pw WHERE h=?', h)][0]?.c || 0;
  if (c >= EACH) return J({ error: 'There have already been several votes on this question from your internet connection.' }, 429);
  sql.exec('INSERT INTO pw VALUES(?,1,?) ON CONFLICT(h) DO UPDATE SET c=c+1', h, Math.floor(Date.now() / 864e5));
  sql.exec('INSERT INTO pv VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET y=y+excluded.y,n=n+excluded.n', b.id, b.v, 1 - b.v);
  return J({ ok: 1, t: totals(sql) });
}
// The public addresses. Returns undefined for anything else.
export async function poll(req, env) {
  const u = new URL(req.url), o = req.headers.get('origin') || ''; if (!env.STATS || !['/poll', '/poll/all'].includes(u.pathname)) return;
  const box = env.STATS.get(env.STATS.idFromName('all'));
  if (u.pathname === '/poll/all') { if (req.method !== 'GET') return new Response('Not allowed', { status: 405 }); const r = await box.fetch('https://x/po/all'); return J(await r.json(), 200, { 'access-control-allow-origin': '*' }); }
  if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: { 'access-control-allow-origin': o, 'access-control-allow-headers': 'content-type', 'access-control-max-age': '86400' } });
  if (req.method !== 'POST' || !/^https?:\/\/(www\.)?yourbelleville\.ca$/.test(o)) return new Response('Not allowed', { status: 403 });
  const b = await req.text(); if (b.length > 200) return J({ error: 'That is too long.' }, 413, { 'access-control-allow-origin': o });
  const r = await box.fetch('https://x/po/vote', { method: 'POST', body: b, headers: { 'x-from': req.headers.get('cf-connecting-ip') || '' } });
  return J(await r.json(), r.status, { 'access-control-allow-origin': o, vary: 'origin' });
}
