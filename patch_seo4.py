s = open("build.py", encoding="utf-8").read()
old = '        content = e["content"]["$t"]\n'
new = old + '''        _rw = ROOT / "data" / "rewrites" / (Path(path).stem + ".html")
        if _rw.exists():
            _s = re.search(r'<div class="separator".*?</div>', content, flags=re.S) or re.search(r'<a[^>]+><img[^>]*></a>', content, flags=re.S)
            _img = _s.group(0) if _s else ""
            _body = _rw.read_text(encoding="utf-8")
            content = _body.replace("<!--IMG-->", _img) if "<!--IMG-->" in _body else _img + _body
'''
assert s.count(old) == 1, "NOT FOUND"
open("build.py", "w", encoding="utf-8").write(s.replace(old, new))
print("patched OK")
