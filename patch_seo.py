s = open("build.py", encoding="utf-8").read()
def rep(old, new):
    global s
    assert s.count(old) == 1, "NOT FOUND (or duplicate): " + old[:70]
    s = s.replace(old, new)

rep(r'''from pathlib import Path
''', r'''from pathlib import Path
import seo
''')

rep(r'''<meta name="twitter:card" content="summary_large_image">''',
    r'''<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{esc(title)}"><meta name="twitter:description" content="{esc(desc)}"><meta property="og:locale" content="en_US"><meta name="theme-color" content="#c2410c">''')

rep(r'''        tag = re.sub(r'\s(style|loading|decoding)="[^"]*"', "", m.group(0))
''', r'''        tag = re.sub(r'\s(style|loading|decoding)="[^"]*"', "", m.group(0))
        tag = seo.fix_alt(tag, title, n["i"])
''')

rep(r'''def clean_content(c):''', r'''def clean_content(c, title=""):''')
rep(r'''{clean_content(p["content"])}''', r'''{clean_content(p["content"], p["title"])}''')

rep(r'''"name": p["title"], "item": SITE + p["path"]}]}]''',
    r'''"name": p["title"], "item": SITE + p["path"]}]}]
        ld += seo.post_ld(p, SITE, CFG)''')

rep(r'''        h = head(CFG["name"] + (f" - Page {i}"''',
    r'''        if i == 1: ld = (ld or []) + seo.home_ld(SITE, CFG)
        h = head(CFG["name"] + (f" - Page {i}"''')

rep(r'''f"{len(ps)} {l} recipes from {CFG['name']}."''',
    r'''f"Browse {len(ps)} easy {l} recipes from {CFG['name']}: halal-friendly, with US and UK measurements and step-by-step instructions."''')

rep(r'''f"{t} - {CFG['name']}"''', r'''seo.page_desc(slug, t, CFG)''')
rep(r'''urls.append((SITE + f"/{slug}/", today.isoformat()))''', r'''urls.append((SITE + f"/{slug}/", posts[0]["updated"]))''')

rep(r'''write("/robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")''',
    r'''write("/robots.txt", seo.robots(SITE)); write("/llms.txt", seo.llms(posts, top, SITE, CFG))''')

open("build.py", "w", encoding="utf-8").write(s)
print("patched OK")
