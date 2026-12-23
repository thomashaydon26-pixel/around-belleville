"""Saves recent Google Alerts emails to a folder so update_today.py can read the headlines. Read-only: nothing in the mailbox changes.
Usage: python scripts/news_mail.py folder"""
import datetime as D, imaplib, os, re, sys
from pathlib import Path
u, p = (os.environ.get('MAIL_USER') or '').strip(), re.sub(r'\s+', '', os.environ.get('MAIL_APP_PASSWORD') or ''); f = Path(sys.argv[1]); f.mkdir(parents=True, exist_ok=True)
if not u.lower().endswith('@gmail.com') or not p: print('No mailbox set up. Using the news feeds only.'); sys.exit()
try:
    m = imaplib.IMAP4_SSL('imap.gmail.com', 993, timeout=40); m.login(u, p); m.select('INBOX', readonly=True)
    ok, d = m.search(None, 'SINCE', (D.date.today() - D.timedelta(days=4)).strftime('%d-%b-%Y'), 'FROM', '"googlealerts-noreply@google.com"'); L = d[0].split()[-12:]
    for i, n in enumerate(L):
        ok, x = m.fetch(n, '(BODY.PEEK[])')
        if ok == 'OK' and x and isinstance(x[0], tuple): (f / f'{i}.eml').write_bytes(x[0][1])
    m.logout(); print(len(L), 'Google Alerts emails')
except Exception as e: print('::warning::The mailbox could not be read for news:', type(e).__name__)
