"""Builds today.json for the "Today in Belleville" section.

  weather  Environment and Climate Change Canada, public API
  roads    City of Belleville road closure layer (what the City's own closure map shows)
  bus      Tri-Board's public notices page (school days only)
  news     Quinte News and InQuinte public feeds, plus Google Alerts emails when a folder of them is given
Each part is separate: if one source fails, that part is left out and the site says to check the source. Nothing is guessed.
Usage: python update_today.py out.json [folder of .eml files]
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
SKIP = re.compile(r"\b(charg\w+|arrest\w*|polic\w*|opp|rcmp|murder\w*|homicid\w*|manslaughter|assault\w*|death\w*|dead|deadly|fatal\w*|die[sd]?|dying|kill\w*|obituar\w*|funeral\w*|court\w*|guilty|sentenc\w*|trial|inmate|prison\w*|jail\w*|missing|stab\w*|shot|shooting\w*|gun\w*|weapon\w*|drug\w*|fentanyl|overdos\w*|traffick\w*|sex\w*|abuse\w*|violen\w*|impaired|suspect\w*|robber\w*|theft\w*|stolen|thie\w+|fraud\w*|crash\w*|collision\w*|victim\w*|suicid\w*|wanted|warrant\w*|crimestoppers|crime\w*)\b", re.I)
# Google Alerts also picks up copycat and junk sites, so only these outlets are shown.
OUTLET = {'quintenews.com': 'Quinte News', 'inquinte.ca': 'InQuinte', 'intelligencer.ca': 'The Intelligencer', 'countylive.ca': 'County Live', 'belleville.ca': 'City of Belleville', 'globalnews.ca': 'Global News', 'cbc.ca': 'CBC', 'ctvnews.ca': 'CTV News', 'thestar.com': 'Toronto Star', 'theglobeandmail.com': 'The Globe and Mail', 'thewhig.com': 'Kingston Whig-Standard', 'hpedsb.on.ca': 'HPEDSB', 'loyalistcollege.com': 'Loyalist College', 'quintehealth.ca': 'Quinte Health'}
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
            if 'Opinion' in c or t.upper().startswith('LOOKING BACK'): continue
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
        if not o or at < NOW - D.timedelta(days=4) or at > NOW + D.timedelta(hours=1) or SKIP.search(t + ' ' + s[:300]) or OTHER.search(t + ' ' + s) or k in seen: continue
        seen.add(k); out.append(dict(t=t[:160], u=u, o=o, at=Z(at)))
    return out[:5]
if __name__ == '__main__':
    r = {'at': Z(NOW)}
    for n, f in (('weather', weather), ('wx', alerts), ('roads', roads), ('bus', bus), ('news', lambda: news(sys.argv[2] if len(sys.argv) > 2 else None))):
        try: r[n] = f()
        except Exception as e: r[n] = None; print('skipped', n, type(e).__name__, str(e)[:120])
    r['news_miss'] = MISS
    Path(sys.argv[1]).write_text(json.dumps(r, ensure_ascii=False, separators=(',', ':')))
    print({k: (len(v['list']) if isinstance(v, dict) and 'list' in v else v if k in ('news', 'at', 'news_miss') else bool(v)) for k, v in r.items()})
