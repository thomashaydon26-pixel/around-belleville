"""'Which bin does it go in?': what people type must land in the right bin, and unknown things must not be guessed.   python tests/bins_test.py [folder]"""
import sys, json
from pathlib import Path
import site_test as T
from playwright.sync_api import sync_playwright
if len(sys.argv) > 1: T.O = Path(sys.argv[1])
SAY = {'pizza box': 'paper green', 'Greasy pizza box': 'green', 'paint': 'haz', 'paint cans': 'haz', 'batteries': 'haz', 'AA battery': 'haz', 'wrapping paper': 'paper trash', 'giftwrap': 'paper', 'christmas tree': 'yard trash', 'xmas tree': 'yard', 'turkey bones': 'green', 'turkey': 'green haz',
 'coffee cup': 'cont', 'Tim Hortons cups': 'cont', 'diaper': 'trash', 'diapers': 'trash', 'dog poop': 'trash', 'kitty litter': 'trash', 'mattress': 'pick', 'matress': 'pick', 'old fridge': 'pick', 'couch': 'pick', 'sofa': 'pick', 'needles': 'pharm', 'pills': 'pharm', 'old medicine': 'pharm', 'beer bottles': 'beer', 'wine bottle': 'beer', 'beer cans': 'beer',
 'light bulbs': 'haz', 'lightbulb': 'haz', 'propane tank': 'haz', 'tv': 'haz', 'computer': 'haz', 'cell phone': 'haz', 'styrofoam': 'cont', 'plastic bags': 'paper', 'bread bag': 'paper', 'milk bag': 'paper', 'egg carton': 'paper cont', 'egg shells': 'green', 'cooking oil': 'haz', 'bacon grease': 'haz', 'tires': 'ask', 'drywall': 'ask', 'broken glass': 'ask', 'christmas lights': 'ask', 'ashes': 'ask',
 'toothpaste tube': 'cont', 'tin foil': 'cont', 'soup can': 'cont', 'glass jar': 'cont', 'books': 'trash', 'toys': 'trash', 'leaves': 'yard', 'grass': 'yard', 'cardboard': 'paper', 'newspapers': 'paper', 'milk carton': 'cont', 'food scraps': 'green', 'leftovers': 'green', 'coffee grounds': 'green', 'microwave': 'pick', 'toilet': 'pick', 'toilet paper roll': 'paper', 'ribbon': 'trash', 'gasoline': 'haz', 'bbq': 'haz pick', 'shredded paper': 'paper', 'scrap metal': 'depot', 'chip bag': 'paper', 'bubble wrap': 'paper', 'grocery bags': 'paper', 'pop can': 'cont', 'tinfoil': 'cont', 'gift bag': 'paper', 'paper gift bag': 'paper', 'bows': 'trash', 'clothes': 'give', 'old clothes': 'give', 'winter coat': 'give', 'jeans': 'give', 'shoes': 'give', 'boots': 'give', 'toaster': 'give', 'kettle': 'give', 'vacuum': 'give', 'blender': 'give', 'coffee maker': 'give', 'small appliances': 'give', 'mug': 'give ask', 'bath towels': 'give', 'towels': 'green give', 'flea collar': 'haz', 'shoe polish': 'haz', 'laundry detergent': 'haz', 'laundry jug': 'cont', 'driveway sealer': 'haz', 'scrap wood': 'pick', 'used tissues': 'ask', 'kleenex': 'ask', 'snack wrapper': 'paper', 'eggs': 'green', 'cigarette butts': 'NEAR', 'car seat': 'NEAR', 'coffee pods': 'NEAR', 'wine cork': 'NEAR', 'dryer lint': 'NEAR', 'garbage': 'NONE', 'recycling': 'NONE', 'blue box': 'NONE', 'dead body': 'NONE', 'uranium': 'NONE', '<img src=x onerror=alert(1)>': 'NONE', '...': 'NONE'}
def main():
    K = {v[0]: k for k, v in json.loads((T.O / 'bins.json').read_text())['kind'].items()}
    with sync_playwright() as p:
        b = p.chromium.launch(); g = T.page(b, 390, 800, phone=True); g.fill('#ha', '24 Dunbar St'); g.keyboard.press('Enter'); g.wait_for_timeout(700)
        g.click('.binb'); g.wait_for_timeout(500); T.check('The button in the garbage tile opens it, with common items to tap', g.is_visible('#bnq') and g.locator('.bnc button').count() == 6)
        for q, want in SAY.items():
            g.fill('#bnq', q); g.wait_for_timeout(30); r = [(li.locator('h3').inner_text(), K[li.locator('b').inner_text()]) for li in g.locator('.bnl li').all()]
            top = {k for _, k in r[:3]}; nr = g.locator('.bnr').count(); ok = (not r) if want == 'NONE' else bool(nr) if want == 'NEAR' else not nr and bool(r) and (r[0][1] in want.split() and set(want.split()) <= {k for _, k in r}) if want else True
            print('   ', q, '->', r or 'not listed') if '-v' in sys.argv or not want else None; T.check(f'"{q}"', ok, r)
        g.fill('#bnq', 'bows'); T.check('A whole-word match hides look-alikes such as toilet bowl', g.locator('.bnl li').count() == 1)
        g.fill('#bnq', ''); g.click('.bnc button'); T.check('Tapping a common item shows its answer', g.locator('.bnl li').count() >= 1)
        T.check('Nothing sticks out sideways and nothing broke', g.evaluate("document.getElementById('dlg').scrollWidth-document.getElementById('dlg').clientWidth") <= 0 and not g.errors, g.errors)
        T.S['fail'] = 'bins.json'; g = T.page(b, 390, 800, phone=True); g.fill('#ha', '24 Dunbar St'); g.keyboard.press('Enter'); g.wait_for_timeout(700); g.click('.binb'); g.wait_for_timeout(4500); T.check('If the list will not load, it gives the phone number', '613-967-3275' in g.inner_text('#bno')); b.close()
    print('\nAll bin tests passed' if not T.fails else f'\n{len(T.fails)} FAILED'); sys.exit(bool(T.fails))
if __name__ == '__main__': main()
