"""The promise beside the address box: nothing typed there leaves the device, a street alone works, and Forget clears it.
   python tests/home_test.py"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent)); import site_test as T
fails = []
def check(n, ok, got=''):
    print(('  ok    ' if ok else '  FAIL  ') + n + ('' if ok else f'   -> {str(got)[:400]}'), flush=True); ok or fails.append(n)
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context(viewport=dict(width=390, height=850), timezone_id='America/Toronto'); g = c.new_page(); er = []; asked = []
    g.on('pageerror', lambda e: er.append(str(e)[:200])); g.on('request', lambda r: asked.append(r.url + ' ' + (r.post_data or ''))); g.route('**/*', T.route)
    g.goto(T.SITE + '/', wait_until='commit'); g.wait_for_timeout(3000); saved = lambda: g.evaluate("localStorage.getItem('ab-home')")
    def put(v): g.fill('#ha', v); g.keyboard.press('Enter'); g.wait_for_timeout(1200); return g.inner_text('#h')
    g.locator('#hf [data-hk]').click(); check('How do I know? opens the explanation', 'airplane mode' in g.inner_text('dialog[open]')); g.keyboard.press('Escape')
    c.set_offline(True); h = put('24 Dunbar St'); check('An address works with the internet off', h == '24 Dunbar St' and 'arbage' in g.inner_text('#gl'), h); c.set_offline(False)
    g.click('#hfg'); g.wait_for_timeout(300); check('Forget my address clears it and says so', saved() is None and g.is_visible('#ha') and 'gone' in g.inner_text('#hm'), saved())
    h = put('dunbar st'); check('A street alone works, with no house number kept', h == 'Dunbar St' and saved() == '* Dunbar St' and g.is_visible('#hst'), (h, saved()))
    g.reload(); g.wait_for_timeout(1500); check('The street is remembered', g.inner_text('#h') == 'Dunbar St', g.inner_text('#h'))
    g.click('#hc'); h = put('bell blvd'); check('Says so when the answer depends on the house', h == 'Bell Blvd' and 'Depends on the house' in g.inner_text('#gl'), g.inner_text('#gl'))
    bad = [u for u in asked if any(x in u.lower() for x in ('dunbar', 'bell%20blvd', 'bell blvd', 'bell+blvd'))]; check('No request ever contains the address or street', not bad, bad); check('No errors', not er, er); b.close()
print('FAILED: ' + ', '.join(fails) if fails else 'All passed'); sys.exit(bool(fails))
