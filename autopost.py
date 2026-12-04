#!/usr/bin/env python3
"""Daily auto-poster for Foodies Pro Max.
Writes data/posts/<slug>.json + images/new/<slug>*.jpg. Env: GEMINI_API_KEY, CF_ACCOUNT_ID, CF_API_TOKEN, COUNT (default random 2-3), DRY_RUN."""
import os, re, json, random, base64, io, datetime, html, sys, time, urllib.request, urllib.error
from pathlib import Path
ROOT = Path(__file__).parent
import build

KEY = os.environ.get("GEMINI_API_KEY", "").strip().strip("\"'")
CF_ACC = os.environ.get("CF_ACCOUNT_ID", "").strip(); CF_TOK = os.environ.get("CF_API_TOKEN", "").strip()
MODELS = [m for m in [os.environ.get("GEMINI_MODEL"), "gemini-3.8-flash", "gemini-flash-latest", "gemini-flash-lite-latest"] if m]
CATS = ["Chicken Recipes", "Beef Recipes", "Rice & Biryani", "Curries", "BBQ & Kebabs", "Breads & Parathas", "Breakfast", "Snacks & Starters", "Desserts & Sweets", "Quick Meals", "Soups & Drinks"]
RESERVED = {"about", "contact", "privacy-policy", "disclaimer", "terms", "editorial-policy", "categories", "search", "page", "images", "feed", "sitemap", "robots", "llms", "2026", "2027"}
BANNED = re.compile(r"\b(pork|bacon|ham|lard|prosciutto|pepperoni|wine|beer|rum|vodka|whisk(?:e)?y|brandy|bourbon|mirin|sake|liqueur|gelatin|as an ai|language model)\b", re.I)

def gemini(prompt, tries=3):
    last = None
    for model in MODELS:
        for t in range(tries):
            body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                               "generationConfig": {"responseMimeType": "application/json", "temperature": 0.8}}).encode()
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={KEY}", body, {"Content-Type": "application/json"})
            try:
                d = json.load(urllib.request.urlopen(req, timeout=90))
                txt = d["candidates"][0]["content"]["parts"][0]["text"].strip()
                txt = re.sub(r"^```(?:json)?|```$", "", txt).strip()
                return json.loads(txt)
            except urllib.error.HTTPError as e:
                last = f"{model} HTTP {e.code}"
                if e.code in (404, 400): break
                time.sleep(5 * (t + 1))
            except Exception as e:
                last = f"{model} {e}"; time.sleep(3)
    raise RuntimeError("Gemini failed: " + str(last))

def norm(t): return set(re.findall(r"[a-z]{3,}", t.lower())) - {"recipe", "easy", "best", "how", "make", "the", "with", "and", "for", "homemade", "quick"}

def topics(existing, n):
    titles = "\n".join("- " + p["title"] for p in existing)
    cats = ", ".join(random.sample(CATS, min(n + 2, len(CATS))))
    prompt = f"""You are the editor of Foodies Pro Max, a recipe website with halal-friendly Pakistani and Indian recipes adapted for US and UK home cooks (no pork, no alcohol).
Existing posts (do NOT repeat or closely overlap any of them):
{titles}

Suggest {n} NEW single-recipe blog post topics. Rules:
- Each is ONE specific dish people really search for on Google (long-tail, clear search intent, e.g. "Chicken Karahi Recipe (Restaurant Style, 30 Minutes)").
- Spread across these categories: {cats}.
- Mix classic desi dishes and desi-style family dinners. Realistic dishes only.
Return JSON: [{{"title": "...", "category": "one of: {', '.join(CATS)}", "cuisine": "Pakistani or Indian", "keyword": "main search phrase"}}]"""
    out = gemini(prompt)
    return out[:n] if isinstance(out, list) else []

