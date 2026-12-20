#!/usr/bin/env python3
"""Collect gluten-free / lactose-free recipe metadata from nosalty.hu into recipes.json.
Stores only title, link, image URL, category, time. Polite: 1 request/sec, incremental."""
import json, re, time, sys, urllib.request, pathlib

BASE = "https://www.nosalty.hu"
LISTS = {"gf": "/receptek/kategoria/mentes-receptek/glutenmentes-receptek",
         "lf": "/receptek/kategoria/mentes-receptek/laktozmentes-receptek"}
MAX_PAGES = int(sys.argv[1]) if len(sys.argv) > 1 else 40
OUT = pathlib.Path(__file__).parent.parent / "recipes.json"
UA = {"User-Agent": "Mozilla/5.0 (personal meal planner)"}

def get(url):
    time.sleep(1)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read().decode("utf8", "replace")

old = {r["url"]: r for r in json.loads(OUT.read_text())} if OUT.exists() else {}
flags = {}
for key, path in LISTS.items():
    for p in range(1, MAX_PAGES + 1):
        try:
            h = get(f"{BASE}{path}?page={p}")
        except Exception as e:
            print("stop", key, p, e); break
        urls = set(re.findall(r'"url":\s*"(https://www\.nosalty\.hu/recept/[^"?#]+)"', h))
        new = [u for u in urls if key not in flags.get(u, set())]
        if not urls or not new: break
        for u in urls: flags.setdefault(u, set()).add(key)
        print(key, p, len(urls))

out = []
for u, f in flags.items():
    r = old.get(u)
    if not r:
        try:
            h = get(u)
            d = next(json.loads(m) for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S) if '"Recipe"' in m)
        except Exception as e:
            print("skip", u, e); continue
        img = d.get("image"); img = img[0] if isinstance(img, list) else img
        if isinstance(img, dict): img = img.get("url")
        cat = d.get("recipeCategory", "")
        r = {"url": u, "title": d.get("name"), "image": img,
             "category": cat if isinstance(cat, str) else ", ".join(cat),
             "minutes": None}
        m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?", d.get("totalTime", "") or "")
        if m and (m[1] or m[2]): r["minutes"] = int(m[1] or 0) * 60 + int(m[2] or 0)
    r["gf"] = "gf" in f; r["lf"] = "lf" in f
    out.append(r)
OUT.write_text(json.dumps(out, ensure_ascii=False, indent=0))
print(len(out), "recipes;", sum(r["gf"] and r["lf"] for r in out), "both")
