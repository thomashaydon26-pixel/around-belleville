"""The Local Headlines page: every Belleville story from local newsrooms in the last week, sorted into topics.

Only the headline, the newsroom, the time and the link are kept. Names can appear in a headline because the newsroom already published them.
Two newsrooms with the same story become one entry with both links. Topics come from plain word rules, so this part costs nothing.
"""
import datetime as D, re, xml.etree.ElementTree as X
from email.utils import parsedate_to_datetime
import update_today as U
DAYS, MOST = 7, 60
LOCAL = re.compile(r'\b(Belleville|Loyalist College|Quinte Health|Quinte Mall|Quinte Sports)\b', re.I)
OBIT = re.compile(r'\b(obituar\w*|obits?|passed away|loving memory|celebration of life|survived by)\b', re.I)
T = lambda w: re.compile(r'\b(' + w + r')\b', re.I)
TOPICS = [  # the first match wins. The headline is tried first, then the newsroom's short description
    ('Sports', T(r"sens|senators|ahl|hockey|goal|playoffs?|tournament|soccer|baseball|curling|athlet\w+|mcfarlands?|bulls|basketball|volleyball")),
    ('Police and Safety', T(r"charg(?:ed|es)|arrest\w*|polic\w*|opp|siu|murder\w*|homicid\w*|assault\w*|dead|deadly|fatal\w*|death|dies|died|killed|court|guilty|sentenced|trial|stabb\w+|shooting|guns?|weapons?|drugs?|fentanyl|impaired|ride program|robber\w*|thefts?|stolen|shoplifting|frauds?|scams?|crash\w*|collision\w*|injur\w+|missing|fires?|firefighters?|behind the wheel|red nose")),
    ('Roads and Transit', T(r"transit|bus(?:es)?|roads?|streets?|bridge|highway|traffic|detour|lane|water ?main|boil water|hydro|power outage|plow\w*|parking|via rail|trains?|high-speed rail|alto|snow")),
    ('Schools', T(r"school\w*|students?|teachers?|college|hpedsb|education|graduat\w+")),
    ('Health', T(r"hospital\w*|health\w*|doctors?|nurses?|clinic\w*|physicians?|vaccin\w*|blood|hospice|patients?|flu")),
    ('City Hall', T(r"council\w*|mayor|budget|by-?laws?|tax(?:es)?|city of belleville|city hall|mpp?|byelection|election|zoning|heritage|official plan|open and closed|service changes|holiday hours")),
    ('Business', T(r"business\w*|chamber|store|shops?|restaurant\w*|jobs?|hiring|employers?|plant|factory|downtown|economic|casino|retail\w*|housing|development")),
]
ORDER = ['City Hall', 'Police and Safety', 'Roads and Transit', 'Health', 'Schools', 'Business', 'Sports', 'Community']
def topic(t, s='', cats=()):
    if {'Sports', 'Belleville Senators'} & set(cats) and 'News' not in cats: return 'Sports'
    for k, text in enumerate((t, s[:200])):
        for name, r in TOPICS:
            if r.search(text) and not (k and name == 'City Hall'): return name      # the City hosts many things that are not City Hall news
    return 'Community'
def clean(t):
    t = re.sub(r'^(?:UPDATED?|REOPENED|BREAKING)\s*[-–—:]\s*', '', re.sub(r'\s+([,.;:!?])', r'\1', re.sub(r'\s+', ' ', t)).strip(), flags=re.I)
    return re.sub(r'^LOOKING AHEAD\b', 'Looking Ahead', t)
STOP = set('a an the and or of in on at to for from with by is are be has have after over new city belleville quinte local this that as its his her s'.split())
words = lambda t: {w.rstrip('s') for w in re.findall(r'[a-z0-9]+', t.lower().replace('’', "'").replace("'s", '')) if w not in STOP}
def same(a, b):
    """One event in two newsrooms: close in time, and most of the shorter headline's main words are shared."""
    if a['src'][0][0] == b['src'][0][0] or abs((when(a) - when(b)).total_seconds()) > 36 * 3600: return False
    A, B = words(a['t']), words(b['t']); n = len(A & B); return n >= 3 and n / min(len(A), len(B)) >= .6
