"""Second reviewer for the police briefs.

update_police.py reads only incidents. This looks at everything it passes over, such as surveys, events, programs and
scam warnings, and saves the ones residents can use to public/notices.json. Incidents never reach this file or the AI.

  1. A fixed word list drops anything about a case or a person: arrests, suspects, missing people, appeals to identify someone.
  2. Claude Haiku sorts what is left and writes a short summary. The same checks as summarize.py throw out a bad one.
  3. Links come only from the police page itself, never from the AI.
Anything left out is listed in the run's log, so nothing disappears quietly.

Usage: python scripts/review_police.py leftovers.json [notices.json that is live now]
"""
import datetime as D, json, re, sys
from pathlib import Path
from summarize import KEY, PER_RUN, ask, problem, whash
from update_today import NOW
OUT = Path(__file__).resolve().parent.parent / 'public' / 'notices.json'
VERSION = 1
# where each kind goes: 'join' is Get Involved, 'know' is the Safety page
KINDS = dict(survey='join', meeting='join', event='join', volunteer='join', course='join', warning='know', program='know', road='know')
# a case, or a person police are looking for or at. A scam warning is allowed to say "scam", "fraud" or "suspicious".
CASE = re.compile(r"\b(arrest\w*|charged|accused|suspects?|warrant\w*|wanted (?:on|for|by|person|man|woman|male|female)|most wanted|missing (?:person|man|woman|boy|girl|teen|youth|child)|identif(?:y|ying) (?:a |an |the |this |these )?(?:\w+ )?(?:man|men|woman|women|male|female|males|females|person|people|individuals?|suspects?|driver|vehicle)|investigation (?:results|concluded)|homicide|murder|sexual\w*|assault\w*|intimate|domestic|victim(?:'s|s)? (?:was|were)|deceased|died|death|suicid\w*|overdos\w*|traffick\w*|\d+-year-old|last seen)\b", re.I)
KEYS = ['Kind', 'Title', 'One line', 'What it is', 'What to do', 'When', 'Last day']

def closes(s):
    """A last day counts only as a real date, up to a year ahead."""
    try: d = D.date.fromisoformat(s.strip())
    except ValueError: return ''
    return s.strip() if NOW.date() <= d <= NOW.date() + D.timedelta(days=370) else ''

def main(left, live=None):
    try: old = json.loads(Path(live).read_text()); old = old if old.get('v') == VERSION else {}
    except Exception: old = {}
    have = {x['id']: x for x in old.get('items', [])}; no = {}; items = []; n = 0
    for x in json.loads(Path(left).read_text()):
        text = x['head'] + '\n' + x['text']; i = whash(text)
        if CASE.search(text): print('LEFT OUT, about a case or a person:', x['head'][:80]); continue
        if i in have: items.append(have[i]); continue
        if i in old.get('no', {}): no[i] = old['no'][i]; continue
        if not KEY or n >= PER_RUN: print('NOT LOOKED AT YET:', x['head'][:80]); continue
        try:
            n += 1; a = ask('notice', KEYS, text); bad = check(a, text)
            if bad: n += 1; a = ask('notice', KEYS, text, f'\nA first try was thrown out: {bad}. Fix that.'); bad = check(a, text)
        except Exception as e: print('NOT LOOKED AT YET:', x['head'][:80], type(e).__name__); continue
        if bad: no[i] = bad; print('LEFT OUT,', bad + ':', x['head'][:80]); continue
        k = a['Kind'].strip().lower()
        items.append(dict(id=i, k=k, to=KINDS[k], t=a['Title'].strip().rstrip('.'), x=a['One line'].strip(), d=x['d'], until=closes(a['Last day']), u=x['u'],
                          rows=[[r, a[r].strip()] for r in ('What it is', 'What to do', 'When') if a[r].strip()], a=x['links'][:2]))
        print('ADDED to', {'join': 'Get Involved', 'know': 'Safety'}[KINDS[k]] + ':', a['Title'])
    today = NOW.strftime('%Y-%m-%d'); keep = (NOW - D.timedelta(days=45)).strftime('%Y-%m-%d')
    items = [x for x in items if (x['until'] >= today if x['until'] else x['d'] >= keep)]
    OUT.write_text(json.dumps(dict(v=VERSION, items=items, no=no), ensure_ascii=False, separators=(',', ':'))); print(len(items), 'notices,', n, 'AI requests')

def check(a, text):
    if not isinstance(a, dict) or set(a) != set(KEYS) or not all(isinstance(v, str) for v in a.values()): return 'wrong shape'
    if a['Kind'].strip().lower() not in KINDS: return 'not something for residents to use'
    if not a['Title'].strip() or len(a['Title'].split()) > 9: return 'the title is empty or too long'
    if CASE.search(' '.join(a.values())): return 'mentions a case or a person'
    b = {k: a[k] for k in KEYS if k not in ('Kind', 'Last day')}
    return problem('notice', list(b), b, text)
if __name__ == '__main__': main(*sys.argv[1:3])
