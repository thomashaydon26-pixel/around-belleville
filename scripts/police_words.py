"""One set of rules for turning a police report into: what kind, when, and roughly where.
Used for the police's own reports (update_police.py) and for local news stories about police (crime_news.py), so every entry on the Safety page reads the same way."""
import json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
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
