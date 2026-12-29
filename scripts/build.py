"""Runs every updater safely, then writes status.json.

  python scripts/build.py KEEP_FOLDER [--all]

KEEP_FOLDER holds the last good copy of each file (the `data` branch). For each one:
  1. put the last good copy in place, 2. run its updater, 3. check the result,
  4. if anything went wrong, put the last good copy back and carry on with the others.
So one site having a bad day never blocks the rest, and never puts a broken or empty file online.
Without --all (a code change, not a timed run), anything refreshed in the last 3 hours is left alone.
"""
import datetime as D, json, os, shutil, subprocess as S, sys, time, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
R = Path(__file__).resolve().parent.parent; PUB = R / 'public'; KEEP = Path(sys.argv[1]); ALL = '--all' in sys.argv; TMP = Path(os.environ.get('BUILD_TMP', '/tmp/build')); TMP.mkdir(exist_ok=True, parents=True)
NOW = D.datetime.now(D.timezone.utc); iso = lambda d: d.strftime('%Y-%m-%dT%H:%M:%SZ'); PY = sys.executable
load = lambda p: json.loads(Path(p).read_text())

def run(*a, limit=240, ok=(0,)):
    p = S.run([str(x) for x in a], cwd=R, capture_output=True, text=True, timeout=limit); out = (p.stdout + p.stderr).strip(); print(out[-3000:])
    if p.returncode not in ok: raise RuntimeError((out.splitlines() or ['no message'])[-1][:200])
    return out if p.returncode else ''
def police():
    run(PY, 'scripts/update_police.py', '--left', TMP / 'left.json')
    d = load(PUB / 'police.json'); assert d['briefs'] and isinstance(d['items'], list), 'no briefs'
    late = (NOW.date() - D.date.fromisoformat(d['briefs'][0]['d'])).days
    return f'Police have not posted a report for {late} days' if late > 5 else ''
def notices():
    if not (TMP / 'left.json').exists(): return 'Waits for the police reports'
    old = TMP / 'old-notices.json'; shutil.copy(PUB / 'notices.json', old) if (PUB / 'notices.json').exists() else old.write_text('{}')
    run(PY, 'scripts/review_police.py', TMP / 'left.json', old); assert isinstance(load(PUB / 'notices.json')['items'], list)
def bus():
    z = TMP / 'bus.zip'
    with urllib.request.urlopen(urllib.request.Request('https://files.mobilitydatabase.org/mdb-1858/latest.zip', headers={'User-Agent': 'YourBelleville/1.0'}), timeout=60) as r: z.write_bytes(r.read())
    shutil.rmtree(TMP / 'bus', ignore_errors=True); shutil.unpack_archive(z, TMP / 'bus')
    run(PY, 'scripts/update_bus.py', TMP / 'bus', PUB / 'near.json', PUB / 'days.json', TMP / 'bus.json')
    d = load(TMP / 'bus.json'); assert d['end'] >= NOW.date().isoformat(), 'the timetable has already ended'
    shutil.move(TMP / 'bus.json', PUB / 'bus.json'); left = (D.date.fromisoformat(d['end']) - NOW.date()).days
    return f'The timetable runs out in {left} days, on {d["end"]}' if left < 21 else ''
def events():
    keep = TMP / 'events-kept.json'; keep.unlink(missing_ok=True)
    try: load(KEEP / 'events-kept.json'); shutil.copy(KEEP / 'events-kept.json', keep)
    except FileNotFoundError: pass
    except ValueError: print('PROBLEM: what each events site gave last time is damaged. Starting again')
    out = run(PY, 'scripts/update_events.py', HAND, keep, PUB / 'events.json', *(['--join'] if JOIN else []), ok=(0, 3))
    n = sum(1 for e in load(PUB / 'events.json')['events'] for w in e['when'] if w[0] >= NOW.date().isoformat()); assert n >= 10, f'only {n} dates'
    shutil.copy(keep, KEEP / 'events-kept.json')
    return 'Last good copy used for ' + out.split('NOTE: ')[-1].splitlines()[0] if 'NOTE: ' in out else ''
