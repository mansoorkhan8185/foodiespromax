s = open("build.py", encoding="utf-8").read()
old = '        _x = seo.post_ld(p, SITE, CFG); ld += _x; ld += seo.extra_ld(p, SITE, CFG, any(i["@type"] == "Recipe" for i in _x))'
new = ('        _x = seo.post_ld(p, SITE, CFG); ld += _x; _has = any(i["@type"] == "Recipe" for i in _x)\n'
       '        if not _has:\n'
       '            _y = seo.h2_recipe(p, SITE, CFG); ld += _y; _has = bool(_y)\n'
       '        ld += seo.extra_ld(p, SITE, CFG, _has)')
assert s.count(old) == 1, "NOT FOUND"
open("build.py", "w", encoding="utf-8").write(s.replace(old, new))
print("patched OK")
