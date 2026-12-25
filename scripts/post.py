"""stamp FILE: note when the mailbox was last read.   due FILE: say whether the last update is 12 or more minutes old.
carry NEW OLD: a part of today.json that could not be read this time keeps its last good copy.
unread FILE: fails if the mailbox was last read an hour or more ago, so one missed look stays quiet."""
import datetime as D, json, sys
from pathlib import Path
now = D.datetime.now(D.timezone.utc); p = Path(sys.argv[2])
def carry(new, old, now):
    """A part that could not be read keeps its last good copy, with the time it was really read. The page hides each part once it is too old."""
    age = lambda t: (now - D.datetime.fromisoformat(t.replace('Z', '+00:00'))).total_seconds() / 3600; kept = []
    for k, v in new.items():
        o = old.get(k)
        try:
            if k != 'news' and v is None and isinstance(o, dict) and age(o.get('at') or o['lastUpdated']) < 72: new[k] = o; kept.append(k)
        except Exception: pass          # an old copy that cannot be read is no use
    miss = new.pop('news_miss', [])     # newsrooms that did not answer: their stories from last time stay, while they are under 4 days old
    try:
        all_ = 'news' in new and new['news'] is None; have = {x['u'] for x in new.get('news') or []}; was = [x for x in old.get('news') or [] if (all_ or x['o'] in miss) and x['u'] not in have and age(x['at']) < 96]
        if was: new['news'] = sorted((new.get('news') or []) + was, key=lambda x: x['at'], reverse=True)[:5]; kept.append('news')
    except Exception: pass
    return kept
if sys.argv[1] == 'carry':
    new = json.loads(p.read_text())
    try: old = json.loads(Path(sys.argv[3]).read_text())
    except Exception: old = {}
    k = carry(new, old, now); p.write_text(json.dumps(new, ensure_ascii=False, separators=(',', ':'))); print('Kept from last time:', ', '.join(k) or 'nothing')
elif sys.argv[1] == 'unread':
    try: h = (now - D.datetime.fromisoformat(json.loads(p.read_text())['checked'].replace('Z', '+00:00'))).total_seconds() / 3600
    except Exception: h = 1e9
    print(f'The mailbox could not be read this time. It was last read {h:.1f} hours ago'); sys.exit(h >= 1)
elif sys.argv[1] == 'stamp':
    d = json.loads(p.read_text()) if p.exists() else {'alerts': [], 'held': []}
    d['checked'] = now.strftime('%Y-%m-%dT%H:%M:%SZ'); p.write_text(json.dumps(d, ensure_ascii=False, indent=1))
else:
    try: old = now - D.datetime.fromisoformat(json.loads(p.read_text())['at'].replace('Z', '+00:00'))
    except Exception: old = D.timedelta(days=1)
    print('due=' + ('yes' if old >= D.timedelta(minutes=12) else 'no'))
