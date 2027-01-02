"""The Local Headlines collector: sorting, joining, filtering and keeping. python tests/news_test.py"""
import datetime as D, json, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R / 'scripts')); import headlines as H
bad = []
def ck(n, ok, got=''): print(('  ok    ' if ok else '  FAIL  ') + n + ('' if ok else f'   -> {str(got)[:300]}')); ok or bad.append(n)
N = D.datetime(2027, 1, 2, 15, tzinfo=D.timezone.utc); ago = lambda h: N - D.timedelta(hours=h); q = lambda s: f'https://www.quintenews.com/2027/01/02/{s}/'; i = lambda s: f'https://www.inquinte.ca/2027/01/02/{s}/'
S = [('Watermain repaired in east end', q('w'), ago(3), 'Belleville crews', ['News']), ('UPDATE – Watermain break in Belleville’s east end repaired', i('w'), ago(5), '', ['Belleville']),
     ('Jane Doe charged with theft', q('t'), ago(4), 'Belleville Police say', ['News']), ('Sens win in overtime', i('s'), ago(6), '', ['Belleville Senators', 'Sports']),
     ('Council approves budget', q('b'), ago(7), 'in Belleville', ['News']), ('Transit changes Monday', i('tr'), ago(8), '', ['Belleville']), ('School fair returns', q('f'), ago(9), 'Belleville', []),
     ('Garage fire in Cobourg', q('c'), ago(2), 'Northumberland', ['News']), ('John Smith obituary', 'https://www.quintenews.com/obit/1', ago(2), 'Belleville', []), ('Old story', q('o'), ago(24 * 9), 'Belleville', []),
     ('Patrick Stewart tattoo', 'https://globalnews.ca/video/embed/1/', ago(2), '', []), ('Belleville, Illinois fair', q('ill'), ago(2), 'Belleville, IL', []), ('Belleville deal', 'https://junk.test/1', ago(2), '', [])]
L = H.read(None, src=S, now=N)['list']; by = {x['t']: x for x in L}; c = {x['t']: x['c'] for x in L}
ck('only Belleville stories from known newsrooms, from the last week', len(L) == 6, [x['t'] for x in L])
ck('two newsrooms with one story become one entry', len(by.get('Watermain repaired in east end', {}).get('src', [])) == 2, L)
ck('a name the newsroom printed stays', c.get('Jane Doe charged with theft') == 'Police and Safety', c)
ck('topics', [c.get(t) for t in ('Sens win in overtime', 'Council approves budget', 'Transit changes Monday', 'School fair returns')] == ['Sports', 'City Hall', 'Roads and Transit', 'Schools'], c)
A = H.read(dict(list=L), src=[], now=N + D.timedelta(days=1))['list']; ck('stories stay when a newsroom has moved on', len(A) == 6, A)
ck('and leave after a week', not H.read(dict(list=L), src=[], now=N + D.timedelta(days=8))['list'])
ck('a second look adds nothing twice', H.read(dict(list=L), src=S, now=N)['list'] == L)
ck('only the headline, time, topic and links are kept', all(set(x) == {'t', 'at', 'c', 'src'} for x in L)); ck('every topic has a place on the page', all(x in H.ORDER for x, _ in H.TOPICS))
ck('no stray space before a comma', H.clean('Crash north of Belleville , Ont.') == 'Crash north of Belleville, Ont.')
get = H.U.get; H.U.get = lambda u: '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:n="http://www.google.com/schemas/sitemap-news/0.9"><url><loc>https://www.intelligencer.ca/news/x/</loc><n:news><n:publication_date>2027-01-02T09:00:00-05:00</n:publication_date><n:title>Belleville council meets - again</n:title></n:news></url></urlset>'
I = H.read(src=list(H.sitemap('x')), now=N)['list']; H.U.get = get; ck('The Intelligencer comes from its public list', [(x['t'], x['src'][0][0]) for x in I] == [('Belleville council meets - again', 'The Intelligencer')], I)
import summarize; ck('its articles are never opened for a summary', summarize.story('https://www.intelligencer.ca/news/x/') == '')
# the page itself, with made-up stories
import json
from playwright.sync_api import sync_playwright
import site_test as T
with sync_playwright() as p:
    b = p.chromium.launch(); g = b.new_context(viewport=dict(width=390, height=850), timezone_id='America/Toronto').new_page(); er = []; g.on('pageerror', lambda e: er.append(str(e)))
    now = D.datetime.now(D.timezone.utc).isoformat(); u = 'https://news.example/'
    S = [dict(t='Council <img src=x onerror=alert(1)> votes', at=now, c='City Hall', src=[['One News', u + 'a'], ['Two News', u + 'b']]), dict(t='Rink opens', at=now, c='Community', src=[['One News', u + 'c']]),
         dict(t='Bus change', at=now, c='Roads and Transit', src=[['One News', u + 'd']]), dict(t='Bad link', at=now, c='Health', src=[['X', 'javascript:alert(1)']])]
    g.route('**/*', lambda r: r.fulfill(json=dict(heads=dict(at=now, list=S), news=[], nws={u + 'd': [['What happened', 'A route moves.']]}), headers={'Access-Control-Allow-Origin': '*'}) if 'today.json' in r.request.url else T.route(r))
    g.goto(T.SITE + '/news/', wait_until='commit'); g.wait_for_timeout(2500)
    ck('stories show under their topics', g.locator('#lng section').count() == 3, g.inner_text('#lnv')); ck('code in a headline is shown as text', '<img' in g.inner_text('#lng') and not g.locator('#lng img').count()); ck('an unsafe link is dropped', 'Bad link' not in g.inner_text('#lnv'))
    g.click('#lng button:has-text("Council")'); ck('two newsrooms, two links', g.locator('dialog[open] a[href^="https://news.example"]').count() == 2 and 'AI summary' not in g.inner_text('dialog[open]')); g.keyboard.press('Escape')
    g.click('#lng button:has-text("Bus")'); ck('a summary opens, marked as AI', 'A route moves.' in g.inner_text('dialog[open]') and 'AI summary' in g.inner_text('dialog[open]')); g.keyboard.press('Escape')
    g.click('#lnk [data-c="Community"]'); ck('a topic shows only its stories', g.locator('#lng li').count() == 1); ck('no errors', not er, er); b.close()
print('FAILED: ' + ', '.join(bad) if bad else 'All passed'); sys.exit(bool(bad))