def recipe(t, existing_links):
    prompt = f"""Write a complete, original, genuinely useful recipe blog post for Foodies Pro Max (author: Mansoor Khan, halal-friendly Pakistani and Indian recipes for US and UK kitchens).
Title: {t['title']}
Main keyword: {t.get('keyword', t['title'])}

STRICT RULES
- Halal only: NO pork, bacon, ham, lard, alcohol, wine, beer, mirin, sake, gelatin.
- Realistic, tested-style quantities. Give US cups/tbsp/tsp AND grams for key ingredients, and oven/stove temperatures in both °F and °C where used. Do not invent health claims, awards, or personal stories that cannot be verified. No fake "my grandmother" stories.
- SAFETY RULES: never suggest burning charcoal/coal smoking (dhungar), deep-frying tips without a safety note, or any risky technique. When blending hot sauce say to cool it for 10 minutes and vent the lid. Use consistent heat words (low, medium, medium-high, high) without mixing in temperatures that contradict them.
- The Total time must include marinating or resting time (if marinating is needed, mention the minimum time in the time line as part of Total time). Spice weights must be realistic (1 tsp ground spice is about 2-3 g).
- Do not make claims about health benefits, certifications or slaughter methods. Do not mention nutrition numbers.
- Write in plain, warm English. 900-1300 words. No emojis. No mention of AI.
- Use ONLY this HTML structure (no <h1>, no <html>/<body>, no inline styles, no images):
<!--IMG-->
<p>DIRECT ANSWER: one sentence, 100-150 characters, saying what the dish is and how long it takes.</p>
<p>Prep time: 15 minutes | Cook time: 30 minutes | Total time: 45 minutes | Serves: 4</p>
<p>Short intro paragraph (what it tastes like, why it works).</p>
<h2>Ingredients</h2>
<ul><li>...</li></ul>
<h2>Instructions</h2>
<ol><li>...</li></ol>
<h2>Tips for the Best Results</h2>
<ul><li>...</li></ul>
<h2>Variations and Serving Ideas</h2>
<p>...</p>
<h2>Storage and Reheating</h2>
<p>...</p>
<h2>Frequently Asked Questions</h2>
<h3>Question ending with a question mark?</h3>
<p>Helpful answer of at least 40 characters.</p>
(exactly 4 FAQ items, answering real questions people ask about this dish)
- Exactly ONE <ul> inside Ingredients and ONE <ol> inside Instructions (use <b>subheadings in <li> text if you need groups, no extra lists there). Each instruction step should be 1-3 sentences with times, heat levels and visual cues.
- Time line must keep exactly the format "Prep time: X minutes | Cook time: X minutes | Total time: X minutes | Serves: N".

Return JSON: {{"title": "final SEO title under 65 chars", "slug": "lowercase-hyphen-slug-max-60-chars", "html": "...", "image_prompt": "one sentence photo description of the finished dish, overhead food photography, natural light, on a rustic table", "tags": ["3 short lowercase tags"]}}"""
    return gemini(prompt)

def validate(r, existing):
    h = r.get("html", ""); errs = []
    plain = re.sub(r"<[^>]+>", " ", h) + " " + r.get("title", "")
    plain = re.sub(r"\b(?:no|without|free of|free from|never|avoid|skip|instead of|replace|substitute for|non)[ -]+(?:\w+[ ,/]+(?:or|and)[ ]+)?\w+", " ", plain, flags=re.I)
    bm = BANNED.search(plain)
    if bm: errs.append("banned word: " + bm.group(0))
    if "<h1" in h.lower(): errs.append("h1")
    if not re.fullmatch(r"[a-z0-9-]{5,70}", r.get("slug", "")): errs.append("slug")
    words = len(re.sub(r"<[^>]+>", " ", h).split())
    if words < 750: errs.append(f"short {words}")
    if h.count("<ul>") < 1 or h.count("<ol>") != 1: errs.append("lists")
    m = re.search(r"<p>(?!Prep time)(.*?)</p>", h, re.S)
    if not m or not (60 <= len(re.sub(r"<[^>]+>", "", m.group(1))) <= 160): errs.append("direct answer length")
    if not re.search(r"Prep time:\s*\d+.*Cook time:\s*\d+.*Total time:\s*\d+.*Serves:\s*\d+", h): errs.append("time line")
    faqs = re.findall(r"<h3>([^<]*\?)</h3>\s*<p>(.{40,}?)</p>", h, re.S)
    if len(faqs) < 4: errs.append("faq")
    if not re.search(r"<h2>Ingredients</h2>\s*<ul>", h) or not re.search(r"<h2>Instructions</h2>\s*<ol>", h): errs.append("sections")
    if r.get("slug") in RESERVED or any(p["path"].strip("/").rsplit("/", 1)[-1].replace(".html", "") == r.get("slug", "x") for p in existing): errs.append("slug exists")
    nt = norm(r.get("title", ""))
    for p in existing:
        o = norm(p["title"])
        if nt and o and len(nt & o) / len(nt | o) > 0.6: errs.append("too similar to " + p["title"]); break
    return errs

