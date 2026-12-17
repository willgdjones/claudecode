"""Match open tenders to nearby SME firms that already win the same kind of public work.

For each tender in out/shortlist.csv:
  - candidate firms = suppliers on past Find a Tender awards in the same service family
  - keep SMEs (large firms have their own bid teams) within MAX_MILES of the work
  - drop firms that already won this kind of work from this buyer (incumbents know about it)
Output: out/prospects.csv (one row per tender x firm), using postcodes.io for distances.
"""
import csv, glob, json, math, re, sys, urllib.request
from collections import defaultdict
from analyse import load, fam_of, norm_buyer, cpvs
from datetime import date, timedelta
MIN_DAYS = 21
STOP = set('the of and for to a in services service provision contract works work supply framework lot council college annual maintenance management'.split())

def words(x):
    return {w for w in re.findall(r'[a-z]{4,}', (x or '').lower()) if w not in STOP}


MAX_MILES = 60
PER_TENDER = 8
UA = {"User-Agent": "uk-tender-finder/0.1", "Content-Type": "application/json"}


def pc_norm(pc):
    pc = re.sub(r"\s+", "", (pc or "").upper())
    return pc if re.fullmatch(r"[A-Z]{1,2}\d[A-Z\d]?\d[A-Z]{2}", pc) else None


def geocode(pcs, cache_file="data/postcodes.json"):
    try: cache = json.load(open(cache_file))
    except Exception: cache = {}
    todo = [p for p in set(pcs) if p and p not in cache]
    for i in range(0, len(todo), 100):
        req = urllib.request.Request("https://api.postcodes.io/postcodes", headers=UA,
                                     data=json.dumps({"postcodes": todo[i:i + 100]}).encode())
        for res in json.load(urllib.request.urlopen(req, timeout=60))["result"]:
            r = res["result"]
            cache[res["query"]] = [r["latitude"], r["longitude"], r.get("admin_district")] if r else None
    json.dump(cache, open(cache_file, "w"))
    return cache


def miles(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 3959 * 2 * math.asin(math.sqrt(h))


def tender_postcode(r):
    t = r.get("tender") or {}
    for it in t.get("items") or []:
        for a in it.get("deliveryAddresses") or []:
            if pc_norm(a.get("postalCode")): return pc_norm(a["postalCode"])
    bid = (r.get("buyer") or {}).get("id")
    for p in r.get("parties") or []:
        if p.get("id") == bid or "buyer" in (p.get("roles") or []):
            if pc_norm((p.get("address") or {}).get("postalCode")): return pc_norm(p["address"]["postalCode"])
    return None


def main():
    awards = load("data/fts_awards*.jsonl")
    tenders = {r.get("tender", {}).get("title", "")[:120] + "|" + (r.get("buyer") or {}).get("name", ""): r
               for r in load("data/open_tenders_*.jsonl")}
    firms = {}                                   # key -> info
    wins = defaultdict(lambda: defaultdict(list))  # family -> firm key -> [(buyer, title)]
    for r in awards:
        t = r.get("tender") or {}
        f = fam_of(t)
        if not f: continue
        won = {s.get("id") for a in r.get("awards") or [] for s in a.get("suppliers") or []}
        for p in r.get("parties") or []:
            if p.get("id") not in won or "supplier" not in (p.get("roles") or []): continue
            key = (p.get("identifier") or {}).get("id") or re.sub(r"\W+", "", p["name"].lower())
            cp, ad, de = p.get("contactPoint") or {}, p.get("address") or {}, p.get("details") or {}
            info = firms.setdefault(key, {"name": p["name"], "company_no": "", "postcode": None, "email": "",
                                          "phone": "", "website": "", "scale": ""})
            info["company_no"] = info["company_no"] or (p.get("identifier") or {}).get("id") or ""
            info["postcode"] = info["postcode"] or pc_norm(ad.get("postalCode"))
            info["email"] = info["email"] or cp.get("email") or ""
            info["phone"] = info["phone"] or cp.get("telephone") or ""
            info["website"] = info["website"] or de.get("url") or ""
            info["scale"] = info["scale"] or de.get("scale") or ""
            wins[f][key].append((norm_buyer(r), (r.get("buyer") or {}).get("name"), t.get("title"), {c[:5] for c in cpvs(t)}, words(t.get('title')) | words(t.get('description'))))

    short = list(csv.DictReader(open("out/shortlist.csv")))
    tpc = {}
    for s in short:
        r = tenders.get(s["title"] + "|" + s["buyer"])
        tpc[s["url"]] = tender_postcode(r) if r else None
    geo = geocode([f["postcode"] for f in firms.values()] + list(tpc.values()))

    out = []
    cutoff = (date.today() + timedelta(days=MIN_DAYS)).isoformat()
    for s in short:
        if s["deadline"] < cutoff: continue
        r = tenders.get(s["title"] + "|" + s["buyer"]) or {}
        t_cpv = {c[:5] for c in cpvs(r.get("tender") or {})}
        t_words = words(s["title"]) | words((r.get("tender") or {}).get("description"))
        here = geo.get(tpc[s["url"]] or "")
        if not here or here[0] is None:
            print(f"no location for: {s['title'][:60]}", file=sys.stderr); continue
        b = re.sub(r"\W+", " ", s["buyer"].lower()).strip()
        cands = []
        for key, w in wins[s["family"]].items():
            fi = firms[key]
            if fi["scale"] == "large" or any(x[0] == b for x in w): continue
            loc = geo.get(fi["postcode"] or "")
            if not loc or loc[0] is None: continue
            d = miles(here, loc)
            rel = max(2 * bool(x[3] & t_cpv) + len(x[4] & t_words) / 4 for x in w)
            if d <= MAX_MILES and rel >= 2: cands.append((-rel, d, -len(w), key))
        for nrel, d, nw, key in sorted(cands)[:PER_TENDER]:
            fi = firms[key]
            ex = max(wins[s["family"]][key], key=lambda x: 2 * bool(x[3] & t_cpv) + len(x[4] & t_words) / 4)
            out.append({**{k: s[k] for k in ("title", "buyer", "family", "value_gbp", "deadline", "url")},
                        "tender_area": here[2], "firm": fi["name"], "company_no": fi["company_no"],
                        "firm_town": loc_name(geo, fi), "miles": round(d), "similar_wins": -nw,
                        "relevance": round(-nrel, 1), "example_win": f"{ex[2]} for {ex[1]}"[:160], "email": fi["email"], "phone": fi["phone"],
                        "website": fi["website"], "scale": fi["scale"]})
    with open("out/prospects.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    print(f"{len(out)} prospect rows, {len({o['firm'] for o in out})} firms, "
          f"{sum(bool(o['email']) for o in out)} with email", file=sys.stderr)


def loc_name(geo, fi):
    g = geo.get(fi["postcode"] or "")
    return g[2] if g else ""


if __name__ == "__main__":
    main()
