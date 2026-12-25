"""Rules for police requests for help: what gets on the Safety page and what never does."""
import datetime as D, json, subprocess, sys, tempfile
from pathlib import Path
from zoneinfo import ZoneInfo
R = Path(__file__).resolve().parent.parent; T = D.datetime.now(ZoneInfo('America/Toronto')).date(); bad = 0
def day(n): d = T - D.timedelta(days=n); return d.strftime('%B ') + str(d.day) + d.strftime(', %Y')
def run(posts):
    X = '<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>' + ''.join(f'<item><title>{day(n)}</title><link>https://www.bellevilleps.ca/p{n}/</link><content:encoded><![CDATA[<h2>Between</h2><p>Belleville Police responded to 60 calls for service from 5:00 a.m. on {day(n+1)}, to 5:00 a.m. on {day(n)}.</p>' + ''.join(f'<h2>{h}</h2><p>{b}</p>' for h, b in S) + ']]></content:encoded></item>' for n, S in posts) + '</channel></rss>'
    O = R / 'public/police.json'; old = O.read_bytes() if O.exists() else None
    with tempfile.NamedTemporaryFile('w', suffix='.xml') as f:
        f.write(X); f.flush(); p = subprocess.run([sys.executable, str(R / 'scripts/update_police.py'), f.name], capture_output=True, text=True)
    try: return json.loads(O.read_text())['help'] if p.returncode == 0 else p.stderr
    finally: O.write_bytes(old) if old else O.unlink(missing_ok=True)
def ck(n, ok, got=''):
    global bad; bad += not ok; print(('  ok    ' if ok else '  FAIL  ') + n + ('' if ok else f'   -> {got}'))
CALL = 'Anyone with information is asked to contact police at 613-966-0882 x4221 or officer@bellevilleps.ca.'
h = run([(2, [('Ongoing Investigation', f'On {day(2)}, at 4:00 a.m., two people smashed the windows of a home. Anyone near Deacon Place with footage from 3:00 a.m. to 4:00 a.m. is asked to contact officer@bellevilleps.ca.')])])
ck('a request for video is listed, with its place and contact', len(h) == 1 and h[0]['w'] == 'Deacon Place' and 'video' in h[0]['n'] and h[0]['e'] == 'officer@bellevilleps.ca', h)
h = run([(2, [('Police Seek Help Identifying Man', f'On {day(3)}, a man took a bike. Jordan Example, 34, is wanted. {CALL} <img src="https://www.bellevilleps.ca/wp-content/uploads/a.png"><img src="https://other.example/x.png">')])])
ck('what police share is kept: name, photo and extension', 'Jordan Example' in h[0]['x'] and h[0]['g'] == ['https://www.bellevilleps.ca/wp-content/uploads/a.png'] and h[0]['c'] == ['613-966-0882', '4221'], h)
ck('someone already arrested or charged is not listed', run([(2, [('Theft', f'Sam Example was arrested and charged with theft. {CALL}')])]) == [])
ck('a scam warning, a survey or a job ad is not a case', run([(2, [('Donation Scam', 'A scam is going around. Anyone who received a call is asked to contact police.'), ('Survey', 'Anyone can take the survey and is encouraged to contact police.')])]) == [])
h = run([(2, [('Missing Teen', f'Police are looking for Alex Example, a 15-year-old girl last seen downtown. {CALL} <img src="https://www.bellevilleps.ca/wp-content/uploads/b.png">')])])
ck('nothing about a child or teenager is copied, only a link', len(h) == 1 and 'Alex' not in json.dumps(h) and not h[0]['g'] and not h[0]['x'], h)
ck('a missing person comes down once police say they are found', run([(1, [('Update', 'Pat Morgan has been located safe. Police thank residents.')]), (3, [('Missing Person', f'Pat Morgan, 70, was reported missing. {CALL}')])]) == [])
ck('old requests drop off after 45 days, missing people after 14', run([(1, []), (46, [('Theft', CALL)]), (15, [('Missing Person', f'Pat Morgan, 70, was reported missing. {CALL}')])]) == [])
ck('most days there is nothing to list', run([(1, [('Theft', f'On {day(1)}, a bike was stolen on Dundas Street East.')])]) == [])
print(f'\n{bad} failed' if bad else '\nAll police tests passed'); sys.exit(bool(bad))
