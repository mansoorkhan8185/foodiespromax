import re, html, urllib.parse

def _txt(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()

def _section(content, kw):
    """List items under the first heading matching kw, until the next heading of same or higher level."""
    for m in re.finditer(r"<h([1-6])[^>]*>(.*?)</h\1>", content, flags=re.S | re.I):
        if re.search(kw, _txt(m.group(2)), re.I):
            lvl = int(m.group(1))
            seg = content[m.end():]
            for n in re.finditer(r"<h([1-6])[\s>]", seg, flags=re.I):
                if int(n.group(1)) <= lvl:
                    seg = seg[:n.start()]
                    break
            items = [_txt(x) for x in re.findall(r"<li[^>]*>(.*?)</li>", seg, flags=re.S | re.I)]
            items = [i for i in items if i]
            if items:
                return items
    return []

def _time(text, key):
    m = re.search(key + r"(?:\s*time)?\s*[:\-\u2013]\s*(?:(\d+)\s*(?:hours?|hrs?))?\s*(?:and\s*)?(?:(\d+)\s*(?:minutes?|mins?))?", text, re.I)
    if not m:
        return None
    h, mi = int(m.group(1) or 0), int(m.group(2) or 0)
    if not (h or mi):
        return None
    return "PT" + (f"{h}H" if h else "") + (f"{mi}M" if mi else "")

def _faq(c):
    qa = []
    hs = list(re.finditer(r"<h([2-6])[^>]*>(.*?)</h\1>", c, flags=re.S | re.I))
    for i, m in enumerate(hs):
        q = _txt(m.group(2))
        if q.endswith("?") and len(q) > 12:
            end = hs[i + 1].start() if i + 1 < len(hs) else len(c)
            a = _txt(c[m.end():end])
            if len(a) > 700:
                a = a[:700]
                if "." in a:
                    a = a[:a.rfind(".") + 1]
            if len(a) >= 40:
                qa.append((q, a))
    return qa[:10]

def post_ld(p, SITE, CFG):
    out = []
    c = p["content"]
    text = _txt(c)
    ing = _section(c, r"ingredient")
    steps = _section(c, r"instruction|method|direction|how to (make|cook|prepare)|preparation|steps")
    if len(ing) >= 3 and len(steps) >= 2 and p["image"]:
        r = {"@context": "https://schema.org", "@type": "Recipe", "name": p["title"], "description": p["desc"],
             "image": [p["image"]], "author": {"@type": "Person", "name": CFG["author"], "url": SITE + "/about/"},
             "datePublished": p["date"], "keywords": ", ".join(p["labels"][:10]),
             "recipeIngredient": ing,
             "recipeInstructions": [{"@type": "HowToStep", "text": s} for s in steps]}
        cuisine = next((l for l in p["labels"] if l.lower() in ("pakistani", "indian", "desi")), None)
        if cuisine:
            r["recipeCuisine"] = cuisine
        for k, key in (("prepTime", r"Prep(?:aration)?"), ("cookTime", r"Cook(?:ing)?"), ("totalTime", r"Total")):
            d = _time(text, key)
            if d:
                r[k] = d
        y = re.search(r"(?:Serves|Servings|Yield)\s*[:\-\u2013]?\s*(\d+)", text, re.I)
        if y:
            r["recipeYield"] = y.group(1) + " servings"
        out.append(r)
    qa = _faq(c)
    if len(qa) >= 2:
        out.append({"@context": "https://schema.org", "@type": "FAQPage",
                    "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]})
    return out

def home_ld(SITE, CFG):
    return [{"@context": "https://schema.org", "@type": "Organization", "name": CFG["name"], "url": SITE + "/",
             "email": CFG["email"], "description": CFG["description"]}]

def fix_alt(tag, title, n):
    m = re.search(r'\salt="([^"]*)"', tag)
    if m and m.group(1).strip():
        return tag
    tag = re.sub(r'\salt="[^"]*"', "", tag)
    alt = html.escape(title + ("" if n == 1 else f" - photo {n}"), quote=True)
    return tag[:-1].rstrip(" /") + f' alt="{alt}">'

def page_desc(slug, t, CFG):
    n, a = CFG["name"], CFG["author"]
    d = {"about": f"About {n}: authentic Pakistani and Indian recipes for US and UK kitchens, cooked and tested by {a}. Halal-friendly with clear measurements.",
         "contact": f"Contact {n} for recipe requests, questions, feedback and collaborations.",
         "privacy-policy": f"Privacy policy of {n}: what data is collected, cookies and Google AdSense advertising.",
         "disclaimer": f"Disclaimer for {n}: recipe, nutrition and allergy information and advertising disclosure."}
    return d.get(slug, f"{t} - {n}")

def robots(SITE):
    bots = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User",
            "PerplexityBot", "Google-Extended", "Applebot-Extended"]
    s = "User-agent: *\nAllow: /\n\n"
    s += "".join(f"User-agent: {b}\nAllow: /\n\n" for b in bots)
    return s + f"Sitemap: {SITE}/sitemap.xml\n"

def llms(posts, top, SITE, CFG):
    s = f"# {CFG['name']}\n\n> {CFG['description']}\n\n## Key pages\n"
    s += f"- [All categories]({SITE}/categories/): every recipe category\n- [About]({SITE}/about/): who writes these recipes\n- [Contact]({SITE}/contact/): {CFG['email']}\n\n## Categories\n"
    for l, v in top[:15]:
        if len(v) >= CFG["label_index_min_posts"]:
            s += f"- [{l}]({SITE}/search/label/{urllib.parse.quote(l)}/): {len(v)} recipes\n"
    s += "\n## Latest recipes\n"
    for p in posts[:40]:
        s += f"- [{p['title']}]({SITE}{p['path']}): {p['desc'][:140]}\n"
    return s

def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", _txt(t).lower()).strip("-")[:60]

def add_ids(c):
    return re.sub(r"<h3(?![^>]*\bid=)([^>]*)>(.*?)</h3>",
                  lambda m: f'<h3 id="{slug(m.group(2))}"{m.group(1)}>{m.group(2)}</h3>', c, flags=re.S)

def _lis(block):
    return [x for x in (_txt(i) for i in re.findall(r"<li[^>]*>(.*?)</li>", block, flags=re.S | re.I)) if x]

def extra_ld(p, SITE, CFG, has_recipe):
    if has_recipe or not p["image"]:
        return []
    c = p["content"]
    author = {"@type": "Person", "name": CFG["author"], "url": SITE + "/about/"}
    items = []
    for part in re.split(r"(?=<h3[^>]*>)", c)[1:]:
        hm = re.match(r"<h3[^>]*>(.*?)</h3>", part, flags=re.S)
        ul = re.search(r"<ul[^>]*>(.*?)</ul>", part, flags=re.S)
        ol = re.search(r"<ol[^>]*>(.*?)</ol>", part, flags=re.S)
        if not (hm and ul and ol):
            continue
        ing, st = _lis(ul.group(1)), _lis(ol.group(1))
        if len(ing) < 2 or len(st) < 2:
            continue
        raw = _txt(hm.group(1))
        name = re.sub(r"^\d+[\.\)]\s*", "", raw)[:110]
        items.append({"@type": "ListItem", "position": len(items) + 1, "item": {
            "@type": "Recipe", "name": name, "url": SITE + p["path"] + "#" + slug(hm.group(1)),
            "image": [p["image"]], "author": author, "datePublished": p["date"],
            "recipeIngredient": ing,
            "recipeInstructions": [{"@type": "HowToStep", "text": s} for s in st]}})
    if len(items) >= 2:
        return [{"@context": "https://schema.org", "@type": "ItemList", "name": p["title"],
                 "numberOfItems": len(items), "itemListElement": items}]
    ul = re.search(r"<ul[^>]*>(.*?)</ul>", c, flags=re.S)
    ol = re.search(r"<ol[^>]*>(.*?)</ol>", c, flags=re.S)
    if ul and ol:
        ing, st = _lis(ul.group(1)), _lis(ol.group(1))
        if len(ing) >= 3 and len(st) >= 2:
            return [{"@context": "https://schema.org", "@type": "Recipe", "name": p["title"], "description": p["desc"],
                     "image": [p["image"]], "author": author, "datePublished": p["date"],
                     "keywords": ", ".join(p["labels"][:10]), "recipeIngredient": ing,
                     "recipeInstructions": [{"@type": "HowToStep", "text": s} for s in st]}]
    return []

def _h2_block(c, kw):
    for m in re.finditer(r"<h2[^>]*>(.*?)</h2>", c, flags=re.S | re.I):
        if re.search(kw, _txt(m.group(1)), re.I):
            seg = c[m.end():]
            n = re.search(r"<h2[\s>]", seg, flags=re.I)
            return seg[:n.start()] if n else seg
    return ""

def h2_recipe(p, SITE, CFG):
    c = p["content"]
    ing_b = _h2_block(c, r"ingredient")
    st_b = _h2_block(c, r"instruction|method|direction|preparation")
    ing = _lis(ing_b)
    steps = _lis(st_b)
    if len(steps) < 2:
        steps = []
        for m in re.finditer(r"<h3[^>]*>(.*?)</h3>\s*(?:<p[^>]*>(.*?)</p>)?", st_b, flags=re.S | re.I):
            body = _txt(m.group(2) or "")
            if body:
                steps.append({"@type": "HowToStep", "name": _txt(m.group(1)), "text": body})
        if len(steps) < 2:
            return []
    else:
        steps = [{"@type": "HowToStep", "text": s} for s in steps]
    if len(ing) < 3 or not p["image"]:
        return []
    text = _txt(c)
    r = {"@context": "https://schema.org", "@type": "Recipe", "name": p["title"], "description": p["desc"],
         "image": [p["image"]], "author": {"@type": "Person", "name": CFG["author"], "url": SITE + "/about/"},
         "datePublished": p["date"], "keywords": ", ".join(p["labels"][:10]),
         "recipeIngredient": ing, "recipeInstructions": steps}
    m = re.search(r"(\d+)\s*minutes?", text, re.I)
    if m and int(m.group(1)) <= 180:
        r["totalTime"] = "PT" + m.group(1) + "M"
    return [r]
