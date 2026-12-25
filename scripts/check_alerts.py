"""Turns a Belleville Alerts email into the pop-up on the site.

Reads the mailbox without changing it. A message is shown only if ALL of these are true:
  1. it is from alertsbelleville@belleville.ca
  2. the mail service (Gmail or Yahoo) confirmed it really came from belleville.ca (so a fake sender is not shown)
  3. it says "Belleville Alert", as the City says every alert does
  4. it is not a reply, a sign-up message, or marked as a test
The City's words are shown as written. Links are removed unless they go to belleville.ca.

The mailbox name and app password come from GitHub Secrets. They are never printed or saved.
Usage:  python scripts/check_alerts.py state.json            (reads the mailbox)
        python scripts/check_alerts.py state.json a.eml ...  (test with saved emails)
"""
import datetime as D, email, email.policy, hashlib, html, imaplib, json, os, re, sys
from email.utils import parseaddr, parsedate_to_datetime
from pathlib import Path

SENDER = 'alertsbelleville@belleville.ca'
KEEP = D.timedelta(hours=72)      # an alert stays on the site this long unless the City says it is over
KEEP_OVER = D.timedelta(hours=12) # how long an "it is over" notice stays
NOW = D.datetime.fromisoformat(os.environ['FAKE_NOW']) if os.environ.get('FAKE_NOW') else D.datetime.now(D.timezone.utc)

# mail server, spam folder, and the name the service signs its own checks with
SERVICES = {'gmail.com': ('imap.gmail.com', '"[Gmail]/Spam"', r'mx\.google\.com'),
            'yahoo.com': ('imap.mail.yahoo.com', 'Bulk', r'[\w.-]+\.yahoo\.com')}
USER = (os.environ.get('MAIL_USER') or '').strip()
SERVICE = SERVICES.get(USER.rsplit('@', 1)[-1].lower())

def mailbox():
    user, pw = USER, re.sub(r'\s+', '', os.environ.get('MAIL_APP_PASSWORD') or '')   # Google shows it with spaces
    if not user or not pw: sys.exit('STOPPED: add the MAIL_USER and MAIL_APP_PASSWORD secrets first. See README.')
    if not SERVICE: sys.exit('STOPPED: MAIL_USER must be a full gmail.com or yahoo.com address.')
    try:
        m = imaplib.IMAP4_SSL(SERVICE[0], 993, timeout=40); m.login(user, pw)
    except imaplib.IMAP4.error: sys.exit('STOPPED: the mailbox refused the sign-in. Check MAIL_USER and MAIL_APP_PASSWORD.')
    except OSError as e: sys.exit(f'STOPPED: could not reach the mail service ({type(e).__name__}). It will try again next time.')
    since = (NOW - KEEP - D.timedelta(days=1)).strftime('%d-%b-%Y')
    for box in ('INBOX', SERVICE[1]):                    # the second one is the spam folder
        if m.select(box, readonly=True)[0] != 'OK':
            if box == 'INBOX': sys.exit('STOPPED: could not open the inbox.')
            continue
        ok, d = m.search(None, 'SINCE', since, 'FROM', f'"{SENDER}"')
        if ok != 'OK': sys.exit('STOPPED: could not search the mailbox.')
        for n in d[0].split():
            ok, x = m.fetch(n, '(BODY.PEEK[])')
            if ok == 'OK' and x and isinstance(x[0], tuple): yield x[0][1]
    m.logout()

def proven(msg):
    """The mail service writes its own check at the top of each email. Only that first one counts; a sender can add fakes below it."""
    a = msg.get_all('Authentication-Results') or []
    if not a: return False
    first = re.sub(r'\s+', ' ', str(a[0])).lower()
    if not SERVICE or not re.match('^' + SERVICE[2] + r'\s*;', first): return False
    if re.search(r'dmarc=pass\b[^;]*header\.from=belleville\.ca\b', first): return True
    return bool(re.search(r'dkim=pass\b[^;]*header\.(?:i=@?|d=)(?:[\w-]+\.)*belleville\.ca\b', first))

