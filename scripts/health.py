"""Looks at the live site the way a visitor does, and keeps one GitHub issue up to date while something is wrong.

GitHub emails the owner when the issue opens. It closes by itself when everything is fine again.
Anything that looks wrong is checked a second time a few minutes later, so a short blip stays quiet.
"""
import datetime as D, json, os, re, subprocess as S, sys, time, urllib.request
from zoneinfo import ZoneInfo
SITE = 'https://yourbelleville.ca/'; REPO = os.environ.get('GITHUB_REPOSITORY', 'thomashaydon26-pixel/around-belleville'); RAW = f'https://raw.githubusercontent.com/{REPO}/'; BUS = 'https://your-belleville-buses.ryan-c11.workers.dev/'
TEST = os.environ.get('TEST') == 'true'; OWNER = REPO.split('/')[0]; TITLE = 'Your Belleville needs a look'; NOW = lambda: D.datetime.now(D.timezone.utc)
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u + ('?' if '?' not in u else '&') + f't={int(time.time())}', headers={'User-Agent': 'YourBelleville-health/1.0', 'Cache-Control': 'no-cache'}), timeout=30) as r: return r.read().decode()
hours = lambda s: (NOW() - D.datetime.fromisoformat(s.replace('Z', '+00:00'))).total_seconds() / 3600
def look():
    bad, todo = {}, {}; t = NOW().astimezone(ZoneInfo('America/Toronto')); day = t.date()
    def test(k, f):
        try: m = f()
        except Exception as x: m = f'It did not answer ({type(x).__name__}: {str(x)[:80]})'
        if m: bad[k] = m
    test('The website', lambda: '' if 'Your Belleville' in get(SITE) else 'The page came back wrong')
    def status():
        d = json.loads(get(SITE + 'status.json')); h = hours(d['at'])
        for f, j in d['jobs'].items():
            if not j.get('good') or hours(j['good']) > j['limit']: bad[j['name']] = f"No good update since {j.get('good') or 'it started'}. Visitors see the last good copy. Reason: {j.get('error') or 'none given'}"
            elif j.get('note'): todo[j['name']] = j['note']
        return f'The daily update last ran {h:.0f} hours ago' if h > 30 else ''
    test('Daily update', status)
    test('Emergency alerts', lambda: '' if (h := hours(json.loads(get(RAW + 'alerts/alert.json'))['checked'])) < .75 else f'The mailbox was last read {h:.1f} hours ago')
    test('Weather, roads and news', lambda: '' if (h := hours(json.loads(get(RAW + 'today/today.json'))['at'])) < 2 else f'Last updated {h:.1f} hours ago')
    def parts():
        d = json.loads(get(RAW + 'today/today.json')); old = []
        for k, n in dict(weather='weather', wx='weather warnings', roads='road closures', bus='school buses').items():
            v = d.get(k) or {}; a = v.get('at') or v.get('lastUpdated')
            if not a or hours(a) > 12: old.append(n)
        return 'Could not be read for 12 hours or more: ' + ', '.join(old) + '. The page tells people to check the source' if old else ''
    test('Parts of Today', parts)
    def buses():
        d = json.loads(get(BUS + 'buses.json')); b = json.loads(get(SITE + 'bus.json')); run = day.isoformat() not in b['off'] and 8 <= t.hour < 18
        return 'The live bus feed is not answering. Visitors see the timetable instead' if run and (not d['at'] or not d['buses']) else ''
    test('Live buses', buses)
    def trains():      # only a to-do: the page shows the timetable without it, and the relay can be switched off on purpose in worker/trains.js
        if 8 <= t.hour < 20 and not json.loads(get(BUS + 'trains.json'))['at']: todo['Live trains'] = 'VIA Rail\u2019s live trains are not coming through. Visitors see the timetable instead'
    test('Live trains', trains)
    test('Visitor counter', lambda: '' if 'visitors' in get(BUS + 'stats') else 'The dashboard page came back wrong')
    def ahead():
        E = json.loads(get(SITE + 'events.json'))['events']; auto = ('Belleville Senators', 'Empire Theatre', 'Loyalist College', 'A resident')
        last = max((w[0] for e in E if e.get('src') not in auto for w in e['when']), default='')
        if last < (day + D.timedelta(days=14)).isoformat(): todo['Events added by hand'] = f'They run out on {last}. Library, downtown and Bay of Quinte events need adding'
        n = sum(1 for e in E for w in e['when'] if day.isoformat() <= w[0] <= (day + D.timedelta(days=14)).isoformat())
        return f'Only {n} events in the next two weeks' if n < 6 else ''
    test('Events', ahead)
    def hand():
        for f, k, n, what in (('politics.json', 'checked', 45, 'Politics'), ('help.json', 'checked', 92, 'Help phone numbers and hours')):
            o = (day - D.date.fromisoformat(json.loads(get(SITE + f))[k])).days
            if o > n: todo[what] = f'Last checked by hand {o} days ago'
        e = json.loads(get(SITE + 'days.json')).get('gto', '')
        if e and (D.date.fromisoformat(e) - day).days < 21: todo['Garbage days'] = f'The schedule we have ends {e}'
        if (D.date(2027, 12, 23) - day).days < 30: todo['GitHub key in Cloudflare'] = 'It expires December 23, 2027'
    test('Pages kept by hand', hand)
    def review():
        n = json.loads(get(BUS + 'event/open')).get('waiting', 0)
        if n: todo['Events to review'] = f"{n} event{'s are' if n > 1 else ' is'} waiting for your decision on the visitor dashboard"
    test('Add an Event', review)
    def locked():
        try: r = urllib.request.urlopen(urllib.request.Request('http://yourbelleville.ca/', method='HEAD'), timeout=20); plain = r.url.startswith('http://')
        except Exception: return ''
        if plain: todo['Enforce HTTPS'] = 'GitHub is not yet sending visitors to the https address by itself. Tick Enforce HTTPS under Settings, Pages when GitHub allows it. Until then the page moves them over'
    test('Private connection', locked)
    def release():
        try: r = json.loads(S.run(['gh', 'run', 'list', '-R', REPO, '--workflow', 'daily.yml', '--limit', '1', '--json', 'conclusion,status,url'], capture_output=True, text=True, check=True).stdout or '[]')
        except Exception: return ''
        return f"The latest change or update did not pass its tests, so it is not online. The site still shows the last good version. {r[0]['url']}" if r and r[0]['status'] == 'completed' and r[0]['conclusion'] == 'failure' else ''
    if os.environ.get('GH_TOKEN'): test('Latest release', release)
    if TEST: bad['Alarm test'] = 'This is only a test of the alarm. Nothing is wrong. It will close by itself.'
    return bad, todo
