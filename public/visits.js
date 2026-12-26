/* Counts visits and taps so the site can be improved. It never sends names, addresses, or which Help topic was opened,
   and it sets no cookies. To leave a device out, open the site once with ?count=off (or use the button at the bottom). */
(()=>{const S=(k,v)=>{try{return v===undefined?localStorage.getItem(k):v===null?localStorage.removeItem(k):localStorage.setItem(k,v)}catch{}},Q=new URLSearchParams(location.search),b=document.getElementById('cto');
if(Q.get('count')==='off')S('ab-nocount','1');if(Q.get('count')==='on')S('ab-nocount',null);
const off=()=>S('ab-nocount')==='1',paint=()=>{if(b)b.textContent=off()?'Count my visits again':'Don’t count my visits'};paint();
if(b)b.onclick=()=>{S('ab-nocount',off()?null:'1');paint()};
if(!/(^|\.)yourbelleville\.ca$/.test(location.hostname)||navigator.webdriver||navigator.globalPrivacyControl||navigator.doNotTrack==='1'||/bot|crawl|spider|facebookexternalhit|preview/i.test(navigator.userAgent))return;
const URL_='https://your-belleville-buses.ryan-c11.workers.dev/hit',t=Date.now(),i=(t.toString(36)+Math.random().toString(36).slice(2)+'00000000').slice(0,18),P={},A={};
const day=new Date().toLocaleDateString('en-CA'),last=S('ab-last'),n=!last?2:last===day?0:1;/* 2 first visit ever here, 1 first today, 0 again today */if(!off())S('ab-last',day);
const ua=navigator.userAgent,src=()=>{let h='';try{h=new URL(document.referrer).hostname.replace(/^(www|m|l|lm)\./,'')}catch{}if(/facebook\.|fb\.me/.test(h)||Q.has('fbclid')||/FBAN|FBAV/.test(ua))return'Facebook';if(/instagram/.test(h+ua))return'Instagram';if(/google\.|bing\.|duckduckgo\.|yahoo\.|ecosia\./.test(h))return'Search';if(!h||/yourbelleville\.ca$/.test(h))return'Typed in or unknown';return h.slice(0,40)};
const w=Math.min(screen.width,screen.height),d=/iPad|Tablet/.test(ua)||w>=600&&w<1100&&navigator.maxTouchPoints>1&&!/Windows|CrOS/.test(ua)?'Tablet':/Mobi|Android|iPhone/.test(ua)?'Phone':'Computer';
const s=src(),g=(Q.get('g')||'').toLowerCase().replace(/[^a-z0-9-]/g,'').slice(0,24);
/* Community Support is known by its button, not its words, so a new name can never switch counting on there. Its visits are saved as Help, and Transit's as Buses, so older numbers still line up. */
const page=()=>{const n=document.querySelector('nav [aria-current]');return n?.id==='nz'?'Help':n?.id==='nb'?'Buses':n?.textContent.trim()||'My Street'},act=(k,x)=>{x=(x||'').replace(/\s+/g,' ').trim().slice(0,70);k=x?k+'|'+x:k;if(A[k]||Object.keys(A).length<60)A[k]=(A[k]||0)+1};
let sec=0,touch=t,sent='',home=!!S('ab-home');if(home)A['Has an address saved']=1;
const send=()=>{if(off())return;const k=sec+JSON.stringify(A);if(k===sent)return;sent=k;const m=JSON.stringify({i,t,n,s,g,d,v:sec,p:P,a:A});try{if(!navigator.sendBeacon||!navigator.sendBeacon(URL_,m))throw 0}catch{fetch(URL_,{method:'POST',body:m,keepalive:true}).catch(()=>{})}};
let tk=0;setInterval(()=>{if(document.hidden)return;const p=page();P[p]??=0;if(Date.now()-touch<18e4){P[p]++;sec++}if(!home&&S('ab-home')){home=true;act('Added their address')}if(++tk===2||tk%60===0)send()},1e3);
for(const e of['pointerdown','keydown','scroll'])addEventListener(e,()=>{touch=Date.now()},{passive:true,capture:true});
document.addEventListener('visibilitychange',()=>{if(document.hidden)send();else touch=Date.now()});addEventListener('pagehide',send);addEventListener('hashchange',()=>{const p=page();P[p]??=0});
const near=e=>e.closest('li,section,div')?.querySelector('h3')?.textContent;
const M=[['.ev','Opened an event',e=>e.querySelector('h3')?.textContent],['#sav','Saved an event'],['#shr','Shared an event'],['#cats button','Picked an event type',e=>e.textContent.replace(/^\s*\d+/,'')],['#when button','Picked event dates',e=>e.textContent],['#cal button','Used the calendar'],
['#brt button','Picked a bus route',e=>e.dataset.r===''?'All buses':'Route '+e.querySelector('.rb')?.textContent],['.bp','Tapped a bus on the map'],['#hwd','Opened Trains & intercity'],['#txds9 button','Picked a destination',e=>e.textContent],['.txr_','Opened a trip',e=>e.querySelector('.txn_')?.textContent.replace(/\s*\d+$/,'')],['.txb_','Tapped a live train'],
['[data-la],[data-inv]','Opened “What to know”',near],['.seat,#mp,#mn','Looked through council votes'],['[data-b][data-d]','Opened a budget box',e=>e.dataset.b],['#pol .pd summary','Opened a Politics section',e=>e.textContent],['[data-cut],.more','Pressed Show all'],
['#tdg [data-p]','Tapped a Today box',e=>e.dataset.p],['#aq button','Opened a Big Question',e=>e.textContent],['#sfw button','Changed the police dates',e=>e.textContent],['#sft button','Opened a police category',e=>(e.querySelector('b,strong,h3')||e).textContent.replace(/^\s*\d+/,'')],['#myb','Opened Make It Yours'],['#aeb','Opened Add an Event']];
addEventListener('click',e=>{const x=e.target.closest?.('a,button,summary,.bp');if(!x||page()==='Help'||x.id==='cto')return;for(const[q,k,f]of M)if(x.matches(q)||q==='.bp'&&e.target.closest(q))return act(k,f?.(x));if(x.matches('a[href^="tel:"]'))act('Tapped a phone number');else if(x.matches('a[target=_blank]'))act('Followed a link',x.hostname.replace(/^www\./,''))},true);
addEventListener('change',e=>{if(e.target.matches?.('#vw,#vc,#vs'))act('Filtered the council votes');if(e.target.matches?.('#st,#tv,#ta'))act('Used the tax estimate')},true);
/* what went wrong, including anything caught before this script ran (window.ybe). Errors from an app's own browser, such as Facebook's, are left out. */
let er=0;const bad=m=>{m=String(m||'').replace(/^Uncaught (\(in promise\) )?/,'');if(!m||/Java object is gone|^Script error|ResizeObserver loop|webkit\.messageHandlers|_AutofillCallback|AbortError|Load failed|Failed to fetch|NetworkError/i.test(m)||er++>4)return;act('Something broke',m)};
(window.ybe||[]).forEach(bad);window.ybe={push:bad};
setTimeout(()=>{if(!document.hidden&&page()==='My Street'&&!document.getElementById('tdg')?.children.length)act('Something broke','Today did not appear after 12 seconds')},12e3);
})();
