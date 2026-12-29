"""Public skating, shinny and family swim times from the City's own booking pages, for the next 5 weeks.
Two pages are read once a day. Spots left are not kept, because they go out of date within minutes.
Usage: python3 scripts/update_rec.py public/rec.json"""
import datetime as D, http.cookiejar, json, re, sys, urllib.parse as P, urllib.request as U
from pathlib import Path
from zoneinfo import ZoneInfo
B = 'https://cityofbelleville.perfectmind.com/25427/'; TODAY = D.datetime.now(ZoneInfo('America/Toronto')).date()
PAGES = {'skate': ('Menu', '79379745-a8a8-4e65-af4c-aac0f837a3ba', '8ddaa2fe-0b96-4afa-b44f-d810fca2b6d7'), 'swim': ('Clients', 'a6edebdf-5044-4505-9a31-24beb71382ee', '030709d6-3b80-444c-b771-b01e811dc25c')}
KIND = (('figure', None), ('public skat', 'public'), ('family skat', 'family'), ('adult skat', 'adult'), ('adult shinny', 'shinny'), ('family shinny', 'fshinny'), ('youth shinny', 'yshinny'), ('senior shinny', 'senior'), ('family swim', 'fswim'), ('public swim', 'pswim'), ('lane swim', 'lane'), ('adult swim', 'aswim'))
def rows(L):
    o, new = set(), set()
    for x in L:
        n = x['EventName']; k = next((k for w, k in KIND if w in n.lower()), '?')
        if k == '?': new.add(n)
        if k in (None, '?'): continue
        d = x['OccurrenceDate']; t = [D.datetime.strptime(x[f], '%I:%M %p').strftime('%H:%M') for f in ('FormattedStartTime', 'FormattedEndTime')]; p = x['PriceRange'] or ''; m = re.findall(r'\d+\.\d\d', p)
        price = 'Free' if re.search('no fee', p, re.I) or (m and float(m[-1]) == 0) else ('Up to $' if len(m) > 1 else '$') + m[-1] if m else ''; age = re.search(r'\((\d\d)\+\)', n)
        assert t[0] < t[1], x; o.add((f'{d[:4]}-{d[4:6]}-{d[6:]}', t[0], t[1], k, price, age[1] if age else ''))
    if new: print('not shown, unknown kind:', sorted(new))
    return sorted(o)
def read(k):
    a, c, w = PAGES[k]; o = U.build_opener(U.HTTPCookieProcessor(http.cookiejar.CookieJar())); o.addheaders = [('User-Agent', 'YourBelleville/1.0 (+https://yourbelleville.ca)')]; U.install_opener(o)
    h = U.urlopen(f'{B}{a}/BookMe4BookingPages/Classes?calendarId={c}&widgetId={w}&embed=False&singleCalendarWidget=true', timeout=45).read().decode(); t = re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', h)[1]
    f = [('calendarId', c), ('widgetId', w), ('page', 0)]
    for i, (n, v, v2, z) in enumerate((('Keyword', '', '', 9), ('Date Range', f'{TODAY}T00:00:00.000Z', f'{TODAY + D.timedelta(35)}T00:00:00.000Z', 6), ('Time Range', '', '', 7), ('Age', 0, 1188, 0))): f += [(f'values[{i}][Name]', n), (f'values[{i}][Value]', v), (f'values[{i}][Value2]', v2), (f'values[{i}][ValueKind]', z)]
    return rows(json.loads(U.urlopen(U.Request(f'{B}{a}/BookMe4BookingPagesV2/ClassesV2', P.urlencode(f + [('__RequestVerificationToken', t)]).encode(), {'X-Requested-With': 'XMLHttpRequest'}), timeout=45).read())['classes'])
if __name__ == '__main__':
    r = {'made': TODAY.isoformat(), **{k: read(k) for k in PAGES}}; assert len(r['skate']) + len(r['swim']) >= 1, 'the City listed nothing at all'
    Path(sys.argv[1]).write_text(json.dumps(r, separators=(',', ':'))); print({k: len(v) for k, v in r.items() if k != 'made'})
