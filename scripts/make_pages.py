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
(P / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(f'<url><loc>{SITE}{v[0]}</loc><lastmod>{TODAY}</lastmod></url>\n' for v in [*pages.values(), ['/contact/']]) + '</urlset>\n')
(P / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nDisallow: /ph/\n\nSitemap: {SITE}/sitemap.xml\n')
# the privacy page: linked from the site and required by both app stores. Keep it true: change it whenever what we collect changes.
CONTACT = 'yourcommunitydashboard@gmail.com'      # an email address people can write to. Also in the page footer and event windows
PRIVACY = [
    ('The Short Version', ['You do not need an account. We do not sell anything, show ads, or set cookies.', 'Your home address stays on your own phone or computer. It is never sent to us.', 'If you tap Find the closest to me on the trails map, your location is used on your own device and is not sent to us or saved.']),
    ('What Stays on Your Device', ['Your address, saved events and choices are kept only in your browser or app. Press Change address, clear your browser’s data, or delete the app to remove them.', 'In the app, garbage reminders are set on your phone. We cannot see them.']),
    ('What We Count', ['We count visits, pages opened and what is tapped, with the kind of device, the website you came from, and any errors. We also count whether an address was added, but never the address itself.', 'We never record which support topic you open.', 'Counts are not linked to your name. Your device remembers the date of your last visit so we can tell new visits from returning ones. Counts are deleted after 400 days.', 'To opt out, open any tab, tap Sources and privacy at the bottom, then Don’t count my visits.']),
    ('If You Add an Event', ['We ask for your name, email and phone number so someone is responsible for the event. They are stored privately and shown on the site only if you choose that.', 'They are deleted 30 days after the event. Entries you do not confirm are deleted after 2 days, and refused ones after 30 days. We send the confirmation through an email service called Resend.', 'What you write about the event, but not your contact details, may be read by an AI service from Anthropic to help us review it.']),
    ('Other Services', ['The site is hosted by GitHub and Cloudflare. Weather comes straight from Environment Canada, road closures from the City of Belleville’s map, and lettering from Google Fonts. Like any website, each of these can see your device’s internet address when it loads.', 'Links to other websites follow those websites’ own privacy rules.']),
    ('Children', ['The site is for everyone and does not knowingly collect details from children.']),
    ('Who Runs This', ['Your Belleville is an independent project by a Belleville resident. It is not run by the City of Belleville, the Belleville Police Service, Belleville Transit or any train or bus company.'])]
PRIVACY.append(('If You Vote on a Question', ['We keep only the totals: how many people said yes and how many said no. We do not record how you voted. Your own answers stay in your browser.', 'To stop one connection voting over and over, we keep a scrambled code made from your internet address and the question for 30 days. It does not say how you voted.']))
PRIVACY.append(('If You Write to Us', ['We see your email address and what you write. The bug report also adds your browser and screen size, which you can delete before you send it.']))
if CONTACT: PRIVACY.append(('Questions, or to Have Your Details Removed', [f'Write to <a href="mailto:{CONTACT}">{CONTACT}</a>.']))
(P / 'privacy').mkdir(exist_ok=True)
(P / 'privacy/index.html').write_text('''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Privacy | Your Belleville</title><meta name="description" content="What Your Belleville keeps, what it never collects, and how to opt out."><link rel="canonical" href="https://yourbelleville.ca/privacy/"><link rel="icon" href="/favicon.svg"><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Familjen+Grotesk:wght@400;500;600;700&display=swap">
<style>:root{color-scheme:light dark;--bg:#fff;--ink:#0f2430;--mute:#53666f;--link:#0d5470}@media(prefers-color-scheme:dark){:root{--bg:#0c1a20;--ink:#eef4f6;--mute:#a9bcc4;--link:#a9d3e2}}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 "Familjen Grotesk",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}header{background:#0d5470;color:#fff;padding:max(20px,env(safe-area-inset-top)) 20px 24px}header>*,main{max-width:680px;margin:0 auto}header a svg{height:38px;display:block;margin-left:-5px}header a{display:flex;align-items:center;min-height:44px;color:#fff;font-weight:600}h1{font-size:30px;line-height:1.15}main{padding:8px 20px 56px}h2{font-size:21px;margin:28px 0 6px}p{margin:0 0 10px}a{color:var(--link)}.m{color:var(--mute);font-size:15px;margin-top:28px}</style></head>
<body><header><a class="lg" href="/" aria-label="Your Belleville, home page">@LOGO@</a><h1>Privacy</h1></header><main>''' + ''.join(f'<h2>{h}</h2>' + ''.join(f'<p>{x}</p>' for x in ps) for h, ps in PRIVACY) + '<p class="m">Last changed December 31, 2026.</p></main></body></html>')
# Contact Us: the bug report opens as a ready-to-send email in the person's own email app, so nothing they type is stored by the site.
ABOUT_C = 'Report a problem with Your Belleville, suggest something, or ask a question.'
(P / 'contact').mkdir(exist_ok=True)
(P / 'contact/index.html').write_text('''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Contact Us | Your Belleville</title><meta name="description" content="@ABOUT@"><link rel="canonical" href="https://yourbelleville.ca/contact/"><link rel="icon" href="/favicon.svg"><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Familjen+Grotesk:wght@400;500;600;700&display=swap">
<style>:root{color-scheme:light dark;--bg:#fff;--ink:#0f2430;--mute:#53666f;--link:#0d5470;--line:#8a9aa2;--ok:#e3f0e4}@media(prefers-color-scheme:dark){:root{--bg:#0c1a20;--ink:#eef4f6;--mute:#a9bcc4;--link:#a9d3e2;--line:#6d828c;--ok:#1d3a2a}}*{box-sizing:border-box}[hidden]{display:none!important}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 "Familjen Grotesk",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}header{background:#0d5470;color:#fff;padding:max(20px,env(safe-area-inset-top)) 20px 24px}header>*{max-width:640px;margin:0 auto}main{max-width:680px;margin:0 auto}header a svg{height:38px;display:block;margin-left:-5px}header a{display:flex;align-items:center;min-height:44px;color:#fff;font-weight:600}h1{font-size:30px;line-height:1.15}main{padding:8px 20px 56px}h2{font-size:21px;margin:28px 0 6px}p{margin:0 0 10px}a{color:var(--link)}main a{display:inline-block;padding:9px 0}.m{color:var(--mute);font-size:15px}label{display:block;font-weight:600;margin:16px 0 6px}textarea,select{width:100%;font:inherit;color:inherit;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:11px 12px;min-height:48px}textarea{min-height:120px;resize:vertical;display:block}button{font:inherit;font-weight:600;min-height:48px;padding:0 22px;border-radius:8px;border:1px solid var(--line);background:none;color:inherit;cursor:pointer}.go{background:#b8381f;border-color:#b8381f;color:#fff;margin-top:18px}:focus-visible{outline:3px solid var(--link);outline-offset:2px}#e{color:var(--ink);font-weight:600;margin:8px 0 0}#d{background:var(--ok);border-radius:8px;padding:16px;margin-top:18px}#d p:last-child{margin:10px 0 0}#d a{overflow-wrap:anywhere;padding:0}</style></head>
<body><header><a class="lg" href="/" aria-label="Your Belleville, home page">@LOGO@</a><h1>Contact Us</h1></header><main>
<h2>Report a Bug</h2><p>Something broken or wrong? Tell us and we’ll fix it.</p>
<form id="f" novalidate><label for="w">What went wrong?</label><textarea id="w" maxlength="1000" aria-describedby="e n" placeholder="Example: the bus map is blank"></textarea><p id="e" role="alert"></p>
<label for="p">Where on the site?</label><select id="p"><option>Not sure</option><option>My Street</option><option>Transit</option><option>Events</option><option>Politics</option><option>Safety</option><option>Community Support</option></select>
<button class="go">Write the email</button><p class="m" id="n" style="margin-top:12px">This opens your email app with your report filled in, plus your device type to help us find the problem. Please leave out your home address.</p></form>
<div id="d" role="status" hidden><p><b>Now press Send in your email app.</b></p><p>Did nothing open? Copy your report and email it to <a href="mailto:@MAIL@">@MAIL@</a></p><button id="c" type="button">Copy report</button></div>
<h2>Questions and Ideas</h2><p>Email <a href="mailto:@MAIL@?subject=Your%20Belleville">@MAIL@</a></p>
<h2>City Services</h2><p>Missed garbage or a pothole? We’re not the City. Call them at <a href="tel:613-967-3275">613-967-3275</a></p>
</main><script>{const $=i=>document.getElementById(i),T='@MAIL@';
/* start on the page they came from */
try{const r=new URL(document.referrer);if(r.host===location.host){const i=['','','buses','events','politics','safety','help'].indexOf((r.pathname.split('/')[1]||'-').replace('trains','buses'));if(i>1)$('p').selectedIndex=i}}catch{}
const rep=()=>`What went wrong:\\n${$('w').value.trim()}\\n\\nWhere: ${$('p').value}\\n\\nDevice: ${navigator.userAgent}\\nScreen: ${innerWidth} by ${innerHeight}`;
$('f').onsubmit=e=>{e.preventDefault();if(!$('w').value.trim()){$('e').textContent='Please tell us what went wrong.';$('w').setAttribute('aria-invalid','true');$('w').focus();return}
 $('e').textContent='';$('w').removeAttribute('aria-invalid');$('d').hidden=false;$('c').textContent='Copy report';$('d').scrollIntoView({block:'nearest'});const a=document.createElement('a');a.href='mailto:'+T+'?subject='+encodeURIComponent('Bug report: '+$('p').value)+'&body='+encodeURIComponent(rep());document.body.append(a);a.click();a.remove()};
$('w').oninput=()=>{if($('w').value.trim()){$('e').textContent='';$('w').removeAttribute('aria-invalid')}};
$('c').onclick=async()=>{try{await navigator.clipboard.writeText('To: '+T+'\\n\\n'+rep());$('c').textContent='Copied'}catch{const s=getSelection(),x=document.createElement('textarea');x.value=rep();$('d').append(x);x.select();x.setAttribute('aria-label','Your report');$('c').hidden=true}}}</script></body></html>'''.replace('@MAIL@', CONTACT).replace('@ABOUT@', ABOUT_C))
# a friendly page for addresses that do not exist
links = ''.join(f'<li><a href="{v[0]}">{n}</a></li>' for v, n in zip(pages.values(), ('My Street', 'City Buses', 'Trains and Buses Out of Town', 'Events', 'Politics', 'Safety', 'Community Support', 'City Budget', 'Trails and Bike Paths')))
(P / '404.html').write_text(f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>Page Not Found | Your Belleville</title><link rel="icon" href="/favicon.svg"><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Familjen+Grotesk:wght@400;500;600;700&display=swap">
<style>body{{margin:0;background:#0d5470;color:#fff;font:18px/1.5 "Familjen Grotesk",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}main{{max-width:560px;margin:0 auto;padding:48px 20px}}h1{{font-size:32px;line-height:1.15;margin:0 0 12px}}ul{{list-style:none;padding:0;margin:24px 0 0;display:grid;grid-template-columns:1fr 1fr;gap:8px}}a{{display:flex;align-items:center;min-height:48px;padding:0 16px;border:1px solid #ffffff66;border-radius:8px;color:#fff;text-decoration:none;font-weight:600}}a.lg{{display:inline-block;border:0;padding:0;margin:0 0 28px}}a.lg svg{{height:44px;display:block;margin-left:-6px}}a:focus-visible,a:hover{{outline:3px solid #fff;outline-offset:2px}}</style></head>
<body><main><a class="lg" href="/" aria-label="Your Belleville, home page">@LOGO@</a><h1>We Could Not Find That Page</h1><p>The link may be old, or the address may have a typo. Try one of these.</p><ul>{links}</ul></main></body></html>''')
print('Made', ', '.join(v[0] for v in pages.values()), 'and the site map')
# the site's own logo on the pages that stand alone
LOGO = re.search(r'class="brand"[^>]*>(<svg.*?</svg>)', base, re.S)[1]
for f in ('privacy/index.html', 'contact/index.html', '404.html'): (P / f).write_text((P / f).read_text().replace('@LOGO@', LOGO))
# the Nearby Sites row at the bottom of those pages, from the same list the site uses (NBS in public/index.html). A line starting with // is switched off.
NBS = [json.loads('[' + ','.join(f'"{x}"' for x in m) + ']') for m in re.findall(r"^\['([^']+)','([^']+)','(https://[^']+)','([^']+)'", re.search(r'const NBS=\[\n(.*?)\n\]', base, re.S)[1], re.M)]
assert NBS and all((P / i).exists() for *_, i in NBS), 'a nearby site has no icon'
NCSS = '.nf{border-top:1px solid #ffffff2e;background:#0d5470;color:#fff;padding:24px 20px 32px}.nf nav{max-width:640px;margin:0 auto}.nf h2{font-size:18px;font-weight:600;margin:0 0 10px}.nf div{display:flex;flex-wrap:wrap;gap:8px}.nf a{display:flex;align-items:center;gap:12px;min-height:64px;padding:8px 18px 8px 8px;box-sizing:border-box;border:1px solid #ffffff70;border-radius:12px;color:#fff;text-decoration:none;font-size:15px;line-height:1.25;font-weight:400}.nf a:hover b{text-decoration:underline}.nf a:focus-visible{outline:3px solid #fff;outline-offset:2px}.nf b{display:block;font-size:17px;font-weight:600}.nf img{border-radius:10px;flex:none;box-shadow:0 0 0 1px #ffffff40}@media(max-width:560px){.nf a{width:100%}}'
for f, at in (('privacy/index.html', '/privacy/'), ('contact/index.html', '/contact/'), ('404.html', '/')):
    row = ''.join(f'<a href="{u}{at}"><img src="/{i}" alt="" width="48" height="48"><span><b>{q(n)}</b>{q(w)}</span></a>' for n, w, u, i in NBS)
    t = (P / f).read_text(); assert t.count('</style></head>') == 1 and t.count('</main>') == 1
    (P / f).write_text(t.replace('</style></head>', NCSS + ('.nf nav{max-width:560px}' if f == '404.html' else '') + '</style></head>').replace('</main>', f'</main><footer class="nf"><nav aria-label="Our nearby sites"><h2>Nearby Sites</h2><div>{row}</div></nav></footer>'))