when = lambda x: D.datetime.fromisoformat(x['at'].replace('Z', '+00:00'))
def feed(url, pages):
    for p in range(1, pages + 1):
        for i in X.fromstring(U.get(url + (f'?paged={p}' if p > 1 else ''))).iter('item'):
            c = [x.text for x in i.findall('category')]
            yield U.txt(i.findtext('title')), i.findtext('link').strip(), parsedate_to_datetime(i.findtext('pubDate')), U.txt(i.findtext('description')), c
def sitemap(url):
    """The Intelligencer's public list of its newest headlines. Only headline, time and link: its articles are never opened, and never sent to an AI."""
    N = '{http://www.google.com/schemas/sitemap-news/0.9}'; M = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
    for i in X.fromstring(U.get(url)).iter(M + 'url'):
        t, at = i.findtext(f'.//{N}title'), i.findtext(f'.//{N}publication_date')
        if t and at: yield U.txt(t), i.findtext(M + 'loc').strip(), D.datetime.fromisoformat(at.replace('Z', '+00:00')), '', ['News']
def found(folder, pages):
    for u, f in (('https://www.intelligencer.ca/news-sitemap.xml', sitemap), ('https://globalnews.ca/tag/belleville/feed/', lambda u: feed(u, 1))):
        try: yield from f(u)
        except Exception as e: print('headlines skipped:', U.urlparse(u).hostname, type(e).__name__)
    for u in ('https://www.quintenews.com/feed/', 'https://www.inquinte.ca/feed/'):
        try: yield from feed(u, pages)
        except Exception as e: print('headlines skipped:', U.urlparse(u).hostname, type(e).__name__)
    if folder:
        for t, u, at, _ in U.google(folder): yield t, u, at, '', []
def read(before=None, folder=None, src=None, now=None):
    now = now or U.NOW; old = [x for x in (before or {}).get('list') or [] if when(x) > now - D.timedelta(days=DAYS)]
    got = list(src if src is not None else found(folder, 1 if old else 4)); out = [dict(x, src=[list(y) for y in x['src']]) for x in old]; have = {y[1] for x in out for y in x['src']}
    for t, u, at, s, cats in sorted(got, key=lambda x: x[2], reverse=True):
        o = U.outlet(u); t = re.sub(r'\s+[-|]\s+[^-|]{3,40}$', '', t) if o and re.search(r'[-|]\s+[^-|]*$', t) and not cats else t
        if not o or u in have or at < now - D.timedelta(days=DAYS) or at > now + D.timedelta(hours=1): continue
        if 'Opinion' in cats or t.upper().startswith(('LOOKING BACK', 'CZECH POINTS', 'WEEKEND SCHEDULE')) or OBIT.search(t) or U.OTHER.search(t + ' ' + s): continue
        if o == 'Quinte News' and not re.search(r'/20\d\d/\d\d/\d\d/', u): continue                       # obituaries
        if '/embed/' in u or not (LOCAL.search(t + ' ' + s) or any('Belleville' in (k or '') for k in cats)): continue           # it must say it is about Belleville
        x = dict(t=clean(t)[:160], at=U.Z(at), c=topic(t, s, cats), src=[[o, u]]); have.add(u); m = next((y for y in out if same(y, x)), None)
        if m: m['src'].append([o, u]) if all(z[0] != o for z in m['src']) else None
        else: out.append(x)
    return dict(at=U.Z(now), list=sorted(out, key=lambda x: x['at'], reverse=True)[:MOST])
if __name__ == '__main__':
    for x in read()['list']: print(x['at'][:10], f"{x['c']:18}", x['t'], '|', ' + '.join(y[0] for y in x['src']))
