import json, os, re, sys, html
a, n = int(sys.argv[1]), int(sys.argv[2])
d = json.load(open("data/blogger-feed.json"))["feed"]["entry"]
miss = []
for e in d:
    href = next(l["href"] for l in e["link"] if l["rel"] == "alternate")
    f = "_site/" + href.split("://", 1)[-1].split("/", 1)[-1]
    if os.path.exists(f) and '"@type": "Recipe"' not in open(f, encoding="utf-8").read():
        miss.append(e)
for e in miss[a:a+n]:
    href = next(l["href"] for l in e["link"] if l["rel"] == "alternate")
    c = e["content"]["$t"]
    c = re.sub(r"<(script|style|iframe)[^>]*>.*?</\1>", "", c, flags=re.S)
    c = re.sub(r"<h([1-6])[^>]*>", lambda m: "\n" + "#" * int(m.group(1)) + " ", c)
    c = re.sub(r"<li[^>]*>", "\n- ", c)
    c = re.sub(r"</(p|div|ul|ol)>|<br\s*/?>", "\n", c)
    c = html.unescape(re.sub(r"<[^>]+>", "", c))
    c = re.sub(r"\n\s*\n+", "\n", c).strip()
    print("=====", os.path.basename(href).replace(".html", ""))
    print("TITLE:", e["title"]["$t"])
    print("LABELS:", ", ".join(c2["term"] for c2 in e.get("category", [])))
    print(c[:5000])
