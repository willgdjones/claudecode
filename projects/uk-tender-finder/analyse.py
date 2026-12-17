"""Rank open UK tenders that are boring, subcontractable and historically under-bid.

Signal: Find a Tender award notices publish how many bids each lot received.
We compute, per (buyer, CPV family) and per CPV family, the share of competitive
awards that drew <=1 bid, then score currently open tenders against that.
"""
import csv, glob, json, re, sys
from collections import defaultdict
from datetime import datetime, timezone

# CPV prefixes for work a small firm can subcontract to local trades.
FAMILIES = {
    "9091": "Cleaning (offices, buildings, windows)",
    "9092": "Pest control / sanitation",
    "90690": "Graffiti removal",
    "9062": "Snow / ice clearing", "9063": "Snow / ice clearing",
    "9050": "Waste collection", "9051": "Waste collection", "9052": "Waste collection",
    "7731": "Grounds maintenance / landscaping", "7734": "Tree surgery",
    "798": "Printing", "2200": "Printed matter", "2290": "Printed matter",
    "45442": "Painting", "4544": "Painting / glazing",
    "45233221": "Road / car park line painting", "45233": "Car park & surfacing works",
    "45421": "Joinery", "45431": "Tiling", "45432": "Flooring",
    "50413": "Fire equipment servicing", "50750": "Lift maintenance",
    "5071": "Building M&E servicing", "5072": "Heating servicing", "5073": "Cooling servicing",
    "79710": "Security guarding", "98341140": "Caretaking",
    "98392": "Removals / relocation", "6310": "Storage / removals",
    "5552": "Catering", "79952": "Event services",
    "45261": "Roofing repairs", "45262": "Specialist building works",
    "45111": "Demolition / site clearance", "45342": "Fencing",
}


def family(cpv):
    for p in sorted(FAMILIES, key=len, reverse=True):
        if cpv and cpv.startswith(p):
            return FAMILIES[p]
    return None


def cpvs(t):
    out = []
    c = (t.get("classification") or {}).get("id")
    if c: out.append(c)
    for it in t.get("items") or []:
        for ac in it.get("additionalClassifications") or []:
            if ac.get("scheme") == "CPV": out.append(ac.get("id"))
    return out


def fam_of(t):
    for c in cpvs(t):
        f = family(c)
        if f: return f
    return None


def norm_buyer(r):
    return re.sub(r"\W+", " ", ((r.get("buyer") or {}).get("name") or "").lower()).strip()


def load(pattern):
    latest = {}
    for fn in glob.glob(pattern):
        for line in open(fn):
            try: r = json.loads(line)
            except ValueError: continue
            k = (r.get("_source"), r.get("ocid"))
            if k not in latest or r.get("date", "") >= latest[k].get("date", ""):
                latest[k] = r
    return list(latest.values())


def competition_tables(awards):
    by_bf = defaultdict(lambda: [0, 0]); by_f = defaultdict(lambda: [0, 0]); by_b = defaultdict(lambda: [0, 0])
    examples = defaultdict(list); global counts; counts = defaultdict(list)
    for r in awards:
        t = r.get("tender") or {}
        if t.get("procurementMethod") == "limited":   # direct awards: bid count meaningless
            continue
        f = fam_of(t)
        stats = [s for s in (r.get("bids") or {}).get("statistics", []) if s.get("measure") == "bids"]
        b = norm_buyer(r)
        for s in stats:
            low = int(s.get("value") or 0) <= 1
            for tab, key in ((by_bf, (b, f)), (by_f, f), (by_b, b)):
                tab[key][0] += low; tab[key][1] += 1
            counts[f].append(int(s.get("value") or 0))
            if f and low and len(examples[f]) < 8:
                val = ((r.get("awards") or [{}])[0].get("value") or {}).get("amount")
                examples[f].append((r["buyer"]["name"], t.get("title"), val))
    return by_bf, by_f, by_b, examples


def score_open(tenders, by_bf, by_f, by_b, vmin, vmax):
    now = datetime.now(timezone.utc).isoformat()
    rows = []
    for r in tenders:
        t = r.get("tender") or {}
        end = ((t.get("tenderPeriod") or {}).get("endDate") or "")
        if t.get("status") not in (None, "active") or not end or end < now:
            continue
        f = fam_of(t)
        if not f: continue
        val = (t.get("value") or {}).get("amount")
        if val is not None and not (vmin <= val <= vmax): continue
        b = norm_buyer(r)
        lb, nb = by_bf.get((b, f), (0, 0)); lf, nf = by_f.get(f, (0, 0)); lbb, nbb = by_b.get(b, (0, 0))
        # Bayesian-ish blend: family base rate, sharpened by buyer history.
        p_f = (lf + 1) / (nf + 5)
        p = (lb + 2 * p_f) / (nb + 2) if nb else ((lbb + 3 * p_f) / (nbb + 3) if nbb else p_f)
        price_w = None
        for lot in t.get("lots") or []:
            for c in (lot.get("awardCriteria") or {}).get("criteria") or []:
                if c.get("type") == "price":
                    try: price_w = float(re.sub(r"[^\d.]", "", c.get("description") or "") or "nan")
                    except ValueError: pass
        loc = ""
        for it in t.get("items") or []:
            for a in it.get("deliveryAddresses") or []:
                loc = loc or a.get("region") or a.get("postalCode") or ""
        url = (f"https://www.find-tender.service.gov.uk/Notice/{r['id']}" if r["_source"] == "fts"
               else f"https://www.contractsfinder.service.gov.uk/Notice/{r['ocid'].split('-', 2)[-1]}")
        rows.append({
            "score": round(p, 3), "family": f, "title": (t.get("title") or "")[:120],
            "buyer": (r.get("buyer") or {}).get("name"), "value_gbp": val, "deadline": end[:10],
            "region": loc, "price_weight_pct": price_w, "sme_suitable": (t.get("suitability") or {}).get("sme"),
            "buyer_family_history": f"{lb}/{nb} low-bid", "buyer_all_history": f"{lbb}/{nbb} low-bid", "family_history": f"{lf}/{nf} low-bid",
            "source": r["_source"], "url": url,
        })
    seen = set(); rows = [x for x in rows if not ((x["buyer"], x["title"]) in seen or seen.add((x["buyer"], x["title"])))]
    rows.sort(key=lambda x: (-x["score"], -(x["value_gbp"] or 0)))
    return rows


if __name__ == "__main__":
    vmin, vmax = 5_000, 500_000
    awards = load("data/fts_awards*.jsonl")
    tenders = load("data/open_tenders_*.jsonl")
    by_bf, by_f, by_b, ex = competition_tables(awards)
    print(f"{len(awards)} award releases, {len(tenders)} tender releases", file=sys.stderr)
    with open("out/family_competition.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["family", "awards_with_<=1_bid", "awards_with_bid_count", "share", "median_bids"])
        for k, (l, n) in sorted(by_f.items(), key=lambda kv: -kv[1][1]):
            if k: w.writerow([k, l, n, round(l / n, 3), sorted(counts[k])[len(counts[k]) // 2]])
    rows = score_open(tenders, by_bf, by_f, by_b, vmin, vmax)
    with open("out/shortlist.csv", "w", newline="") as f:
        if rows:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    json.dump({k: v for k, v in ex.items() if k}, open("out/low_bid_examples.json", "w"), indent=1)
    print(f"{len(rows)} open tenders in target families", file=sys.stderr)
