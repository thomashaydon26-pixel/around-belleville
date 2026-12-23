"""Turns Belleville Transit's public timetable (GTFS) into one small file for the site.
The timetable is read from the Mobility Database's public copy. If anything looks wrong it stops, and the site keeps the last good file.
Usage: update_bus.py timetable-folder near.json days.json out.json"""
import csv,json,sys,collections as C
G,near,days,out=sys.argv[1:5]
R=lambda n:list(csv.DictReader(open(f'{G}/{n}.txt',encoding='utf-8-sig')))
sec=lambda x:sum(int(a)*b for a,b in zip(x.split(':'),(3600,60,1)))
T={t['trip_id']:t for t in R('trips')};by=C.defaultdict(list);H=C.defaultdict(list);on=C.defaultdict(set)
for s in R('stop_times'):by[s['trip_id']].append(s)
for h in R('shapes'):H[h['shape_id']].append((int(h['shape_pt_sequence']),float(h['shape_pt_lat']),float(h['shape_pt_lon']),float(h['shape_dist_traveled'])))
for c in R('calendar_dates'):
    assert c['exception_type']=='1';on[c['date']].add(c['service_id'])
def thin(P,e=4):            # drop points that sit within 4 m of a straight line
    if len(P)<3:return P
    a,b=P[0],P[-1];X=lambda p:((p[1]-a[1])*110574,(p[2]-a[2])*79850);bx,by_=X(b);n=(bx*bx+by_*by_)or 1;m,k=0,0
    for i,p in enumerate(P[1:-1],1):
        x,y=X(p);t=max(0,min(1,(x*bx+y*by_)/n));d=((x-t*bx)**2+(y-t*by_)**2)**.5
        if d>m:m,k=d,i
    return [a,b] if m<e else thin(P[:k+1],e)[:-1]+thin(P[k:],e)
NS=json.load(open(near))['stops'];N0=NS
def name(p):
    la,lo=float(p['stop_lat']),float(p['stop_lon']);d,x=min((((a[0]/1e5-la)*110574)**2+((a[1]/1e5-lo)*79850)**2,i) for i,a in enumerate(N0));a=N0[x]
    if p['stop_name'].startswith('Terminal'):return 'Downtown terminal'
    same=[a_ for a_ in N0 if a_[3]==p['stop_name'] and ((a_[0]/1e5-la)*110574)**2+((a_[1]/1e5-lo)*79850)**2<150**2]
    if d>=40**2 and same:d=0;a=min(same,key=lambda a_:((a_[0]/1e5-la)*110574)**2+((a_[1]/1e5-lo)*79850)**2)
    if d<40**2:return a[2] if a[2]==a[3] or a[3] in('',None) else a[3] if a[2] in a[3] else f'{a[2]} at {a[3]}'
    return p['stop_name']
P=R('stops');SI={p['stop_id']:i for i,p in enumerate(P)};stops=[[round(float(p['stop_lat'])*1e5),round(float(p['stop_lon'])*1e5),name(p)] for p in P]
# the feed lists a stop again for each version of the timetable, so join the ones at the same spot
M=[];new={}
for i,a in enumerate(stops):
    j=next((j for j,b in enumerate(M) if ((a[0]-b[0])*1.10574)**2+((a[1]-b[1])*.7985)**2<64),None)
    if j is None:j=len(M);M.append(a)
    new[i]=j
SI={k:new[v] for k,v in SI.items()};print('stops',len(stops),'->',len(M));names=stops;stops=M
print('unnamed',[p['stop_name'] for p,s in zip(P,names) if s[2]==p['stop_name']][:20])
RT=[[r['route_short_name'],'#'+r['route_color'],r['route_long_name']] for r in sorted(R('routes'),key=lambda r:(r['route_short_name']=='N',r['route_short_name']))];ri={r[0]:i for i,r in enumerate(RT)}
sid,shapes,pid,pats,trips={},[],{},[],C.defaultdict(set)
dates=sorted(on);svc=C.defaultdict(set)
for d in dates:
    for s in on[d]:svc[s].add(d)
cap=lambda s:{'QUINTE MALL':'Quinte Mall','WALMART':'Walmart','LOYALIST':'Loyalist College','TERMINAL':'Downtown terminal'}[s]
for t,L in by.items():
    x=T[t];L.sort(key=lambda s:int(s['stop_sequence']));h=x['shape_id']
    if h not in sid:sid[h]=len(shapes);shapes.append([[round(a*1e5),round(b*1e5),round(c)] for _,a,b,c in thin(sorted(H[h]))])
    t0=sec(L[0]['departure_time']);hs=x['trip_headsign'];lab=hs.split(' TO ')[0] if ' TO ' in hs else 'N';to=cap(hs.split(' TO ')[1]) if ' TO ' in hs else 'Loyalist College'
    k=(ri[x['route_id']],lab,to,sid[h],tuple((SI[s['stop_id']],(sec(s['arrival_time'])-t0)//60,round(float(s['shape_dist_traveled']))) for s in L))
    if k not in pid:pid[k]=len(pats);pats.append([k[0],lab,to,k[3],[v for s in k[4] for v in s]])
    trips[(pid[k],t0//60)]|=svc[x['service_id']]
# the same sets of trips repeat, so keep each kind of day once
D=C.defaultdict(list)
for k,v in trips.items():
    for d in v:D[d].append(k)
kinds,day={},{}
for d in dates:
    k=tuple(sorted(D[d]));day[f'{d[:4]}-{d[4:6]}-{d[6:]}']=kinds.setdefault(k,len(kinds))
K=[[v for t in k for v in t] for k in kinds]
fi=R('feed_info')[0];iso=lambda x:f'{x[:4]}-{x[4:6]}-{x[6:8]}'
cut={d:18*60+30 for d,v in json.load(open(days))['svc'].items() if any('Last city buses end at 6:30 pm' in str(x) for x in v)} if isinstance(json.load(open(days))['svc'],dict) else {}
off=[d for d,v in json.load(open(days))['svc'].items() if any('No city buses' in str(x) for x in v)]
assert len(pats)>=20 and 150<len(stops)<600 and len(day)>=14 and all(len(k)>=100 for k in K),'the timetable looks incomplete'
json.dump(dict(made=iso(fi['feed_version'].split('/')[1][:8]),end=max(day),routes=RT,stops=stops,shapes=shapes,pats=pats,ids=SI,kinds=K,day=day,cut=cut,off=off),open(out,'w'),ensure_ascii=False,separators=(',',':'))
print('patterns',len(pats),'kinds',len(K),[len(k)//2 for k in K],'cut',cut,'off',off,'made',iso(fi['feed_version'].split('/')[1][:8]))
print({d:day.get(d) for d in off+list(cut)})