def transit():
    """Trains and out-of-town buses. Each company is read on its own, so one that fails keeps its last good times."""
    T = TMP / 'transit'; shutil.rmtree(T, ignore_errors=True)
    for op, u in (('via', 'https://www.viarail.ca/sites/all/files/gtfs/viarail.zip'), ('flix', 'https://gtfs.gis.flix.tech/gtfs_generic_us.zip'), ('quinte', 'https://files.mobilitydatabase.org/tld-4685/latest.zip'),
                  ('rider/east.html', 'https://www.riderexpress.ca/en/public/routes/toronto---ottawa'), ('rider/west.html', 'https://www.riderexpress.ca/en/public/routes/ottowa---toronto'),
                  *((f'mega/{n}.html', f'https://ca.megabus.com/route-guides/belleville-to-{p}-bus') for n, p in (('yorkdale', 'toronto-yorkdale'), ('pearson', 'toronto-airport-yyz'), ('mississauga', 'mississauga')))):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'YourBelleville/1.0 (+https://yourbelleville.ca)'}), timeout=90) as r: b = r.read()
            f = T / op if '.' in op else T / f'{op}.zip'; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b)
            if '.' not in op: shutil.unpack_archive(f, T / op); f.unlink()
        except Exception as x: print('PROBLEM:', op, str(x)[:120])
    t0 = load(PUB / 'transit.json'); made = {k: v['made'] for k, v in t0['parts'].items()}
    for v in t0['parts'].values(): v['made'] = ''          # filled in again only for the companies that could be read just now
    (TMP / 'transit.json').write_text(json.dumps(t0, ensure_ascii=False)); T.mkdir(parents=True, exist_ok=True); run(PY, 'scripts/update_transit.py', T, TMP / 'transit.json')
    t1 = load(TMP / 'transit.json'); d = t1['parts']; day = NOW.astimezone(ZoneInfo('America/Toronto')).date(); N = dict(via='VIA Rail', flix='FlixBus', quinte='Quinte Transit', rider='Rider Express', mega='Megabus')
    old = [N[k] for k in N if not d[k]['made']]; assert len(old) < len(N), 'none of the train and bus timetables could be read'
    for k in d: d[k]['made'] = d[k]['made'] or made[k]
    (PUB / 'transit.json').write_text(json.dumps(t1, ensure_ascii=False, separators=(',', ':'))); ends = [f'{N[k]} on {d[k]["end"]}' for k in N if (D.date.fromisoformat(d[k]['end']) - day).days < 14]
    return '. '.join(x for x in (old and 'Last good times used for ' + ', '.join(old), ends and 'Timetables running out: ' + ', '.join(ends)) if x)
def rec():
    """Skating and swimming times from the City's booking pages."""
    run(PY, 'scripts/update_rec.py', PUB / 'rec.json')
#      file            name                        updater   alert after this many hours without a good update
JOIN = False
ONLY = '--police' in sys.argv     # a new police brief came out: update the police files and keep the last good copy of the rest
JOBS = [('police.json', 'Police reports', police, 50), ('notices.json', 'Police notices', notices, 74), ('bus.json', 'Bus timetable', bus, 170), ('events.json', 'Events', events, 74), ('transit.json', 'Trains and out-of-town buses', transit, 170), ('rec.json', 'Skating and swimming', rec, 74)]

HAND = TMP / 'hand-events.json'; shutil.copy(PUB / 'events.json', HAND)   # the hand-made list, before it is joined with the rest
KEEP.mkdir(exist_ok=True)
try: st = load(KEEP / 'status.json'); st['jobs']
except Exception: st = {'jobs': {}}
for f, name, fn, limit in JOBS:
    o = st['jobs'].get(f, {}); good = KEEP / f
    if good.exists():
        try: load(good); shutil.copy(good, PUB / f)
        except ValueError: print('PROBLEM: the kept copy of', f, 'is damaged. Starting from the one in the project')
    fresh = o.get('good') and not o.get('error') and NOW - D.datetime.fromisoformat(o['good'].replace('Z', '+00:00')) < D.timedelta(hours=3)
    if (o.get('good') and not o.get('error') and f not in ('police.json', 'notices.json')) if ONLY else fresh and not ALL:
        print('==', name, 'is kept' if ONLY else 'is fresh')
        if f == 'events.json': JOIN = True; events()            # the hand-made list may have changed, so join it again
        continue
    print('==', name); before = (PUB / f).read_bytes() if (PUB / f).exists() else None
    for turn in (1, 2):
        try:
            note = fn() or ''; load(PUB / f); shutil.copy(PUB / f, good); st['jobs'][f] = dict(name=name, good=iso(NOW), tried=iso(NOW), error='', note=note, limit=limit); break
        except Exception as x:
            print('PROBLEM:', name, x)
            if before is not None: (PUB / f).write_bytes(before)
            st['jobs'][f] = {**dict(good=''), **o, 'name': name, 'tried': iso(NOW), 'error': str(x)[:200], 'limit': limit}
            if turn == 1 and f == 'bus.json': time.sleep(20)     # one more try. Police and event sites are only asked once a run.
            else: break
try: run(PY, 'scripts/police_photos.py')
except Exception as x: print('PROBLEM: police photos', x)     # the page then asks the police website for them
st['at'] = iso(NOW); (KEEP / 'status.json').write_text(json.dumps(st, ensure_ascii=False, indent=1)); (PUB / 'status.json').write_text(json.dumps(st, ensure_ascii=False, separators=(',', ':')))
print(json.dumps({k: v.get('error') or 'ok' for k, v in st['jobs'].items()}))
