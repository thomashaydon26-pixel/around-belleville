"""Daily updater for the Safety page.

Reads the Belleville Police Service's public news feed (two small requests each time a new brief is out, and twice a day in any case) and keeps only
type, date, time, rough place and a link. Names, ages, charges and story text are never saved.
Private reports, and any report it cannot sort, are only counted.

If the police site refuses or something looks wrong, it stops with an error. The live site then
stays as it was. It does not retry or try another way in.

Test with saved copies:  python scripts/update_police.py page1.xml page2.xml
"""
import collections as C, datetime as D, html, json, re, sys, urllib.error, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'public' / 'police.json'
FEED = 'https://www.bellevilleps.ca/category/daily-police-brief/feed/'
AGENT = 'YourBelleville/1.0 (community site; reads the daily briefs)'

def fetch(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=60) as x:
            return x.read().decode('utf-8')
    except urllib.error.URLError as e:
        sys.exit(f'STOPPED: the police site did not answer normally ({e}). The live site was not changed.')

LEFT = Path(sys.argv[2]) if sys.argv[1:2] == ['--left'] else None   # where to put what is not an incident, for review_police.py
if LEFT: del sys.argv[1:3]
pages = [Path(a).read_text() for a in sys.argv[1:]] or [fetch(FEED), fetch(FEED + '?paged=2')]
P = []
for x in pages:
    try: root = ET.fromstring(x)
    except ET.ParseError: sys.exit('STOPPED: the police site sent something that is not a news feed. The live site was not changed.')
    for i in root.iter('item'):
        P.append(dict(title={'rendered': i.findtext('title') or ''}, link=(i.findtext('link') or '').split('?')[0],
                      content={'rendered': i.findtext('{http://purl.org/rss/1.0/modules/content/}encoded') or ''}))
P = list({p['link']: p for p in P if p['link'].startswith('https://www.bellevilleps.ca/')}.values())

M={m:i+1 for i,m in enumerate("January February March April May June July August September October November December".split())}
MR='|'.join(M);DT=re.compile(rf'({MR}) (\d+)(?:, ?| )(\d{{4}})(?:,? at (\d+):(\d+) ([ap])\.m)?')
iso=lambda m:f'{m[3]}-{M[m[1]]:02d}-{int(m[2]):02d}'
KIND=[(r'intoxicat|liquor','Public intoxication','other'),(r'dangerous op|stunt','Dangerous driving','car'),(r'refus','Impaired driving','car'),(r'fatal.*collision','Fatal collision','car'),(r'collision|crash','Collision','car'),(r'impaired|ride check','Impaired driving','car'),(r'driver|driving|traffic|vehicle stop','Traffic offence','car'),
 (r'robbery','Robbery','hand'),(r'break|enter','Break-in','door'),(r'theft|stolen|shoplift','Theft','hand'),(r'fraud|scam','Fraud','hand'),(r'mischief|damage','Property damage','door'),(r'assault','Assault','person'),(r'weapon|firearm','Weapons','person'),
 (r'drug|traffick','Drugs','other'),(r'warrant','Arrest on a warrant','person'),(r'comply|breach','Breach of court conditions','person'),(r'disturb|trespass|unwanted','Disturbance','other'),(r'arson|fire','Fire','other')]
PRIV=re.compile(r'intimate|family|domestic|spous|ex-(girl|boy|wife|husb|partner)|dating|sexual|indecent|child|youth|\ba minor\b|minors|teen|\b1[0-7]-year|suicid|self-harm|mental health|overdose|sudden death|missing person|human traffick|elder abuse',re.I)
SX={'street':'st','avenue':'ave','road':'rd','drive':'dr','court':'ct','crescent':'cr','lane':'ln','boulevard':'blvd','place':'pl','parkway':'pkwy','highway':'highway','north':'n','south':'s','east':'e','west':'w'}
cn=lambda s:' '.join(SX.get(w,w) for w in re.sub(r"[.,'’]",'',s.lower()).split())
L={cn(n) for n in json.loads((ROOT/'data'/'streets.json').read_text())}   # real Belleville street names
def street(n):
    k=cn(n);return k in L or re.sub(r'^(n|s|e|w) (.*)$',lambda m:{'n':'north','s':'south','e':'east','w':'west'}[m[1]]+' '+m[2],k) in L
T=r"(?:Street|Avenue|Road|Drive|Court|Crescent|Lane|Boulevard|Place|Parkway)(?: (?:East|West|North|South))?"
N=rf"((?:[A-Z][\w'’.-]+ ){{1,3}}{T})"
def place(t):
    """The place in words, no more exact than police made it."""
    m=re.search(rf"{N}(?: and | near | at )(?:the )?{N}",t)
    if m and street(m[1]) and street(m[2]): return f'Near {m[1]} and {m[2]}'
    m=re.search(N,t)
    if m and street(m[1]): return f'Somewhere on {m[1]}'
    m=re.search(r"city[’']s (east|west|north|south) end|(downtown)",t)
    if m: return 'Downtown' if m[2] else f'{m[1].title()} end'