def image(prompt, slug):
    from PIL import Image
    body = json.dumps({"prompt": prompt + ", photorealistic, appetizing, sharp focus, no text, no watermark", "steps": 8}).encode()
    req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{CF_ACC}/ai/run/@cf/black-forest-labs/flux-1-schnell", body,
                                 {"Authorization": "Bearer " + CF_TOK, "Content-Type": "application/json"})
    d = json.load(urllib.request.urlopen(req, timeout=120))
    im = Image.open(io.BytesIO(base64.b64decode(d["result"]["image"]))).convert("RGB")
    out = ROOT / "images" / "new"; out.mkdir(parents=True, exist_ok=True)
    w = 1000; big = im.resize((w, round(im.height * w / im.width))); big.save(out / f"{slug}.jpg", "JPEG", quality=74, optimize=True, progressive=True)
    c = im.copy(); c.thumbnail((520, 520)); c.save(out / f"{slug}-card.jpg", "JPEG", quality=72, optimize=True, progressive=True)

def main():
    n = int(os.environ.get("COUNT") or random.choice([2, 3]))
    existing = build.load_posts(); made = 0
    if not KEY or not CF_ACC or not CF_TOK: print("Missing secrets (GEMINI_API_KEY, CF_ACCOUNT_ID, CF_API_TOKEN)"); sys.exit(1)
    try:
        image("a bowl of rice, food photography", "_preflight")
        for x in (ROOT / "images" / "new").glob("_preflight*"): x.unlink()
    except urllib.error.HTTPError as e:
        print(f"Cloudflare image check failed: HTTP {e.code}. Check CF_ACCOUNT_ID and that CF_API_TOKEN has Workers AI permission."); sys.exit(2)
    except Exception as e:
        print("Cloudflare image check failed:", e); sys.exit(2)
    start = time.time()
    cand = topics(existing, n + 2)
    for t in cand:
        if made >= n or time.time() - start > 900: break
        try:
            r = None
            for attempt in range(3):
                r = recipe(t, existing); errs = validate(r, existing)
                if not errs: break
                print("  retry:", t["title"], errs); r = None
            if not r: continue
            slug = r["slug"]
            image(r["image_prompt"], slug)
            today = datetime.date.today(); now = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
            cat = t.get("category") if t.get("category") in CATS else random.choice(CATS)
            post = dict(title=html.unescape(r["title"]).strip(), slug=slug, date=today.isoformat(), updated=today.isoformat(), published=now,
                        labels=[cat, t.get("cuisine", "Pakistani")] , tags=[x for x in r.get("tags", [])][:3], html=r["html"],
                        image=f"/images/new/{slug}.jpg", thumb=f"/images/new/{slug}-card.jpg", image_alt=r["title"])
            if os.environ.get("DRY_RUN"): print(json.dumps(post, indent=1)[:1500]); made += 1; continue
            d = ROOT / "data" / "posts"; d.mkdir(parents=True, exist_ok=True)
            (d / f"{slug}.json").write_text(json.dumps(post, ensure_ascii=False, indent=1), encoding="utf-8")
            existing.append(dict(title=post["title"], path=f"/{slug}/")); made += 1
            print("OK:", post["title"])
        except Exception as e:
            print("FAILED:", t.get("title"), e)
    print(f"Created {made} post(s)")
    sys.exit(0 if made else 1)

if __name__ == "__main__": main()
