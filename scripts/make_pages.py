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
(P / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nDisallow: /ph/\n\nSitemap: {SITE}/sitemap.xml\n')
# the privacy page: linked from the site and required by both app stores. Keep it true: change it whenever what we collect changes.
CONTACT = 'yourcommunitydashboard@gmail.com'      # an email address people can write to. Also in the page footer and event windows
PRIVACY = [
    ('The short version', ['You do not need an account. We do not sell anything, show ads, or set cookies.', 'Your home address stays on your own phone or computer. It is never sent to us.']),
    ('What stays on your device', ['Your address, saved events and choices are kept only in your browser or app. Press Change address, clear your browser’s data, or delete the app to remove them.', 'In the app, garbage reminders are set on your phone. We cannot see them.']),
    ('What we count', ['We count visits, pages opened and what is tapped, with the kind of device, the website you came from, and any errors. We also count whether an address was added, but never the address itself.', 'We never record which support topic you open.', 'Counts are not linked to your name. Your device remembers the date of your last visit so we can tell new visits from returning ones. Counts are deleted after 400 days.', 'To opt out, press Don’t count my visits at the bottom of any page.']),
    ('If you add an event', ['We ask for your name, email and phone number so someone is responsible for the event. They are stored privately and shown on the site only if you choose that.', 'They are deleted 30 days after the event. Entries you do not confirm are deleted after 2 days, and refused ones after 30 days. We send the confirmation through an email service called Resend.', 'What you write about the event, but not your contact details, may be read by an AI service from Anthropic to help us review it.']),
    ('Other services', ['The site is hosted by GitHub and Cloudflare. Weather comes straight from Environment Canada, road closures from the City of Belleville’s map, and lettering from Google Fonts. Like any website, each of these can see your device’s internet address when it loads.', 'Links to other websites follow those websites’ own privacy rules.']),
    ('Children', ['The site is for everyone and does not knowingly collect details from children.']),
    ('Who runs this', ['Your Belleville is an independent project by a Belleville resident. It is not run by the City of Belleville, the Belleville Police Service or Belleville Transit.'])]
if CONTACT: PRIVACY.append(('Questions, or to have your details removed', [f'Write to <a href="mailto:{CONTACT}">{CONTACT}</a>.']))
(P / 'privacy').mkdir(exist_ok=True)
(P / 'privacy/index.html').write_text('''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Privacy | Your Belleville</title><meta name="description" content="What Your Belleville keeps, what it never collects, and how to opt out."><link rel="canonical" href="https://yourbelleville.ca/privacy/"><link rel="icon" href="/favicon.svg">
<style>:root{color-scheme:light dark;--bg:#fff;--ink:#0f2430;--mute:#53666f;--link:#0d5470}@media(prefers-color-scheme:dark){:root{--bg:#0c1a20;--ink:#eef4f6;--mute:#a9bcc4;--link:#a9d3e2}}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}header{background:#0d5470;color:#fff;padding:max(20px,env(safe-area-inset-top)) 20px 24px}header>*,main{max-width:680px;margin:0 auto}header a{display:inline-flex;align-items:center;min-height:44px;color:#fff;font-weight:600}h1{font-size:30px;line-height:1.15}main{padding:8px 20px 56px}h2{font-size:21px;margin:28px 0 6px}p{margin:0 0 10px}a{color:var(--link)}.m{color:var(--mute);font-size:15px;margin-top:28px}</style></head>
<body><header><a href="/">‹ Your Belleville</a><h1>Privacy</h1></header><main>''' + ''.join(f'<h2>{h}</h2>' + ''.join(f'<p>{x}</p>' for x in ps) for h, ps in PRIVACY) + '<p class="m">Last changed December 24, 2026.</p></main></body></html>')
# a friendly page for addresses that do not exist
links = ''.join(f'<li><a href="{v[0]}">{n}</a></li>' for v, n in zip(pages.values(), ('My Street', 'Buses', 'Events', 'Politics', 'Safety', 'Community Support')))
(P / '404.html').write_text(f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>Page Not Found | Your Belleville</title><link rel="icon" href="/favicon.svg">
<style>body{{margin:0;background:#0d5470;color:#fff;font:18px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}main{{max-width:560px;margin:0 auto;padding:48px 20px}}h1{{font-size:32px;line-height:1.15;margin:0 0 12px}}ul{{list-style:none;padding:0;margin:24px 0 0;display:grid;grid-template-columns:1fr 1fr;gap:8px}}a{{display:flex;align-items:center;min-height:48px;padding:0 16px;border:1px solid #ffffff66;border-radius:8px;color:#fff;text-decoration:none;font-weight:600}}a:focus-visible,a:hover{{outline:3px solid #fff;outline-offset:2px}}</style></head>
<body><main><h1>We could not find that page</h1><p>The link may be old, or the address may have a typo. Try one of these.</p><ul>{links}</ul></main></body></html>''')
print('Made', ', '.join(v[0] for v in pages.values()), 'and the site map')
