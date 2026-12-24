"""Gives every tab its own page for search engines and shared links: /events/, /buses/ and so on, plus the site map.

Each page is the same site, opened on that tab, with its own title and description. They are made fresh on every
release from public/index.html, so change that file and never these. Run after the data files are ready.
"""
import datetime as D, html, json, re
from pathlib import Path
from zoneinfo import ZoneInfo
P = Path(__file__).resolve().parent.parent / 'public'; SITE = 'https://yourbelleville.ca'; TODAY = D.datetime.now(ZoneInfo('America/Toronto')).date().isoformat()
base = (P / 'index.html').read_text(); pages = json.loads(re.search(r'<script type="application/json" id="pages">(.*?)</script>', base, re.S)[1]); q = html.escape

def swap(s, pat, new):
    s, n = re.subn(pat, lambda m: new, s, count=1, flags=re.S); assert n == 1, pat; return s
def listing():
    """A plain list of what is coming up, for readers and search engines that do not run scripts. No contact details."""
    d = json.loads((P / 'events.json').read_text()); L = []
    for e in d['events']:
        w = next((w for w in e['when'] if w[0] >= TODAY), None)
        if w: L.append((w[0], w[1], e['t'], ', '.join(x for x in d['venues'][e['v']][:3] if x), e['d']))
    day = lambda s: f"{D.date.fromisoformat(s):%A, %B} {int(s[8:])}, {s[:4]}"
    return ''.join(f'<li><h3>{q(t)}</h3><p><time datetime="{a}T{b}">{day(a)}, {b}</time>. {q(v)}. {q(x)}</p></li>' for a, b, t, v, x in sorted(L))
plain = {'events': f'<noscript><div class="w"><h2>Coming up in and around Belleville</h2><ul>{listing()}</ul></div></noscript>'}
for k, (path, _, title, about, h1) in pages.items():
    s = base; u = SITE + path
    if k != 'home':
        s = swap(s, r'<title>.*?</title>', f'<title>{q(title)}</title>'); s = swap(s, r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{u}">')
        s = swap(s, r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{q(about)}">'); s = swap(s, r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{q(title.split(" | ")[0])}">')
        s = swap(s, r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{q(about)}">'); s = swap(s, r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{u}">')
        s = swap(s, r'<h1 id="h">.*?</h1>', f'<h1 id="h">{q(h1)}</h1>'); s = swap(s, r'<footer', plain.get(k, '') + '<footer')
        (P / path.strip('/')).mkdir(exist_ok=True); (P / path.strip('/') / 'index.html').write_text(s)
# the name Google shows above a result
site = json.dumps({'@context': 'https://schema.org', '@type': 'WebSite', 'name': 'Your Belleville', 'url': SITE + '/', 'inLanguage': 'en-CA', 'description': pages['home'][3]}, ensure_ascii=False)
if 'schema.org' not in base: (P / 'index.html').write_text(swap(base, r'</head>', f'<script type="application/ld+json">{site}</script></head>'))
(P / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(f'<url><loc>{SITE}{v[0]}</loc><lastmod>{TODAY}</lastmod></url>\n' for v in pages.values()) + '</urlset>\n')
(P / 'robots.txt').write_text(f'User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n')
# a friendly page for addresses that do not exist
links = ''.join(f'<li><a href="{v[0]}">{n}</a></li>' for v, n in zip(pages.values(), ('My Street', 'Buses', 'Events', 'Politics', 'Safety', 'Help')))
(P / '404.html').write_text(f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>Page Not Found | Your Belleville</title><link rel="icon" href="/favicon.svg">
<style>body{{margin:0;background:#0d5470;color:#fff;font:18px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}main{{max-width:560px;margin:0 auto;padding:48px 20px}}h1{{font-size:32px;line-height:1.15;margin:0 0 12px}}ul{{list-style:none;padding:0;margin:24px 0 0;display:grid;grid-template-columns:1fr 1fr;gap:8px}}a{{display:flex;align-items:center;min-height:48px;padding:0 16px;border:1px solid #ffffff66;border-radius:8px;color:#fff;text-decoration:none;font-weight:600}}a:focus-visible,a:hover{{outline:3px solid #fff;outline-offset:2px}}</style></head>
<body><main><h1>We could not find that page</h1><p>The link may be old, or the address may have a typo. Try one of these.</p><ul>{links}</ul></main></body></html>''')
print('Made', ', '.join(v[0] for v in pages.values()), 'and the site map')
