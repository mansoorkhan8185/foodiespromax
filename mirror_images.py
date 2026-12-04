#!/usr/bin/env python3
"""Downloads every Blogger-hosted image used by the posts into images/ and writes data/images.json.
Run once (Termux or any PC with internet), commit the images/ folder and data/images.json."""
import json, re, hashlib, urllib.request, sys, time
from pathlib import Path
ROOT = Path(__file__).parent
IMG_RE = re.compile(r'(https://blogger\.googleusercontent\.com/img/[^"\s]+?)/(?:s|w)\d+[^/"\s]*/([^"/\s]+)')
feed = json.load(open(ROOT / "data" / "blogger-feed.json"))["feed"]["entry"]
found = {}
for e in feed:
    for m in IMG_RE.finditer(e["content"]["$t"]): found[m.group(1)] = m.group(2)
(ROOT / "images").mkdir(exist_ok=True)
mp_path = ROOT / "data" / "images.json"
mp = json.load(open(mp_path)) if mp_path.exists() else {}
def get(url, dest):
    if dest.exists() and dest.stat().st_size > 2000: return True
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=60).read()
            if len(data) > 2000: dest.write_bytes(data); return True
        except Exception as ex: err = ex; time.sleep(2)
    print("FAILED", url[:90], err); return False
ok = 0
for key, fn in found.items():
    h = hashlib.sha1(key.encode()).hexdigest()[:12]
    ext = Path(fn).suffix.lower() if Path(fn).suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".gif") else ".jpg"
    full, card = ROOT / "images" / f"{h}{ext}", ROOT / "images" / f"{h}-m{ext}"
    if get(f"{key}/s1200/{fn}", full) and get(f"{key}/w520-h390-c/{fn}", card):
        mp[key] = {"full": f"/images/{h}{ext}", "card": f"/images/{h}-m{ext}"}; ok += 1
json.dump(mp, open(mp_path, "w"), indent=1)
print(f"Mirrored {ok} of {len(found)} images")
