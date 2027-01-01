"""The last gate before the site goes online. Any failure here stops the release, and the live site stays as it is."""
import json, re, subprocess as S, sys, tempfile
from pathlib import Path
P = Path(__file__).resolve().parent.parent / 'public'; bad = []
def need(ok, m):
    if not ok: bad.append(m)
J = {}
for f in 'addr ask bus config crime days events help labels map near notices police politics rec budget status streets sum today trails transit walks'.split():
    try: J[f] = json.loads((P / f'{f}.json').read_text())
    except Exception as x: bad.append(f'{f}.json: {x}')
if not bad:
    need(len(J['addr']['a']) > 300, 'too few streets with addresses'); need(len(J['streets']) > 0, 'no street list')
    need(all(e['v'] in J['events']['venues'] and e['when'] and re.fullmatch(r'\d{4}-\d\d-\d\d', e['when'][0][0]) and re.fullmatch(r'\d\d:\d\d', e['when'][0][1]) for e in J['events']['events']), 'an event is missing its place or date')
    KINDS = 'Music & shows|Seasonal & markets|Sports|Kids & family|Art & film|Classes & talks|Clubs & social|Food & drink|Health & outdoors|Community & causes|Pets & animals|Other'.split('|')
    odd = {e['cat'] for e in J['events']['events']} - set(KINDS); need(not odd, f'an event has an unknown kind: {odd}')
    w = (P.parent / 'worker/events.js').read_text(); hh = (P / 'index.html').read_text(); need(all(f"'{k}'" in w and f"'{k}':[" in hh and f'<option>{k.replace("&", "&amp;")}</option>' in hh for k in KINDS), 'the kinds of event do not match between the site, the form and the worker')
    need(all(f"'{k}'" in (P.parent / 'worker/stats.html').read_text() for k in KINDS), 'the kinds of event do not match on the dashboard')
    need(len({e['id'] for e in J['events']['events']}) == len(J['events']['events']), 'two events share an id')
    need(len(J['help']['t']) >= 6 and all(x['s'] for x in J['help']['t']), 'a Help topic is empty'); need(len(J['politics']['council']) >= 9 and J['politics']['votes'], 'council is incomplete')
    need(len(J['bus']['pats']) >= 20 and len(J['bus']['stops']) > 150, 'the bus timetable is incomplete'); need({'alerts', 'today', 'bus'} <= set(J['config']), 'config.json is incomplete')
if not bad:
    K = {'public', 'family', 'adult', 'shinny', 'fshinny', 'yshinny', 'senior', 'fswim', 'pswim', 'lane', 'aswim'}; need(all(re.fullmatch(r'\d{4}-\d\d-\d\d', x[0]) and x[1] < x[2] and x[3] in K for k in ('skate', 'swim') for x in J['rec'][k]), 'a skating or swimming time does not add up')
    C = J['politics'].get('compare'); need(not C or all(abs(sum(v) - 100) < .5 and len(v) == len(C['rows']) == len(C['why']) for v in [C['v']] + [c['v'] for c in C['cities']]), 'the budget comparison does not add up to $100')
    spend = {x[3]: x for x in J['politics']['budget']['spend']}; A = J['budget']['areas']; need(set(A) == set(spend), 'the budget lines and the budget areas do not match')
    for k, ds in A.items():   # every line must add up to its service, and every service to the City's total for the area
        for i, c in ((1, 'a'), (2, 'b')):
            need(abs(sum(d[c] for d in ds) - spend[k][i] * 1000) < 1000, f'the {k} budget does not add up to the City’s total')
            need(all(abs(sum(l[i] for g in d['g'] for l in g.get('e', [])) - sum(l[i] for g in d['g'] for l in g.get('i', [])) - d[c]) < 3000 for d in ds), f'a service under {k} does not add up')
    XB = J['budget']['extra']; XP = J['politics']['budget']['extra']   # water, schools, parking and where the money comes from
    need(all(sum(l[i] for g in d['g'] for l in g[k]  ) == d[c] for x in XB for d in x['d'] for i, c in ((1, 'a'), (2, 'b')) for k in 'ei' for g in [{k: [l for h in d['g'] for l in h.get(k, [])]}] if g[k] for d in [{**d, 'g': [g]}]) and all(abs(sum(d[c] for d in x['d']) - p[j] * 1000) < 1 for x, p in zip(XB, XP) for j, c in ((3, 'a'), (4, 'b'))), 'water, schools, parking or income do not add up')
    need(all(abs(XP[3][3 + i] - sum(y[1 + i] for y in J['politics']['budget']['spend'])) < 2 for i in (0, 1)), 'the money coming in does not match the money going out')
    Q = J['trails']; need(len(Q['L']) > 350 and len(J['walks']) > 1500 and len(Q['P']) > 20 and {q[0] for q in Q['L']} == set(range(5)), 'the trails map is incomplete'); need(all(-77.75 < g[0] / 1e5 < -77 and 43.95 < g[1] / 1e5 < 44.4 for q in Q['L'] + [[0, 0, 0, 0, w[3]] for w in J['walks']] for g in q[4]), 'a trail is drawn outside Belleville')
    X = J['transit']['parts']; need(set(X) == {'via', 'flix', 'quinte', 'rider', 'mega'}, 'a train or bus company is missing')
    need(all(0 <= k < len(p['kinds']) for p in X.values() for k in p['day'].values()) and all(0 <= i < len(p['trips']) and 0 <= m < 1440 for p in X.values() for K in p['kinds'] for i, m in zip(K[::2], K[1::2])), 'a train or bus time does not add up')
    N = J['help']['new']; need(all(k in N['items'] for g in N['guides'] for _, L in g['g'] for k in L), 'a guide points to something missing')
h = (P / 'index.html').read_text(); need(len(h) > 150000 and all(f'id="{i}"' in h for i in ('nh', 'nb', 'ne', 'np', 'ny', 'nz', 'alb')), 'the page is incomplete')
for f in re.findall(r'(?:src|href)="([\w./-]+\.(?:js|css|png|svg|webmanifest))"', h): need((P / f.lstrip('/')).exists(), f'missing file {f}')
PG = json.loads(re.search(r'id="pages">(.*?)</script>', h, re.S)[1]); xml = (P / 'sitemap.xml').read_text() if (P / 'sitemap.xml').exists() else ''
for k, v in PG.items():
    f = P / v[0].strip('/') / 'index.html'; t = f.read_text() if f.exists() else ''; u = f'https://yourbelleville.ca{v[0]}'
    need(f'<link rel="canonical" href="{u}">' in t and f'<loc>{u}</loc>' in xml and 'noindex' not in t.split('</head>')[0], f'the {k} page is not ready for search engines')
need('Disallow' not in ((P / 'robots.txt').read_text() if (P / 'robots.txt').exists() else 'Disallow').replace('Disallow: /ph/\n', ''),   # only the police photos may be kept out of search
     'robots.txt is missing or turns search engines away')
for i, s in enumerate([x for x in re.findall(r'<script>(.*?)</script>', re.sub(r'<style>.*?</style>', '', h, flags=re.S), re.S)] + [(P / 'visits.js').read_text()]):
    with tempfile.NamedTemporaryFile('w', suffix='.js') as t:
        t.write(s); t.flush(); r = S.run(['node', '--check', t.name], capture_output=True, text=True); need(r.returncode == 0, f'script {i} has an error: ' + r.stderr[-300:])
print('\n'.join('STOPPED: ' + b for b in bad) or 'All checks passed'); sys.exit(bool(bad))
