"""stamp FILE: note when the mailbox was last read.   due FILE: say whether the last update is 12 or more minutes old."""
import datetime as D, json, sys
from pathlib import Path
now = D.datetime.now(D.timezone.utc); p = Path(sys.argv[2])
if sys.argv[1] == 'stamp':
    d = json.loads(p.read_text()) if p.exists() else {'alerts': [], 'held': []}
    d['checked'] = now.strftime('%Y-%m-%dT%H:%M:%SZ'); p.write_text(json.dumps(d, ensure_ascii=False, indent=1))
else:
    try: old = now - D.datetime.fromisoformat(json.loads(p.read_text())['at'].replace('Z', '+00:00'))
    except Exception: old = D.timedelta(days=1)
    print('due=' + ('yes' if old >= D.timedelta(minutes=12) else 'no'))
