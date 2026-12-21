#!/usr/bin/env python3
"""Collect savory nosalty.hu recipes by meal type (reggeli, ebéd, vacsora, desszert) into recipes.json.
Flags: gf/lf = on nosalty's gluten-/lactose-free lists, or ingredients contain no
gluten / dairy keywords. Stores only title, link, image URL, category, time."""
import json, re, time, sys, urllib.request, pathlib

BASE = "https://www.nosalty.hu"
MEALS = {"breakfast": ("/receptek/mikor/reggeli", 25), "lunch": ("/receptek/mikor/ebed", 30),
         "dinner": ("/receptek/mikor/vacsora", 30), "dessert": ("/receptek/fogas/desszert", 15)}
FLAG_LISTS = {"gf": "/receptek/kategoria/mentes-receptek/glutenmentes-receptek",
              "lf": "/receptek/kategoria/mentes-receptek/laktozmentes-receptek"}
OUT = pathlib.Path(__file__).parent.parent / "recipes.json"
UA = {"User-Agent": "Mozilla/5.0 (personal meal planner)"}
GLUTEN = re.compile(r"liszt|tészta|spagetti|penne|makaró|metélt|nokedli|galuska|kenyér|zsemle|kifli|bagett|panír|morzsa|búza|rozs|árpa|zab|kuszkusz|bulgur|tarhonya|szójaszósz|szója szósz|leveles|réteslap|tortilla|pita|lasagne|lasagna|gnocchi|ramen|pizza|sör|sütőpor|zsemlemorzsa|szeitán|gríz|kétszersült|keksz|piskóta|burgonyás tészta", re.I)
DAIRY = re.compile(r"tej|vaj\b|vajat|vajjal|tejszín|tejföl|sajt|túró|joghurt|kefir|mascarpone|ricotta|parmez|mozzarella|krémsajt|író|laktóz|sajtkrém|besamel", re.I)
SWEET = re.compile(r"torta|süti|sütemény|muffin|brownie|édes|desszert|fagylalt|krém(?!leves)|palacsinta|puding|piskóta|kalács|keksz|szelet|golyó|fánk|lekvár|csokolád|gyümölcs(?:kenyér|saláta)", re.I)

def get(url):
    time.sleep(1)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read().decode("utf8", "replace")

def listing(path, maxp):
    seen = []
    for p in range(1, maxp + 1):
        try: h = get(f"{BASE}{path}?page={p}")
        except Exception as e: print("stop", path, p, e); break
        urls = [u for u in dict.fromkeys(re.findall(r'"url":\s*"(https://www\.nosalty\.hu/recept/[^"?#]+)"', h)) if u not in seen]
        if not urls: break
        seen += urls; print(path, p, len(seen), flush=True)
    return seen

old = {r["url"]: r for r in json.loads(OUT.read_text())} if OUT.exists() else {}
listed = {k: set(listing(p, 60)) for k, p in FLAG_LISTS.items()}
todo = {}  # url -> meal
for meal, (path, mp) in MEALS.items():
    for u in listing(path, mp): todo.setdefault(u, meal)

out = []
for u, meal in todo.items():
    r = old.get(u)
    if not r or "ing" not in r:
        try:
            h = get(u)
            d = next(json.loads(m) for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S) if '"Recipe"' in m)
        except Exception as e:
            print("skip", u, e, flush=True); continue
        img = d.get("image"); img = img[0] if isinstance(img, list) else img
        if isinstance(img, dict): img = img.get("url")
        cat = d.get("recipeCategory", ""); cat = cat if isinstance(cat, str) else ", ".join(cat)
        ing = " | ".join(d.get("recipeIngredient", []))
        r = {"url": u, "title": d.get("name"), "image": img, "category": cat, "minutes": None,
             "ing": re.sub(r"[\d/.,]+", "", ing).lower(), "ing_gf": not GLUTEN.search(ing), "ing_lf": not DAIRY.search(ing)}
        m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?", d.get("totalTime", "") or "")
        if m and (m[1] or m[2]): r["minutes"] = int(m[1] or 0) * 60 + int(m[2] or 0)
    if meal in ("lunch", "dinner") and SWEET.search(f"{r['title']} {r['category']}"): continue
    r["meal"] = meal
    r["gf"] = u in listed["gf"] or r["ing_gf"]
    r["lf"] = u in listed["lf"] or r["ing_lf"]
    r["gf_certified"] = u in listed["gf"]
    out.append(r)
    if len(out) % 50 == 0: OUT.write_text(json.dumps(out, ensure_ascii=False, indent=0))
OUT.write_text(json.dumps(out, ensure_ascii=False, indent=0))
print(len(out), "recipes;", {m: sum(r["meal"] == m and r["gf"] for r in out) for m in MEALS}, "gf by meal")
