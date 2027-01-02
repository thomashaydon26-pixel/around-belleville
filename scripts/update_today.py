"""Builds today.json for the "Today in Belleville" section.

  weather  Environment and Climate Change Canada, public API
  roads    City of Belleville road closure layer (what the City's own closure map shows)
  bus      Tri-Board's public notices page (school days only)
  news     Quinte News and InQuinte public feeds, plus Google Alerts emails when a folder of them is given
  crime    incidents from the same two newsrooms' police stories, for the Safety page (crime_news.py)
Each part is separate: if one source fails, that part is left out and the site says to check the source. Nothing is guessed.
Usage: python update_today.py out.json [folder of .eml files] [the last today.json]
"""
import datetime as D, email, email.policy, html, json, re, sys, urllib.request, xml.etree.ElementTree as X
from email.utils import parseaddr, parsedate_to_datetime
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo
UA = {'User-Agent': 'YourBelleville/1.0 (community site)'}; NOW = D.datetime.now(D.timezone.utc); Z = lambda t: t.astimezone(D.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def get(u, data=None):
    h = dict(UA); h.update({'Content-Type': 'application/json; charset=utf-8'} if data else {})
    return urllib.request.urlopen(urllib.request.Request(u, json.dumps(data).encode() if data else None, h), timeout=25).read().decode('utf8', 'replace')
txt = lambda s: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', html.unescape(s or '')))).strip()

def weather():
    p = json.loads(get('https://api.weather.gc.ca/collections/citypageweather-realtime/items/on-3?f=json'))['properties']
    assert p['name']['en'] == 'Belleville'; return p        # the page reads the same record, live
def alerts():
    d = json.loads(get('https://api.weather.gc.ca/collections/weather-alerts/items?f=json&bbox=-77.40,44.15,-77.37,44.18&limit=50'))
    return dict(at=Z(NOW), list=[f['properties'] for f in d['features'] if 'Belleville' in (f['properties'].get('feature_name_en') or '')])
def roads():
    d = json.loads(get('https://gis.belleville.ca/arcgis/rest/services/BV_GIS/Road_Closures/MapServer/0/query?where=1%3D1&outFields=Closure_Type,Street_Name,From_Street,To_Street,Description,Start_Date,End_Date&returnGeometry=true&outSR=4326&geometryPrecision=5&f=json'))
    # g is the closed stretch as lat, lon, lat, lon... times 100,000, so the page can say how far away it is
    return dict(at=Z(NOW), list=[{**f['attributes'], 'g': [[round(v * 1e5) for x, y in p for v in (y, x)] for p in (f.get('geometry') or {}).get('paths', [])]} for f in d['features']])
def bus():
    q = dict(draw=1, start=0, length=50, order=[dict(column=1, dir='desc')], search=dict(value='', regex=False),
             columns=[dict(data=c, name='', searchable=True, orderable=True, search=dict(value='', regex=False)) for c in ('AppliesTo', 'Message', 'CreateTimeDisplay')], alertCondition=dict(RangeType='0'))
    q['dataTableData'] = dict(draw=1, length=50, start=0, columns=q['columns'], order=q['order'], search=q['search'], SortFieldName='Message')
    d = json.loads(get('https://triboard.mybusplanner.ca/Alerts.aspx/GetGeneralNotices', q))['d']
    rows = d['data']; assert len(rows) == d['recordsTotal'] or len(rows) == 50
    return dict(at=Z(NOW), list=[dict(when=txt(str(r.get('AppliesTo'))), text=txt(str(r.get('Message')))[:400]) for r in rows])

# Headlines often name people in crime, court and death stories, so those stories are left out.
SKIP = re.compile(r"\b(charg\w+|arrest\w*|polic\w*|opp|rcmp|murder\w*|homicid\w*|manslaughter|assault\w*|death\w*|dead|deadly|fatal\w*|die[sd]?|dying|kill\w*|obituar\w*|obits?|passed away|passing of|loving memory|celebration of life|survived by|funeral\w*|court\w*|guilty|sentenc\w*|trial|inmate|prison\w*|jail\w*|missing|stab\w*|shot|shooting\w*|gun\w*|weapon\w*|drug\w*|fentanyl|overdos\w*|traffick\w*|sex\w*|abuse\w*|violen\w*|impaired|suspect\w*|robber\w*|theft\w*|stolen|thie\w+|fraud\w*|crash\w*|collision\w*|victim\w*|suicid\w*|wanted|warrant\w*|crimestoppers|crime\w*)\b", re.I)
# Google Alerts also picks up copycat and junk sites, so only these outlets are shown.
OUTLET = {'quintenews.com': 'Quinte News', 'inquinte.ca': 'InQuinte', 'intelligencer.ca': 'The Intelligencer', 'countylive.ca': 'County Live', 'belleville.ca': 'City of Belleville', 'globalnews.ca': 'Global News', 'cbc.ca': 'CBC', 'ctvnews.ca': 'CTV News', 'thestar.com': 'Toronto Star', 'theglobeandmail.com': 'The Globe and Mail', 'thewhig.com': 'Kingston Whig-Standard', 'hpedsb.on.ca': 'HPEDSB', 'loyalistcollege.com': 'Loyalist College', 'quintehealth.ca': 'Quinte Health'}
FAR = {'Global News', 'CBC', 'CTV News', 'Toronto Star', 'The Globe and Mail', 'Kingston Whig-Standard'}
def outlet(u):
    h = (urlparse(u).hostname or '').lower().removeprefix('www.')
    return next((n for k, n in OUTLET.items() if h == k or h.endswith('.' + k)), None) if u.startswith('https://') else None
OTHER = re.compile(r'\bBelleville,? (Ill\w*|IL|N\.?J|New Jersey|Mich\w*|MI|Wis\w*|WI|Kan\w*|KS|Penn\w*|PA|Texas|TX)\b|\bBelleville (Street|St)\b|Cobourg|Kingston Police')
MISS = []       # newsrooms that did not answer this time
def feeds():
    for u, need in (('https://www.quintenews.com/feed/', False), ('https://www.inquinte.ca/feed/', True)):
        try:
            items = list(X.fromstring(get(u)).iter('item')); assert items, 'no stories'
        except Exception as e: print('news feed skipped:', urlparse(u).hostname, type(e).__name__); MISS.append(outlet(u)); continue
        for i in items:
            t, s = txt(i.findtext('title')), txt(i.findtext('description')); c = [x.text for x in i.findall('category')]
            if 'Opinion' in c or t.upper().startswith(('LOOKING BACK', 'WEEKEND SCHEDULE')): continue
            if 'Belleville' in t + ' ' + s or 'Belleville' in c: yield t, i.findtext('link').strip(), parsedate_to_datetime(i.findtext('pubDate')), s
def google(folder):
    for p in sorted(Path(folder).glob('*.eml')):
        m = email.message_from_bytes(p.read_bytes(), policy=email.policy.default)
        if parseaddr(str(m['From'] or ''))[1].lower() != 'googlealerts-noreply@google.com': continue
        a = re.sub(r'\s+', ' ', str((m.get_all('Authentication-Results') or [''])[0])).lower()
        if not a.startswith('mx.google.com;') or not re.search(r'dmarc=pass\b[^;]*header\.from=google\.com\b', a): continue   # must really be Google
        b = m.get_body(preferencelist=('html',)); when = parsedate_to_datetime(str(m['Date']))
        for u, t in re.findall(r'(?is)<a[^>]+href="(https://www\.google\.com/url\?[^"]+)"[^>]*>(.*?)</a>', b.get_content() if b else ''):
            u = (parse_qs(urlparse(html.unescape(u)).query).get('url') or [''])[0]; t = txt(t)
            if len(t) > 18 and 'google.' not in (urlparse(u).hostname or ''): yield t, u, when, 'Belleville'
def news(folder=None):
    out, seen = [], set()
    for t, u, at, s in sorted([*feeds(), *(google(folder) if folder else [])], key=lambda x: x[2], reverse=True):
        o = outlet(u); t = re.sub(r'\s+[-|]\s+[^-|]{3,40}$', '', t) if o and re.search(r'[-|]\s+[^-|]*\b' + re.escape(o.split()[-1]) + r'\s*$', t, re.I) else t; k = re.sub(r'\W', '', t.lower())[:60]
        if o == 'Quinte News' and not re.search(r'/20\d\d/\d\d/\d\d/', u): continue     # its obituaries have no date in the address. Its news stories always do
        if '/embed/' in u or (o in FAR and not re.search(r'Belleville|Quinte|Loyalist', t)): continue     # big outlets turn up for stories that only mention the name
        if not o or at < NOW - D.timedelta(days=4) or at > NOW + D.timedelta(hours=1) or SKIP.search(t + ' ' + s[:300]) or OTHER.search(t + ' ' + s) or k in seen: continue
        seen.add(k); out.append(dict(t=t[:160], u=u, o=o, at=Z(at)))
    return out[:5]
def last(f, k='crime'):
    try: return json.loads(Path(f).read_text()).get(k)
    except Exception: return None
MON = {m: i + 1 for i, m in enumerate('january february march april may june july august september october november december'.split())}; TODAY = NOW.astimezone(ZoneInfo('America/Toronto')).date(); QM = {m[:3]: i for m, i in MON.items()}
CITY = 'https://www.belleville.ca'
def city_posts(page):
    """[(date, title, address)] from the City's news list, newest first."""
    P = [(D.date(int(m[5]), QM[m[3].lower()], int(m[4])), txt(m[2]), CITY + m[1]) for m in re.finditer(r'<a[^>]+href="(/news/posts/[^"]+)"[^>]*>(.*?)</a>.{0,900}?\b([A-Z][a-z]{2})[a-z]*\.? (\d{2}), (20\d\d)', page, re.S) if m[3].lower() in QM and txt(m[2])]
    assert len(P) >= 5, 'the City sent almost no news'; return P       # an empty answer is never read as "nothing is wrong"
BOIL = re.compile(r'boil.?water|do not (?:drink|use|consume)|drinking water (?:advisory|warning)|water (?:quality )?advisory', re.I); PIPE = re.compile(r'water ?main|water (?:service|shut|outage|interruption|disruption|pressure)|hydrant flushing', re.I)
DONE = re.compile(r'\b(?:lifted|rescinded|has been repaired|have been repaired|repairs? (?:is|are|have been|has been) complete\w*|lanes have reopened|is now over|water (?:service )?has been restored)\b', re.I)
def body(u): return txt(re.sub(r'(?s)<(script|style).*?</\1>', ' ', (re.search(r'(?s)<main.*?</main>', p := get(u)) or [p])[0])).split('Subscribe Back to News')[0]
def water(posts=None, read=body, today=None):
    """Boil-water notices stay up until the City says they are lifted. A repair shows for 3 days, or until the City says it is done."""
    today = today or TODAY; boil, work = [], []
    if posts is None: posts = city_posts(get(CITY + '/news/')) + city_posts(get(CITY + '/news/?page=2'))
    lifted = min(((today - d).days for d, t, _ in posts if BOIL.search(t) and DONE.search(t)), default=None)
    for d, t, u in posts:
        k = 'boil' if BOIL.search(t) else 'work' if PIPE.search(t) and not re.search(r'bill|rate|rebate|forgiveness|leak adjust|consultation|project', t, re.I) else ''; old = (today - d).days
        if not k or DONE.search(t) or re.search(r'beach|swim', t, re.I) or not 0 <= old <= (60 if k == 'boil' else 3) or (k == 'boil' and lifted is not None and lifted <= old): continue
        if DONE.search(read(u)[:700]): continue
        (boil if k == 'boil' else work).append(dict(t=t[:120], d=d.isoformat(), u=u, k='drink' if re.search('do not', t, re.I) else k))
    return dict(at=Z(NOW), boil=boil, work=work)
def burning(page):
    """'ok', 'partial' or 'no' only when the City's page says so plainly. Anything else is '', and the site tells people to check."""
    m = re.search(r'Burn Ban Status:?\s*(.{5,200}?)(?:\.|Residents must)', txt(re.sub(r'(?s)<(script|style).*?</\1>', ' ', page))); assert m, 'the burn ban line is missing'; s = m[1]       # no line at all: keep the last good copy. A line we cannot understand: say so
    if re.search(r'\bno (?:partial |total )?(?:burn|fire) bans?\b|not (?:currently )?(?:a|any) (?:burn|fire) ban', s, re.I): return 'ok'
    return 'partial' if re.search(r'\bpartial\b', s, re.I) else 'no' if re.search(r'\btotal\b|\bburn ban (?:is )?(?:currently )?in effect', s, re.I) else ''
def burn(): return dict(at=Z(NOW), k=burning(get(CITY + '/council-and-administration/applications-licences-and-permits/burn-permits/')))
QC = 'https://www.quinteconservation.ca'; OFF = re.compile(r'\b(?:remov\w+|end(?:s|ed)|lift\w*|cancel\w*|terminat\w*|returned? to normal|normal (?:water )?condition)', re.I)
def qc_posts(page):
    o = []
    for b in re.split(r'class="gs-feed-list-item\b', page)[1:]:
        a = re.search(r'(?s)<a href="(/news/posts/[^"]+)"[^>]*class="gs-feed-list-title[^>]*>(.*?)</a>', b); d = re.search(r'gs-feed-list-date">\s*([A-Z][a-z]{2})\w* (\d+), (20\d\d)', b)
        if a and d: o.append((D.date(int(d[3]), QM[d[1].lower()], int(d[2])), txt(a[2]), QC + a[1]))
    assert o, 'no notices found'; return sorted(o, reverse=True)
def flood(posts, read, today):
    """The newest notice decides, until the date it gives, or for 14 days."""
    d, t, u = posts[0]
    if OFF.search(t) and not re.search('reduced to', t, re.I) or (today - d).days > 45: return None
    t = re.split('reduced to', t, flags=re.I)[-1]; k = next((k for r_, k in (('flood warning', 'warning'), ('flood watch', 'watch'), ('flood outlook', 'outlook'), ('shoreline|storm surge|high water', 'shore'), ('water safety|conditions? statement', 'safety')) if re.search(r_, t, re.I)), '')
    if not k: return None
    m = re.search(r'in effect until[^.]{0,60}?(%s) (\d{1,2})' % '|'.join(x.title() for x in MON), read(u)); e = d + D.timedelta(days=14)
    if m:
        e = D.date(d.year, MON[m[1].lower()], int(m[2])); e = e if e >= d else e.replace(year=d.year + 1)
    return dict(k=k, d=d.isoformat(), until=e.isoformat(), u=u) if e >= today else None
def low(posts, today):
    d, t, u = posts[0]; m = re.search(r'level\s*(\d)', t, re.I); l = int(m[1]) if m and not re.search(r'normal|ends?\b|lifted', t, re.I) else 0
    return dict(l=l, d=d.isoformat(), u=u) if l in (1, 2, 3) and (today - d).days <= 120 else None
def river():
    F = [flood(qc_posts(get(f'{QC}/news/{x}/')), body, TODAY) for x in ('flooding-alerts-moira-river-stoco-lake-south', 'flooding-alerts-bay-of-quinte-and-lake-ontario')]; rank = ('warning', 'watch', 'shore', 'outlook', 'safety')
    return dict(at=Z(NOW), flood=min(filter(None, F), key=lambda x: rank.index(x['k']), default=None), low=low(qc_posts(get(QC + '/news/low-water-alerts-moira-river-lower/')), TODAY))
if __name__ == '__main__':
    r = {'at': Z(NOW)}
    for n, f in (('weather', weather), ('wx', alerts), ('roads', roads), ('bus', bus), ('water', water), ('burn', burn), ('river', river), ('crime', lambda: __import__('crime_news').read(last(sys.argv[3]) if len(sys.argv) > 3 else None)), ('news', lambda: news(sys.argv[2] if len(sys.argv) > 2 else None)), ('heads', lambda: __import__('headlines').read(last(sys.argv[3], 'heads') if len(sys.argv) > 3 else None, sys.argv[2] if len(sys.argv) > 2 else None))):
        try: r[n] = f()
        except Exception as e: r[n] = None; print('skipped', n, type(e).__name__, str(e)[:120])
    r['news_miss'] = MISS
    Path(sys.argv[1]).write_text(json.dumps(r, ensure_ascii=False, separators=(',', ':')))
    print({k: (len(v['list']) if isinstance(v, dict) and 'list' in v else v if k in ('news', 'at', 'news_miss') else bool(v)) for k, v in r.items()})