def gh(*a): return S.run(['gh', *a, '-R', REPO], capture_output=True, text=True, check=True).stdout
def main():
    bad, todo = look()
    if bad:
        print('First look:', bad); time.sleep(0 if TEST or '--quick' in sys.argv else 240); again, todo = look(); bad = {k: v for k, v in again.items() if k in bad}
    print('Problems:', json.dumps(bad, indent=1)); print('To do:', json.dumps(todo, indent=1))
    if '--quick' in sys.argv: return
    old = json.loads(gh('issue', 'list', '--state', 'open', '--search', f'"{TITLE}" in:title', '--json', 'number,body,title')); old = next((i for i in old if i['title'] == TITLE), None)
    key = '|'.join(sorted([*bad, *('todo ' + k for k in todo)]))
    if not key:
        if old: gh('issue', 'close', str(old['number']), '--comment', 'Everything is working again.')
        return
    body = f'@{OWNER}\n\n' + ('**Not working right now**\n' + '\n'.join(f'- **{k}:** {v}' for k, v in bad.items()) + '\n\n' if bad else '') + ('**Needs doing soon**\n' + '\n'.join(f'- **{k}:** {v}' for k, v in todo.items()) + '\n\n' if todo else '') + f'Checked {NOW():%Y-%m-%d %H:%M} UTC. This closes by itself when it is fixed.\n\n<!-- {key} -->'
    if not old: gh('issue', 'create', '--title', TITLE, '--body', body)
    else:
        gh('issue', 'edit', str(old['number']), '--body', body); was = set((re.search(r'<!-- (.*?) -->', old['body']) or [0, ''])[1].split('|')); new = set(key.split('|')) - was
        if new: gh('issue', 'comment', str(old['number']), '--body', f'@{OWNER} New: ' + ', '.join(sorted(n.removeprefix('todo ') for n in new)))
main()
