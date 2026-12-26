"""Trains and out-of-town buses that stop in Belleville, in one small file for the site.
Reads each operator's own published timetable (GTFS). A source that fails or looks wrong keeps its last good part.
Usage: update_transit.py folder-with-via-flix-quinte out.json [today]
VIA Rail: Open Government Licence - Canada. Only timetables are used here. Live train positions need VIA's permission."""
import csv, html, json, re, sys, collections as C, datetime as D
from pathlib import Path
from zoneinfo import ZoneInfo
TO = ZoneInfo('America/Toronto'); SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
NOW = D.date.fromisoformat(sys.argv[3]) if len(sys.argv) > 3 else D.datetime.now(TO).date(); DAYS = 75
# where you board in Belleville: stop name in the feed -> our place
HOME = {'via': {'Belleville': 'v'}, 'flix': {'Belleville': 'f'}, 'quinte': {'Loyalist College Terminal': 'l', 'Belleville Transit Terminal': 't'}}
KEEP = {'quinte': ('1', '2', 'CT-1', 'CT-2', 'CT-LN')}
def read(op):
    R = lambda n: list(csv.DictReader(open(SRC / op / f'{n}.txt', encoding='utf-8-sig'))) if (SRC / op / f'{n}.txt').exists() else []
    zone = ZoneInfo(R('agency')[0]['agency_timezone'])          # FlixBus publishes in UTC, so every time goes through its own zone
    S = {s['stop_id']: s['stop_name'].strip().replace('´', '’') for s in R('stops')}; home = {}
    lat = {s['stop_id']: (float(s['stop_lat'] or 0), float(s['stop_lon'] or 0)) for s in R('stops')}
    for i, n in S.items():
        if n in HOME[op] and 44.1 < lat[i][0] < 44.25 and -77.5 < lat[i][1] < -77.3: home[i] = HOME[op][n]
    assert home, 'no Belleville stop'
    T = {t['trip_id']: t for t in R('trips') if op not in KEEP or t['route_id'] in KEEP[op]}; A = C.defaultdict(list)
    for x in R('stop_times'):
        if x['trip_id'] in T: A[x['trip_id']].append(x)
    cal = {c['service_id']: c for c in R('calendar')}; ex = C.defaultdict(dict)
    for c in R('calendar_dates'): ex[c['service_id']][c['date']] = c['exception_type'] == '1'
    def runs(s, d):
        k = d.strftime('%Y%m%d')
        if k in ex[s]: return ex[s][k]
        c = cal.get(s); return bool(c and c['start_date'] <= k <= c['end_date'] and c[d.strftime('%A').lower()] == '1')
    sec = lambda x: sum(int(a) * b for a, b in zip(x.split(':'), (3600, 60, 1))); found = C.defaultdict(set)
    f = (R('feed_info') or [{}])[0].get('feed_end_date', ''); end = f'{f[:4]}-{f[4:6]}-{f[6:]}' if f else ''
    for t, L in A.items():
        L.sort(key=lambda x: int(x['stop_sequence'])); b = next((i for i, x in enumerate(L) if x['stop_id'] in home and x.get('pickup_type') != '1'), None)
        if b is None or b == len(L) - 1: continue
        t0 = sec(L[b]['departure_time']); after = tuple(z for x in L[b + 1:] for z in (S[x['stop_id']], (sec(x['arrival_time']) - t0) // 60)); r = T[t]
        name = r.get('trip_short_name', '') if op == 'via' else ''; o = {'via': 'v', 'flix': 'f'}.get(op) or ('c' if r['route_id'].startswith('CT') else 'q')
        for k in range(-1, DAYS + 1):
            d = NOW + D.timedelta(k)
            if end and d.isoformat() > end or not runs(r['service_id'], d): continue
            # the standard's rule: count from noon minus 12 hours in the feed's own zone, which is right even when the clocks change
            at = (D.datetime.combine(d, D.time(12), zone).astimezone(D.timezone.utc) - D.timedelta(hours=12) + D.timedelta(seconds=t0)).astimezone(TO)
            # Quinte and County Transit finish by 6 pm on Dec 24 and 31 (their holiday page), but their timetable file does not say so
            if op == 'quinte' and (at.month, at.day) in ((12, 24), (12, 31)) and at.hour * 60 + at.minute >= 1075: continue
            if NOW <= at.date() <= NOW + D.timedelta(DAYS - 1): found[at.date().isoformat()].add((o, name, home[L[b]['stop_id']], after, at.hour * 60 + at.minute))
    return found, end
def rider():
    """Rider Express has no timetable file, so this reads the tables on its two Toronto-Ottawa pages."""
    found = C.defaultdict(set); clock = lambda x: D.datetime.strptime(x, '%I:%M %p'); date = lambda x: D.datetime.strptime(x, '%B %d, %Y').date(); end = D.date.min
    for page in ('east', 'west'):
        s = (SRC / 'rider' / f'{page}.html').read_text(errors='replace'); L = [x.strip() for x in html.unescape(re.sub(r'<(script|style).*?</\1>|<[^>]+>', '\n', s, flags=re.S)).split('\n') if x.strip()]
        at = [i - 1 for i, x in enumerate(L) if x == 'Effective From' and L[i - 1] != 'Effective From' and not re.search(r'\d{4}$', L[i - 1])] + [len(L)]; got = 0
        for a, b in zip(at, at[1:]):
            B = L[a:b]
            if 'Belleville' not in B or 'Station' not in B: continue
            h = B.index('Station'); spans = [(date(B[i + 1]), date(B[i + 3])) for i in range(h) if B[i] == 'Effective From']; days = {x.rstrip(',') for x in B[:h]}; daily = 'Everyday Service' in days
            # each stop is its name, one or two times, then its address (which has a postal code)
            stops, i = [], h + 4
            while i + 1 < len(B) and re.match(r'\d\d:\d\d [ap]m$', B[i + 1]):
                T = [x for x in B[i + 1:i + 3] if re.match(r'\d\d:\d\d [ap]m$', x)]; stops.append((B[i], clock(T[0]), clock(T[-1]))); i += 2 + len(T)
            k = [x[0] for x in stops].index('Belleville'); t0 = stops[k][2]; assert k < len(stops) - 1 and all(x[1] <= y[1] for x, y in zip(stops, stops[1:])), 'times out of order'
            after = tuple(z for n, t, _ in stops[k + 1:] for z in ({'Ottawa West': 'Nepean (Woodroffe Ave)', 'Scarborough': 'Scarborough Centre'}.get(n, n), int((t - t0).total_seconds() // 60))); got += 1; end = max(end, spans[-1][1])
            for j in range(DAYS):
                d = NOW + D.timedelta(j)
                if (daily or d.strftime('%A') in days) and any(x <= d <= y for x, y in spans): found[d.isoformat()].add(('r', '', 'm', after, t0.hour * 60 + t0.minute))
        assert got, f'no Belleville times on the {page} page'
    return found, end.isoformat()
# Megabus: its two Belleville route pages give the first and last bus, how many a day, how long they take and which days are on sale.
# With two a day that is the whole timetable. The Mississauga time was read from its bus tracker on Dec 26 2026.
# It also stops in Trenton and Port Hope, but sells no tickets there from Belleville, so those are left out.
MEGA = ('Yorkdale (Toronto)', 135, 'Toronto Pearson Airport', 165, 'Mississauga', 195)
def mega():
    found = C.defaultdict(set); seen = []
    for page, took in (('yorkdale', 135), ('pearson', 165), ('mississauga', 195)):
        t = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<(script|style).*?</\1>|<[^>]+>', ' ', (SRC / 'mega' / f'{page}.html').read_text(errors='replace'), flags=re.S)))
        assert 'Up to 2 services per day' in t, 'no longer two buses a day'
        h = re.search(r'Duration (\d+) hours? (\d+) minutes', t); assert int(h[1]) * 60 + int(h[2]) == took, 'the trip takes a different time now'
        M = tuple((lambda x: x.hour * 60 + x.minute)(D.datetime.strptime(re.search(w + r' bus from Belleville to [^?.]{5,60}? leaves at (\d+:\d\d [AP]M)', t)[1], '%I:%M %p')) for w in ('earliest', 'latest'))
        sale = set(re.findall(r'[A-Z][a-z]{2} ([A-Z][a-z]{2} \d+)(?:st|nd|rd|th) From \$', t)); seen.append((M, sale))
    assert seen[0] == seen[1] == seen[2] and seen[0][0][0] < seen[0][0][1], seen
    M, sale = seen[0]; week = [NOW + D.timedelta(k) for k in range(7)]; off = {d for d in week if f'{d:%b} {d.day}' not in sale}; assert len(off) <= 2, f'only on sale {sale}'
    for k in range(DAYS):
        d = NOW + D.timedelta(k)
        if d not in off:
            for m in M: found[d.isoformat()].add(('m', '', 'm', MEGA, m))
    return found, ''
WANT = {'mega': (2, 2), 'rider': (2, 8), 'via': (8, 45), 'flix': (2, 30), 'quinte': (6, 60)}      # departures expected on a busy day
old = json.loads(OUT.read_text()) if OUT.exists() else {'parts': {}}; parts = {}
for op in [*HOME, 'rider', 'mega']:
    try:
        F, end = {'rider': rider, 'mega': mega}[op]() if op in ('rider', 'mega') else read(op); most = max(map(len, F.values()), default=0); assert WANT[op][0] <= most <= WANT[op][1], f'{most} departures on the busiest day'
        if op == 'via': assert all(330 <= x[4] <= 1435 for v in F.values() for x in v), 'a train at an impossible hour'
        if op == 'flix': assert all(35 <= x[3][x[3].index(n) + 1] <= 75 for v in F.values() for x in v for n in x[3][::2] if n.startswith('Kingston')), 'the Kingston trip takes the wrong time'
        trips, ids, kinds, day = [], {}, {}, {}
        for d in sorted(F):
            k = []
            for o, n, p, a, m in sorted(F[d], key=lambda x: x[4]):
                i = ids.setdefault((o, n, p, a), len(ids)); k += [i, m]
            day[d] = kinds.setdefault(tuple(k), len(kinds))
        parts[op] = {'made': NOW.isoformat(), 'end': min(end or '9', max(F)), 'trips': [[o, n, p, list(a)] for o, n, p, a in ids], 'kinds': [list(k) for k in kinds], 'day': day}
        print(op, 'ok:', most, 'on the busiest day,', len(ids), 'trips, to', parts[op]['end'])
    except Exception as e:
        print(op, 'kept the last good copy:', repr(e)[:160])
        if op in old['parts']: parts[op] = old['parts'][op]
assert parts, 'nothing could be read'
OUT.write_text(json.dumps({'parts': parts}, ensure_ascii=False, separators=(',', ':')))