def leftovers(raw):
    """Headings that are not dated incidents, such as surveys, programs and warnings, with their own words and links."""
    raw=re.split(r'(?is)<a [^>]*rel="prev"',raw)[0]
    s=re.split(r'(?is)<h[1-6][^>]*>(.*?)</h[1-6]>',raw);o=[]
    for h,b in zip(s[1::2],s[2::2]):
        h=' '.join(html.unescape(re.sub(r'<[^>]+>',' ',h)).split()).strip('*# ')
        t=html.unescape(re.sub(r'<[^>]+>','',re.sub(r'(?i)<(p|li|br|div)[^>]*>','\n',b)));L=[l.strip() for l in t.splitlines() if l.strip(' *#\t\xa0')]
        if not L or 'calls for service' in h or re.search(rf'({MR}) \d+',L[0]) and not re.search(r'training|program|event|reminder|recruit',h,re.I): continue
        k=[u for u in dict.fromkeys(re.findall(r'href="(https://[^"\s<>]+)"',b)) if '//www.bellevilleps.ca/' not in u]   # the police page itself is always linked
        o.append(dict(head=h,text='\n'.join(L)[:6000],links=k))
    return o
I=[];B=[];X=[]
for p in P:
    title=html.unescape(p['title']['rendered']).strip()
    if re.match(rf'({MR}) \d+, \d{{4}}',title): X+=[dict(z,u=p['link'],d=iso(DT.search(title))) for z in leftovers(p['content']['rendered'])]
    if not re.fullmatch(rf'({MR}) \d+, \d{{4}}',html.unescape(p['title']['rendered']).strip()): continue
    h=re.sub(r'(?is)<h[1-6][^>]*>(.*?)</h[1-6]>',lambda m:'\n##'+' '.join(re.sub(r'<[^>]+>',' ',m[1]).split())+'\n',p['content']['rendered']);h=re.sub(r'(?i)<(p|li|br|div)[^>]*>','\n',h)
    t=html.unescape(re.sub(r'<[^>]+>','',h)).split('Previous')[0].split('Back to Briefs')[0]
    ls=[l.strip() for l in t.splitlines() if l.strip(' *#\t\r\n\xa0')];d=iso(DT.search(html.unescape(p['title']['rendered'])))
    m=re.search(rf'responded to ([\d,]+) calls for service from 5:00 a\.m\. on (({MR}) \d+, \d+),? to 5:00 a\.m\. on (({MR}) \d+, \d+)',t)
    if m: B.append(dict(d=d,n=int(m[1].replace(',','')),a=iso(DT.search(m[2])),b=iso(DT.search(m[4])),u=p['link']))
    # an incident starts at a page heading that is followed by a dated paragraph
    st=[i for i in range(len(ls)-1) if ls[i].startswith('##') and 'calls for service' not in ls[i] and re.search(rf'({MR}) \d+',ls[i+1])]
    if not st and 'calls for service' in t: print('CHECK BY HAND: no incidents found in',p['link'])
    for a,b in zip(st,st[1:]+[len(ls)]):
        c=next((i for i in range(a+1,b) if ls[i].startswith('##')),b)   # dates after the next heading belong to something else
        head=ls[a].strip('#* ')
        if re.search(r'training|program|event|reminder|recruit',head,re.I): continue
        body=' '.join(ls[a+1:b]);ds=[iso(x) for x in DT.finditer(' '.join(ls[a+1:c]))] or [d];f=DT.search(body)
        k=next(((n,i) for r,n,i in KIND if re.search(r,head,re.I)),('Other incident','other'))
        it=dict(d=ds[0],e=max(ds),b=d,u=p['link'])
        # private, or a kind of report this script does not know: count it, show nothing else
        if PRIV.search(head+' '+body) or k[0]=='Other incident': it=dict(e=it['e'],p=1)
        else:
            it.update(k=k[0],i=k[1],t=f'{int(f[4])}:{f[5]} {f[6]}m' if f and f[4] else '')
            # a warrant arrest for something that happened earlier: the place belongs to the earlier event, so it is not mapped
            if ds[0]!=max(ds): it.update(t='',o=1)
            else:
                w=place(ls[a+1])
                if w: it['w']=w
        I.append(it)
today=D.datetime.now(ZoneInfo('America/Toronto'));cut=(today-D.timedelta(days=30)).strftime('%Y-%m-%d')
I=[x for x in I if x['e']>=cut];B=[x for x in B if x['b']>=cut]   # nothing older is kept
# private reports are saved as a count for each view, with no dates
wk=(today-D.timedelta(days=7)).strftime('%Y-%m-%d');N={'7':sum(1 for x in I if x.get('p') and x['e']>=wk),'30':sum(1 for x in I if x.get('p'))};I=[x for x in I if not x.get('p')]
I.sort(key=lambda x:(x['e'],x.get('d','')),reverse=True)
if not B: sys.exit('STOPPED: no daily briefs from the last 30 days could be read. The live site was not changed.')
out=json.dumps(dict(checked=today.strftime('%Y-%m-%d'),briefs=B,private=N,items=I),ensure_ascii=False,separators=(',',':'))
if re.search(r'year-old|charged| he | she |arrested and',out) or not set().union(set(),*map(set,I))<=set('d e b u p k i t w o'.split()):
    sys.exit('STOPPED: report wording got into the output. The live site was not changed.')
OUT.write_text(out)
if LEFT: LEFT.write_text(json.dumps(X,ensure_ascii=False)); print(len(X),'other items for review_police.py')
print(f"{len(B)} briefs, {len(I)} incidents listed, {N['30']} counted only. Newest brief: {B[0]['d']}")
