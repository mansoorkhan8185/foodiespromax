#!/usr/bin/env python3
"""Builds the Foodies Pro Max static site from data/blogger-feed.json. Output: _site/"""
import json, re, html, shutil, math, datetime, urllib.parse
from pathlib import Path
import seo

ROOT = Path(__file__).parent
OUT = ROOT / "_site"
CFG = json.load(open(ROOT / "config.json"))
SITE = CFG["site_url"].rstrip("/")
esc = html.escape

IMG_RE = re.compile(r'(https://blogger\.googleusercontent\.com/img/[^"\s]+?)/(?:s|w)\d+[^/"\s]*/([^"/\s]+)')
try: IMGMAP = json.load(open(ROOT / "data" / "images.json"))
except Exception: IMGMAP = {}

def loc(url, kind="full"):
    """Return the local mirrored copy of a Blogger image if it was downloaded by mirror_images.py."""
    m = IMG_RE.match(url or "")
    if m and m.group(1) in IMGMAP: return IMGMAP[m.group(1)][kind]
    return url

def localize(html_text):
    def r(m):
        return IMGMAP[m.group(1)]["full"] if m.group(1) in IMGMAP else m.group(0)
    return IMG_RE.sub(r, html_text)

def strip_tags(s): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()

def load_posts():
    feed = json.load(open(ROOT / "data" / "blogger-feed.json"))["feed"]["entry"]
    posts = []
    for e in feed:
        href = next(l["href"] for l in e["link"] if l["rel"] == "alternate")
        path = urllib.parse.urlparse(href).path
        content = e["content"]["$t"]
        _rw = ROOT / "data" / "rewrites" / (Path(path).stem + ".html")
        if _rw.exists():
            _s = re.search(r'<div class="separator".*?</div>', content, flags=re.S) or re.search(r'<a[^>]+><img[^>]*></a>', content, flags=re.S)
            _img = _s.group(0) if _s else ""
            _body = _rw.read_text(encoding="utf-8")
            content = _body.replace("<!--IMG-->", _img) if "<!--IMG-->" in _body else _img + _body
        _rw = ROOT / "data" / "rewrites" / (Path(path).stem + ".html")
        if _rw.exists():
            _s = re.search(r'<div class="separator".*?</div>', content, flags=re.S) or re.search(r'<a[^>]+><img[^>]*></a>', content, flags=re.S)
            _img = _s.group(0) if _s else ""
            _body = _rw.read_text(encoding="utf-8")
            content = _body.replace("<!--IMG-->", _img) if "<!--IMG-->" in _body else _img + _body
        m = re.search(r'<a[^>]+href="(https://blogger\.googleusercontent\.com[^"]+)"', content) or re.search(r'<img[^>]+src="([^"]+)"', content)
        big = m.group(1) if m else ""
        im = re.search(r'<img[^>]+src="([^"]+)"', content)
        thumb = im.group(1) if im else big
        text = strip_tags(re.sub(r"<(script|style)[^>]*>.*?</\1>", "", content, flags=re.S))
        first_p = next((strip_tags(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", content, flags=re.S) if len(strip_tags(p)) > 60), text[:200])
        desc = first_p[:157].rsplit(" ", 1)[0] + "..." if len(first_p) > 160 else first_p
        full_img = loc(big or thumb, "full"); card_img = loc(thumb or big, "card")
        if full_img.startswith("/"): full_img = SITE + full_img
        posts.append(dict(title=html.unescape(e["title"]["$t"]), path=path, date=e["published"]["$t"][:10], updated=e["updated"]["$t"][:10],
                          labels=[c["term"] for c in e.get("category", [])], content=content, image=full_img, thumb=card_img, desc=desc, words=len(text.split())))
    for f in sorted((ROOT / "data" / "posts").glob("*.json")) if (ROOT / "data" / "posts").exists() else []:
        d = json.load(open(f, encoding="utf-8")); dt = d["date"]
        img = SITE + d["image"]
        body = d["html"].replace("<!--IMG-->", f'<div class="separator"><img src="{d["image"]}" alt="{esc(d.get("image_alt", d["title"]))}"></div>')
        # related posts (same label first)
        rel = [q for q in posts if set(q["labels"]) & set(d["labels"])][:3] or posts[:3]
        body += "<h2>More recipes you may like</h2><ul>" + "".join(f'<li><a href="{q["path"]}">{esc(q["title"])}</a></li>' for q in rel) + "</ul>"
        text = strip_tags(body)
        first_p = next((strip_tags(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", body, flags=re.S) if len(strip_tags(x)) > 60), text[:150])
        posts.append(dict(title=d["title"], path=f"/{d['slug']}/", date=dt, updated=d.get("updated", dt), labels=d["labels"],
                          content=body, image=img, thumb=d["thumb"], desc=first_p[:157], words=len(text.split())))
    posts.sort(key=lambda p: p["date"], reverse=True)
    return posts

def clean_content(c, title=""):
    c = re.sub(r"<h2[^>]*>(\s|<br\s*/?>|&nbsp;)*</h2>", "", c)
    c = c.replace('border="0"', "")
    n = {"i": 0}
    def img(m):
        n["i"] += 1
        tag = re.sub(r'\s(style|loading|decoding)="[^"]*"', "", m.group(0))
        tag = seo.fix_alt(tag, title, n["i"])
        extra = ' decoding="async" fetchpriority="high"' if n["i"] == 1 else ' loading="lazy" decoding="async"'
        return tag[:-1].rstrip(" /") + extra + ">"
    c = seo.add_ids(c)
    return localize(re.sub(r"<img\b[^>]*>", img, c))

CSS = """:root{--bg:#fffaf5;--card:#fff;--ink:#241a14;--mute:#6b5d54;--line:#eadfd5;--acc:#c2410c;--acc2:#9a3412;--chip:#fff1e6}
@media(prefers-color-scheme:dark){:root{--bg:#17110d;--card:#211812;--ink:#f3e9e1;--mute:#b7a79b;--line:#35291f;--acc:#fb923c;--acc2:#fdba74;--chip:#2c1f16}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.7 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif}
a{color:var(--acc)}img{max-width:100%;height:auto}.w{max-width:1040px;margin:0 auto;padding:0 16px}
header.top{background:var(--card);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:5}
header.top .w{display:flex;align-items:center;gap:14px;flex-wrap:wrap;padding-top:10px;padding-bottom:10px}
.logo{font-weight:800;font-size:22px;text-decoration:none;color:var(--ink)}.logo b{color:var(--acc)}
nav.m{display:flex;gap:4px 14px;flex-wrap:wrap;margin-left:auto}nav.m a{color:var(--ink);text-decoration:none;font-size:15px;font-weight:600}nav.m a:hover{color:var(--acc)}
.hero{padding:34px 0 8px}.hero h1{font-size:clamp(28px,5vw,42px);line-height:1.15;margin:0 0 8px}.hero p{color:var(--mute);margin:0 0 16px;max-width:60ch}
form.s{display:flex;gap:8px;max-width:520px}form.s input{flex:1;min-width:0;padding:12px 14px;border:1px solid var(--line);border-radius:12px;background:var(--card);color:var(--ink);font:inherit}
form.s button{background:var(--acc);color:#fff;border:0;border-radius:12px;padding:12px 18px;font:inherit;font-weight:700;cursor:pointer}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}.chips a{background:var(--chip);color:var(--acc2);border-radius:999px;padding:5px 13px;font-size:14px;text-decoration:none;font-weight:600}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:18px;margin:18px 0 28px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden;display:flex;flex-direction:column}
.card img{width:100%;aspect-ratio:4/3;object-fit:cover;display:block;background:var(--chip)}.card .b{padding:12px 14px 16px}
.card h3{font-size:18px;line-height:1.3;margin:0 0 6px}.card h3 a{color:var(--ink);text-decoration:none}.card h3 a:hover{color:var(--acc)}
.meta{color:var(--mute);font-size:14px}.card p{margin:6px 0 0;font-size:15px;color:var(--mute)}
h2.sec{font-size:24px;margin:26px 0 4px}
article.post{max-width:760px;margin:0 auto;padding:18px 0 40px}article.post h1{font-size:clamp(28px,5vw,40px);line-height:1.2;margin:.2em 0}
.bc{font-size:14px;color:var(--mute)}.bc a{color:var(--mute)}
.post .c img{border-radius:10px;display:block;margin:12px auto}.post .c h2{font-size:26px;margin:1.6em 0 .3em}.post .c h3{font-size:21px;margin:1.4em 0 .2em}
.post .c .separator{text-align:center!important}.post .c ul,.post .c ol{padding-left:22px}.post .c li{margin:.25em 0}
.note{background:var(--chip);border-radius:12px;padding:12px 16px;font-size:15px;color:var(--mute);margin:24px 0}
.pager{display:flex;gap:10px;justify-content:center;margin:10px 0 30px}.pager a,.pager span{padding:8px 14px;border:1px solid var(--line);border-radius:10px;text-decoration:none;background:var(--card)}.pager .on{background:var(--acc);color:#fff;border-color:var(--acc)}
footer{border-top:1px solid var(--line);background:var(--card);margin-top:30px;padding:24px 0;font-size:15px;color:var(--mute)}footer a{color:var(--mute);margin-right:14px}
.page{max-width:760px;margin:0 auto;padding:24px 0 40px}.page h1{font-size:34px}.page h2{margin-top:1.6em}
"""

def head(title, desc, path, image="", typ="website", noindex=False, ld=None):
    url = SITE + path
    ads = f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={CFG["adsense_client"]}" crossorigin="anonymous"></script>' if CFG["adsense_client"] else ""
    if CFG["adsense_client"]: ads = f'<meta name="google-adsense-account" content="{CFG["adsense_client"]}">' + ads
    if CFG.get("ga_id"): ads += f'<script async src="https://www.googletagmanager.com/gtag/js?id={CFG["ga_id"]}"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag("js",new Date());gtag("config","{CFG["ga_id"]}");</script>'
    robots = "noindex,follow" if noindex else "index,follow,max-image-preview:large"
    img = f'<meta property="og:image" content="{esc(image)}"><meta name="twitter:image" content="{esc(image)}">' if image else ""
    ldh = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in (ld or []))
    full = title if CFG["name"] in title else f'{title} | {CFG["name"]}'
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{esc(full)}</title><meta name="description" content="{esc(desc)}"><link rel="canonical" href="{esc(url)}"><meta name="robots" content="{robots}">'
            f'<meta property="og:type" content="{typ}"><meta property="og:site_name" content="{esc(CFG["name"])}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{esc(url)}">{img}<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{esc(title)}"><meta name="twitter:description" content="{esc(desc)}"><meta property="og:locale" content="en_US"><meta name="theme-color" content="#c2410c">'
            f'<link rel="alternate" type="application/rss+xml" title="{esc(CFG["name"])}" href="{SITE}/feed.xml"><link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="/style.css">{ads}{ldh}</head><body>')

HDR = '<header class="top"><div class="w"><a class="logo" href="/">Foodies <b>Pro Max</b></a><nav class="m"><a href="/">Home</a><a href="/categories/">Categories</a><a href="/ai-voice/">AI Voice Studio</a><a href="/about/">About</a><a href="/contact/">Contact</a></nav></div></header>'
def footer():
    return (f'<footer><div class="w"><p><a href="/">Home</a><a href="/categories/">Categories</a><a href="/ai-voice/">AI Voice Studio</a><a href="/about/">About</a><a href="/contact/">Contact</a><a href="/privacy-policy/">Privacy Policy</a><a href="/terms/">Terms</a><a href="/editorial-policy/">Editorial Policy</a><a href="/disclaimer/">Disclaimer</a></p>'
            f'<p>&copy; {datetime.date.today().year} {esc(CFG["name"])}. Recipes by {esc(CFG["author"])}. All recipes are halal-friendly: no pork, no alcohol.</p></div></footer></body></html>')

def card(p):
    return (f'<article class="card"><a href="{p["path"]}"><img src="{esc(p["thumb"])}" alt="{esc(p["title"])}" loading="lazy" decoding="async"></a>'
            f'<div class="b"><h3><a href="{p["path"]}">{esc(p["title"])}</a></h3><div class="meta">{p["date"]} &middot; {max(1, round(p["words"]/200))} min read</div><p>{esc(p["desc"][:110])}...</p></div></article>')

REDIRECTS = []
def write(path, content):
    if path.endswith("/"): path += "index.html"
    f = OUT / path.lstrip("/")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(content, encoding="utf-8")

def lab_url(l): return "/search/label/" + urllib.parse.quote(l)

def build():
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir()
    posts = load_posts()
    labels = {}
    for p in posts:
        for l in p["labels"]: labels.setdefault(l, []).append(p)
    top = sorted(labels.items(), key=lambda t: (-len(t[1]), t[0].lower()))
    FTR = footer(); urls = [(SITE + "/ai-voice/", datetime.date.today().isoformat())]
    org = {"@type": "Organization", "name": CFG["name"], "url": SITE + "/"}

    for p in posts:
        rel = sorted((q for q in posts if q is not p), key=lambda q: (len(set(q["labels"]) & set(p["labels"])), q["date"]), reverse=True)[:3]
        chips = "".join(f'<a href="{lab_url(l)}">{esc(l)}</a>' for l in p["labels"][:8])
        ld = [{"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"][:110], "description": p["desc"], "image": [p["image"]] if p["image"] else [],
               "datePublished": p["date"], "dateModified": p["updated"], "author": {"@type": "Person", "name": CFG["author"], "url": SITE + "/about/"},
               "publisher": org, "mainEntityOfPage": SITE + p["path"], "keywords": ", ".join(p["labels"][:10])},
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
                  {"@type": "ListItem", "position": 2, "name": "Recipes", "item": SITE + "/categories/"},
                  {"@type": "ListItem", "position": 3, "name": p["title"], "item": SITE + p["path"]}]}]
        _x = seo.post_ld(p, SITE, CFG); ld += _x; _has = any(i["@type"] == "Recipe" for i in _x)
        if not _has:
            _y = seo.h2_recipe(p, SITE, CFG); ld += _y; _has = bool(_y)
        ld += seo.extra_ld(p, SITE, CFG, _has)
        h = head(p["title"], p["desc"], p["path"], p["image"], "article", ld=ld) + HDR
        h += f'<main class="w"><article class="post"><nav class="bc"><a href="/">Home</a> / <a href="/categories/">Recipes</a> / {esc(p["title"][:60])}</nav><h1>{esc(p["title"])}</h1>'
        h += f'<div class="meta">By <a href="/about/">{esc(CFG["author"])}</a> &middot; {p["date"]} &middot; {max(1, round(p["words"]/200))} min read</div><div class="c">{clean_content(p["content"], p["title"])}</div>'
        h += f'<div class="chips">{chips}</div><div class="note">Measurements are for US and UK kitchens. All recipes are halal-friendly (no pork, no alcohol). Questions? <a href="/contact/">Contact us</a>.</div>'
        if rel: h += '<h2 class="sec">More recipes you may like</h2><div class="grid">' + "".join(card(q) for q in rel) + "</div>"
        write(p["path"], h + "</article></main>" + FTR)
        urls.append((SITE + p["path"], p["updated"]))
        if p["path"].count("/") == 2 and p["path"].endswith("/"):
            REDIRECTS.append(f'/{p["date"][:4]}/{p["date"][5:7]}/{p["path"].strip("/")}.html')

    pp = CFG["per_page"]; pages = max(1, math.ceil(len(posts) / pp))
    chips_top = "".join(f'<a href="{lab_url(l)}">{esc(l)}</a>' for l, v in top if len(v) >= CFG["label_index_min_posts"]) + '<a href="/categories/">All categories &rarr;</a>'
    for i in range(1, pages + 1):
        path = "/" if i == 1 else f"/page/{i}/"
        ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": CFG["name"], "url": SITE + "/", "potentialAction": {"@type": "SearchAction", "target": SITE + "/search/?q={q}", "query-input": "required name=q"}}] if i == 1 else None
        if i == 1: ld = (ld or []) + seo.home_ld(SITE, CFG)
        h = head(CFG["name"] + (f" - Page {i}" if i > 1 else " | " + CFG["tagline"]), CFG["description"], path, posts[0]["image"], ld=ld) + HDR + '<main class="w">'
        if i == 1:
            h += f'<section class="hero"><h1>{esc(CFG["tagline"])}</h1><p>{esc(CFG["description"])}</p><form class="s" action="/search/" method="get"><input name="q" type="search" placeholder="Search recipes, e.g. chicken, cake, rice" aria-label="Search"><button>Search</button></form><div class="chips">{chips_top}</div></section>'
        h += f'<h2 class="sec">{"Latest recipes" if i == 1 else "Recipes - page " + str(i)}</h2><div class="grid">' + "".join(card(p) for p in posts[(i - 1) * pp:i * pp]) + "</div>"
        if pages > 1:
            h += '<div class="pager">' + "".join((f'<span class="on">{n}</span>' if n == i else f'<a href="{"/" if n == 1 else f"/page/{n}/"}">{n}</a>') for n in range(1, pages + 1)) + "</div>"
        write(path, h + "</main>" + FTR)
        if i == 1: urls.append((SITE + path, posts[0]["updated"]))

    for l, ps in labels.items():
        index = len(ps) >= CFG["label_index_min_posts"]
        h = head(f"{l} Recipes", f"Browse {len(ps)} easy {l} recipes from {CFG['name']}: halal-friendly, with US and UK measurements and step-by-step instructions.", lab_url(l) + "/", ps[0]["image"], noindex=not index) + HDR
        h += f'<main class="w"><section class="hero"><nav class="bc"><a href="/">Home</a> / <a href="/categories/">Categories</a> / {esc(l)}</nav><h1>{esc(l)} recipes</h1></section><div class="grid">' + "".join(card(p) for p in ps) + "</div></main>" + FTR
        write(f"/search/label/{l}/index.html", h)
        if index: urls.append((SITE + lab_url(l) + "/", ps[0]["date"]))

    h = head("All Recipe Categories", "Browse all recipe categories: Pakistani, Indian, BBQ, cakes, quick dinners and more.", "/categories/") + HDR
    h += '<main class="w"><section class="hero"><h1>All recipe categories</h1></section><div class="chips">' + "".join(f'<a href="{lab_url(l)}">{esc(l)} ({len(v)})</a>' for l, v in top) + "</div>"
    h += '<h2 class="sec">All recipes</h2><ul>' + "".join(f'<li><a href="{p["path"]}">{esc(p["title"])}</a></li>' for p in posts) + "</ul></main>" + FTR
    write("/categories/index.html", h); urls.append((SITE + "/categories/", posts[0]["updated"]))

    write("/search-index.json", json.dumps([{"t": p["title"], "u": p["path"], "i": p["thumb"], "d": p["desc"][:120], "k": " ".join(p["labels"]).lower()} for p in posts], ensure_ascii=False))
    js = ("(async()=>{const q=(new URLSearchParams(location.search).get('q')||'').trim().toLowerCase();document.getElementById('q').value=q;if(!q)return;"
          "const d=await (await fetch('/search-index.json')).json();const w=q.split(/\\s+/);const m=d.filter(x=>w.every(k=>(x.t+' '+x.k+' '+x.d).toLowerCase().includes(k)));"
          "document.getElementById('n').textContent=m.length+' result(s) for \"'+q+'\"';const e=s=>s.replace(/[&<>\"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));"
          "document.getElementById('r').innerHTML=m.map(x=>'<article class=\"card\"><a href=\"'+x.u+'\"><img src=\"'+e(x.i)+'\" alt=\"'+e(x.t)+'\" loading=\"lazy\"></a><div class=\"b\"><h3><a href=\"'+x.u+'\">'+e(x.t)+'</a></h3><p>'+e(x.d)+'</p></div></article>').join('')})()")
    write("/search/index.html", head("Search Recipes", "Search all recipes on " + CFG["name"], "/search/", noindex=True) + HDR +
          '<main class="w"><section class="hero"><h1>Search recipes</h1><form class="s" action="/search/" method="get"><input id="q" name="q" type="search" placeholder="Search recipes"><button>Search</button></form></section><p class="meta" id="n"></p><div class="grid" id="r"></div></main><script>' + js + "</script>" + FTR)

    mail = CFG["email"]; today = datetime.date.today()
    A = esc(CFG["author"]); N = esc(CFG["name"])
    static = {
      "about": ("About", f"<h1>About {N}</h1><p>Hi, I am <b>{A}</b>. {N} shares authentic Pakistani and Indian recipes adapted for US and UK kitchens, with cup and gram measurements, clear steps and ingredients you can find in a normal supermarket.</p><p>Every recipe is <b>halal-friendly</b>: no pork and no alcohol. I cook these dishes for my own family first, so I only share what works: BBQ and kebabs, crispy chicken, rice dishes, cakes, quick 30 minute meals and restaurant-style favourites.</p><h2>What you will find here</h2><ul><li>Easy weeknight dinners for busy families</li><li>Bakery-style cakes and desserts</li><li>High-protein and budget-friendly meals</li><li>Step-by-step guides with time-saving tips</li></ul><p>Have a recipe request? <a href='/contact/'>Send me a message</a>.</p>"),
      "contact": ("Contact", f"<h1>Contact</h1><p>Questions, recipe requests or business enquiries? Email us at <a href='mailto:{mail}'>{mail}</a>. We usually reply within a few days.</p>"),
      "privacy-policy": ("Privacy Policy", f"<h1>Privacy Policy</h1><p>Last updated: {today:%B %d, %Y}.</p><p>{N} ({SITE}) respects your privacy. This page explains what information may be collected when you visit this website.</p><h2>Information we collect</h2><p>We do not ask you to create an account and we do not collect personal data through forms. Our hosting provider and advertising partners may record technical information such as your IP address, browser type and the pages you visit.</p><h2>Cookies and advertising</h2><p>We may use Google AdSense and other advertising partners to show ads. These partners, including Google, use cookies to serve ads based on your previous visits to this and other websites. You can opt out of personalised advertising at <a href='https://www.google.com/settings/ads' rel='nofollow noopener'>Google Ads Settings</a> or <a href='https://www.aboutads.info' rel='nofollow noopener'>aboutads.info</a>.</p><h2>Third-party links</h2><p>Our posts may link to other websites. We are not responsible for their privacy practices.</p><h2>Children</h2><p>This site is not directed to children under 13 and we do not knowingly collect their data.</p><h2>Contact</h2><p>For privacy questions, email <a href='mailto:{mail}'>{mail}</a>.</p>"),
      "disclaimer": ("Disclaimer", f"<h1>Disclaimer</h1><p>The recipes and information on {N} are shared for general cooking inspiration. Cooking times, oven temperatures and nutrition estimates can vary by equipment and ingredients. If you have allergies or a medical condition, please check every ingredient label and consult a professional where needed.</p><p>Some pages may show advertising or contain affiliate links. These help support the site at no extra cost to you.</p>"),
    }

    static["about"] = ("About", f"<h1>About {N}</h1><p>Hi, I am <b>{A}</b>, the person behind {N}. I started this website to share authentic Pakistani and Indian home cooking in a form that works in US and UK kitchens: cup and gram measurements, oven temperatures in both &deg;F and &deg;C, and ingredients you can buy in a normal supermarket.</p><h2>How the recipes are written</h2><p>Every recipe is written in plain English with a short direct answer at the top, a clear ingredient list, numbered steps, timings and practical tips. I explain why a step matters so a beginner can follow it. Read more on our <a href='/editorial-policy/'>editorial policy</a> page.</p><h2>Halal-friendly cooking</h2><p>All recipes on this site contain no pork and no alcohol, so they suit a halal kitchen.</p><h2>What you will find here</h2><ul><li>Easy weeknight dinners for busy families</li><li>BBQ, kebabs and crispy chicken</li><li>Bakery-style cakes and desserts</li><li>Rice dishes, stir-fries and quick 30 minute meals</li></ul><h2>Get in touch</h2><p>Have a recipe request, a correction or a business enquiry? Visit the <a href='/contact/'>contact page</a>.</p>")
    static["contact"] = ("Contact", f"<h1>Contact {N}</h1><p>We love hearing from readers. You can contact us for recipe questions, requests, corrections, copyright concerns or business enquiries.</p><p><b>Email:</b> <a href='mailto:{mail}'>{mail}</a></p><p><b>Website owner:</b> {A}</p><p><b>Response time:</b> we usually reply within 2 to 3 working days.</p><p>If you spot a mistake in a recipe, please tell us the recipe name and the step, and we will check and fix it.</p>")
    static["privacy-policy"] = ("Privacy Policy", f"<h1>Privacy Policy</h1><p>Last updated: {today:%B %d, %Y}.</p><p>{N} ({SITE}) is run by {A}. This policy explains what information is collected when you visit this website and how it is used.</p><h2>Information we collect</h2><p>We do not ask you to create an account and we do not collect personal information through forms. Like most websites, our hosting provider and our partners may automatically receive technical information such as your IP address, browser type, device type, referring page and pages visited.</p><h2>Cookies</h2><p>Cookies are small files stored on your device. We and our advertising partners use cookies and similar technologies to remember preferences, measure traffic and show ads.</p><h2>Advertising (Google AdSense and other partners)</h2><p>We use Google Analytics to understand how visitors use the site (pages viewed, country, device). It uses cookies and collects anonymous usage data. We use third-party advertising companies, including Google, to show ads on this website. Google, as a third-party vendor, uses cookies, including the DoubleClick cookie, to serve ads based on your visits to this and other websites. You can opt out of personalised advertising by visiting <a href='https://adssettings.google.com' rel='nofollow noopener'>Google Ads Settings</a> or <a href='https://www.aboutads.info' rel='nofollow noopener'>aboutads.info</a>. You can learn how Google uses data from sites that use its services at <a href='https://policies.google.com/technologies/partner-sites' rel='nofollow noopener'>policies.google.com/technologies/partner-sites</a>. Other ad partners may also use cookies in the same way.</p><h2>Visitors from the EEA, UK and Switzerland</h2><p>If you visit from the European Economic Area, the United Kingdom or Switzerland, you will be asked for your consent before personalised ads and non-essential cookies are used. You can change or withdraw your choice at any time using the privacy settings link shown on the site, or by clearing your browser cookies.</p><h2>Your rights</h2><p>Depending on where you live (for example under the GDPR, UK GDPR or the California CCPA), you may have the right to access, correct or delete personal data we hold about you, and to opt out of the sale or sharing of personal data. Contact us at <a href='mailto:{mail}'>{mail}</a> and we will respond.</p><h2>Third-party links</h2><p>Our posts may link to other websites. We are not responsible for their content or privacy practices.</p><h2>Children</h2><p>This site is not directed to children under 13 and we do not knowingly collect their data.</p><h2>Changes</h2><p>We may update this policy from time to time. The date at the top shows when it was last changed.</p><h2>Contact</h2><p>For privacy questions, email <a href='mailto:{mail}'>{mail}</a>.</p>")
    static["disclaimer"] = ("Disclaimer", f"<h1>Disclaimer</h1><p>The recipes and information on {N} are shared for general cooking inspiration and are not professional dietary or medical advice. Cooking times, oven temperatures and nutrition estimates can vary by equipment and ingredients. If you have allergies or a medical condition, please check every ingredient label and consult a qualified professional.</p><p>Some pages show advertising. If a page ever contains affiliate links, they are marked, and they help support the site at no extra cost to you.</p>")
    static["terms"] = ("Terms of Use", f"<h1>Terms of Use</h1><p>Last updated: {today:%B %d, %Y}.</p><p>By using {N} ({SITE}) you agree to these terms.</p><h2>Use of content</h2><p>All text, recipes and photos on this site are owned by {N} unless stated otherwise. You may share a link to any post and quote a short excerpt with a clear link back to the original. Please do not republish full recipes, photos or articles without written permission.</p><h2>No warranty</h2><p>We work hard to make every recipe accurate, but the information is provided as is. Results can vary and we are not liable for any loss or harm from using the content. See our <a href='/disclaimer/'>disclaimer</a>.</p><h2>Third-party content and ads</h2><p>The site may show ads and links to third-party websites. We do not control and are not responsible for them.</p><h2>Changes</h2><p>We may change these terms at any time. Contact: <a href='mailto:{mail}'>{mail}</a>.</p>")
    static["editorial-policy"] = ("Editorial Policy", f"<h1>Editorial Policy</h1><p>{N} publishes home-style recipes written by {A}. This page explains how our content is created and kept accurate.</p><h2>How we write recipes</h2><ul><li>Every recipe has a clear ingredient list, numbered steps, timings and tips.</li><li>Measurements are given for US and UK kitchens (cups, tablespoons, grams, &deg;F and &deg;C).</li><li>Recipes are halal-friendly: no pork and no alcohol.</li><li>We write in plain English and explain why a step matters.</li></ul><h2>Accuracy and updates</h2><p>We review posts regularly and update them when we find a mistake or a better method. Posts show their published and updated dates. To report a correction, email <a href='mailto:{mail}'>{mail}</a>.</p><h2>Advertising and independence</h2><p>Ads help pay for the website, but they never decide which recipes we publish or how we write them. Any sponsored or affiliate content would be clearly labelled.</p><h2>Images and sources</h2><p>Photos on the site are used for illustration of the recipe. If you believe an image or text infringes your copyright, contact us and we will review it promptly.</p>")
    for slug, (t, body) in static.items():
        write(f"/{slug}/index.html", head(t, seo.page_desc(slug, t, CFG), f"/{slug}/") + HDR + f'<main class="w"><div class="page">{body}</div></main>' + FTR)
        urls.append((SITE + f"/{slug}/", posts[0]["updated"]))

    for old in REDIRECTS:
        new = SITE + "/" + old.rsplit("/", 1)[1][:-5] + "/"
        write(old, f'<!doctype html><html><head><meta charset="utf-8"><title>Moved</title><link rel="canonical" href="{new}"><meta name="robots" content="noindex,follow"><meta http-equiv="refresh" content="0; url={new}"></head><body><p>This page moved to <a href="{new}">{new}</a>.</p></body></html>')
    write("/404.html", head("Page not found", "Page not found", "/404.html", noindex=True) + HDR + '<main class="w"><div class="page"><h1>Page not found</h1><p>Try searching for the recipe, or go back to the <a href="/">home page</a>.</p><form class="s" action="/search/" method="get"><input name="q" type="search" placeholder="Search recipes"><button>Search</button></form></div></main>' + FTR)
    items = "".join(f'<item><title>{esc(p["title"])}</title><link>{SITE}{p["path"]}</link><guid>{SITE}{p["path"]}</guid><pubDate>{datetime.datetime.strptime(p["date"], "%Y-%m-%d"):%a, %d %b %Y 00:00:00 +0000}</pubDate><description>{esc(p["desc"])}</description></item>' for p in posts[:20])
    write("/feed.xml", f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{esc(CFG["name"])}</title><link>{SITE}/</link><description>{esc(CFG["description"])}</description>{items}</channel></rss>')
    write("/sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{esc(u)}</loc><lastmod>{d}</lastmod></url>" for u, d in urls) + "</urlset>")
    write("/robots.txt", seo.robots(SITE)); write("/llms.txt", seo.llms(posts, top, SITE, CFG))
    if CFG["adsense_client"]:
        write("/ads.txt", f"google.com, {CFG['adsense_client'].replace('ca-pub-', 'pub-')}, DIRECT, f08c47fec0942fa0\n")
    write("/style.css", CSS)
    write("/favicon.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#c2410c"/><text x="32" y="44" font-size="34" text-anchor="middle" fill="#fff" font-family="Arial" font-weight="700">F</text></svg>')
    write("/CNAME", "www.foodiespromax.com\n"); write("/.nojekyll", "")
    if (ROOT / "images").exists(): shutil.copytree(ROOT / "images", OUT / "images")
    print(f"Built {len(posts)} posts, {len(labels)} label pages, {len(urls)} sitemap URLs -> {OUT}")

if __name__ == "__main__":
    build()
