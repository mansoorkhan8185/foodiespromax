s = open("build.py", encoding="utf-8").read()
def rep(old, new):
    global s
    assert s.count(old) == 1, "NOT FOUND (or duplicate): " + old[:70]
    s = s.replace(old, new)

rep('        ld += seo.post_ld(p, SITE, CFG)',
    '        _x = seo.post_ld(p, SITE, CFG); ld += _x; ld += seo.extra_ld(p, SITE, CFG, any(i["@type"] == "Recipe" for i in _x))')
rep('    return localize(re.sub(r"<img\\b[^>]*>", img, c))',
    '    c = seo.add_ids(c)\n    return localize(re.sub(r"<img\\b[^>]*>", img, c))')
open("build.py", "w", encoding="utf-8").write(s)
print("patched OK")