def words(msg):
    p = msg.get_body(preferencelist=('plain', 'html'))
    t = p.get_content() if p else ''
    if p and p.get_content_type() == 'text/html':
        t = re.sub(r'(?is)<(script|style|head).*?</\1>', ' ', t); t = re.sub(r'(?i)<(br|/p|/div|/li|/tr)[^>]*>', '\n', t); t = html.unescape(re.sub(r'<[^>]+>', '', t))
    return t

def clean(t):
    t = re.sub(r'https?://\S+', lambda m: m[0] if re.match(r'https?://(www\.)?belleville\.ca(/|$)', m[0], re.I) else '', t)
    out = []
    for l in t.splitlines():
        l = re.sub(r'\s+', ' ', re.sub(r'[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e]', ' ', l)).strip()
        if re.search(r'unsubscribe|opt.?out|powered by|rave mobile|do not reply|replies (will|are) not|privacy policy|sent to .*@', l, re.I): continue
        if l: out.append(l)
    t = re.sub(r'^(this is a message from )?(city of )?belleville alerts?\s*[:.\-–]*\s*', '', '\n'.join(out), flags=re.I).strip()
    if len(t) > 700: t = t[:700].rsplit(' ', 1)[0] + ' … The rest of this message is on the City’s website.'
    return t

path = Path(sys.argv[1]); old = {'alerts': [], 'held': []}
try: old = json.loads(path.read_text())
except (FileNotFoundError, ValueError): pass         # nothing kept yet, or it is damaged: a real alert must still get through
alerts, held, new_held = {}, [], 0
for raw in ([Path(a).read_bytes() for a in sys.argv[2:]] or mailbox()):
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    if parseaddr(str(msg['From'] or ''))[1].lower() != SENDER: continue
    subj = re.sub(r'\s+', ' ', str(msg['Subject'] or '')).strip(); body = words(msg); every = f"{msg['From']} {subj} {body}"
    try: when = parsedate_to_datetime(str(msg['Date']))
    except Exception: continue
    if when.tzinfo is None: when = when.replace(tzinfo=D.timezone.utc)
    if not NOW - KEEP <= when <= NOW + D.timedelta(minutes=15): continue
    if re.match(r'(re|fw|fwd)\s*:', subj, re.I) or msg['In-Reply-To']: continue
    if not re.search(r'belleville alert', every, re.I): continue
    head = subj + ' ' + body[:400]
    # narrow on purpose: a real alert can say "until testing is done" or "register at the evacuation centre"
    if re.search(r'your registration|registration (is|was|has been) (complete|received|confirmed)|thank you for (registering|signing up)|confirm your (email|registration)|you have been (added|registered)', head, re.I): continue
    if re.search(r'\b(this is (only )?a test|only a test|test (message|notification|alert|of the)|marked as a test)\b', head, re.I) and not re.search(r'not a test', subj + ' ' + body, re.I): continue
    if re.match(r'(belleville alerts?\W*)?test\b', subj, re.I): continue
    key = hashlib.sha256((str(msg['Message-ID'] or '') + subj + body).encode()).hexdigest()[:16]
    if not proven(msg):
        held.append(key); new_held += key not in old.get('held', []); continue
    text = clean(body) or clean(subj)
    if not text: continue
    over = bool(re.search(r'\b(has|have|is|are) (now )?(ended|over|been (lifted|cancelled|canceled|resolved|rescinded))\b|all clear|no longer in effect|has reopened|(is|are) now (open|lifted|resolved)', subj + ' ' + text, re.I))
    if over and NOW - when > KEEP_OVER: continue
    title = re.sub(r'^(city of )?belleville alerts?\s*[:.\-–]*\s*', '', subj, flags=re.I).strip()[:120]
    alerts[text] = dict(id=key, at=when.astimezone(D.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), title=title, text=text, over=over)
new = {'alerts': sorted(alerts.values(), key=lambda a: a['at'], reverse=True)[:3], 'held': sorted(set(held))}
if new != old: path.write_text(json.dumps(new, ensure_ascii=False, indent=1)); print('changed')
print(f"{len(new['alerts'])} showing, {len(held)} held back")
if new_held:
    print('::error::An email that looks like an alert could not be proven to come from belleville.ca, so it was NOT shown. Read it in the mailbox and check the City website.'); sys.exit(3)
