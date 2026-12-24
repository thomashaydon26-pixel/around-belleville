import json,concurrent.futures as F,urllib.request,urllib.error,sys
SKIP=('bellevilleps.ca','bayofquinte.ca','bellevillelibrary.ca','downtownbelleville.ca','elexiconenergy.com','triboard','metrolinx','transitapp')   # sites that ask not to be visited by programs
U=json.load(open('app/test/links.json'))
def go(u):
    if any(k in u for k in SKIP):return u,'skipped'
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'YourBellevilleLinkCheck/1.0 (+https://yourbelleville.ca)'}),timeout=25);return u,r.status
    except urllib.error.HTTPError as e:return u,e.code
    except Exception as e:return u,type(e).__name__+' '+str(e)[:60]
R=list(F.ThreadPoolExecutor(6).map(go,U));import collections;print(collections.Counter(str(s) for _,s in R))
for u,s in R:
    if s not in(200,'skipped'):print('LINK',s,u,'in',U[u])
