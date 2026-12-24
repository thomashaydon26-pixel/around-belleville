"""Is there a police brief that the site does not have yet? One small request to the police news feed.
Prints "yes" or "no". If the police site does not answer normally it prints "no": the daily update reports real problems."""
import json, re, sys, urllib.request
FEED = 'https://www.bellevilleps.ca/category/daily-police-brief/feed/'
AGENT = 'YourBelleville/1.0 (community site; reads the daily briefs)'
DAY = re.compile(r'<title>\s*(?:January|February|March|April|May|June|July|August|September|October|November|December) \d+, \d{4}\s*</title>\s*<link>(https://www\.bellevilleps\.ca/[^<?]+)')
def new(feed, live): return bool(set(DAY.findall(feed)[:3]) - {b['u'] for b in live['briefs']})
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': AGENT}), timeout=40) as r: return r.read().decode('utf-8')
if __name__ == '__main__':
    try: print('yes' if new(get(FEED), json.loads(get('https://yourbelleville.ca/police.json'))) else 'no')
    except Exception as e: print('no'); print('Could not check:', e, file=sys.stderr)
