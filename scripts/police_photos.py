"""Copies the photos police share with a request for help into public/ph/, so they always load.
Runs at every update and keeps only the photos of requests listed right now, so a photo leaves the site with its case.
They are never stored in the repository. If one cannot be copied, the page tries the police website instead."""
import json, re, shutil, urllib.request
from pathlib import Path
PUB = Path(__file__).resolve().parent.parent / 'public'; OUT = PUB / 'ph'
KIND = {b'\x89PNG': 'png', b'\xff\xd8\xff': 'jpg', b'RIFF': 'webp'}
def main():
    shutil.rmtree(OUT, ignore_errors=True); f = PUB / 'police.json'; d = json.loads(f.read_text()); n = 0
    for h in d.get('help', []):
        h.pop('s', None)
        for u in h['g'][:1]:
            if not u.startswith('https://www.bellevilleps.ca/wp-content/uploads/') or not re.fullmatch('[0-9a-f]{8}', h['id']): continue
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'YourBelleville/1.0 (community site; reads the daily briefs)'}), timeout=40) as r: b = r.read(4_000_001)
                e = next((v for k, v in KIND.items() if b.startswith(k)), None)
                if not e or len(b) > 4_000_000: raise ValueError('not a photo we can use')
                OUT.mkdir(exist_ok=True); (OUT / f"{h['id']}.{e}").write_bytes(b); h['s'] = f"ph/{h['id']}.{e}"; n += 1
            except Exception as x: print('PHOTO NOT COPIED:', h['id'], x)
    f.write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':'))); print(n, 'police photos copied')
if __name__ == '__main__': main()
