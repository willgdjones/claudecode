"""Download UK public procurement notices (OCDS) from Find a Tender and Contracts Finder.

Usage:
  python fetch.py awards  --from 2025-12-01 --out data/fts_awards.jsonl
  python fetch.py tenders --from 2026-10-01 --out data/open_tenders.jsonl
Resumable: appends; records the next cursor in <out>.cursor.
"""
import argparse, json, os, sys, time, urllib.request, urllib.parse

FTS = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages"
CF = "https://www.contractsfinder.service.gov.uk/Published/Notices/OCDS/Search"
UA = {"User-Agent": "uk-tender-finder/0.1", "Accept": "application/json"}


def get(url, tries=6):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return json.load(r)
        except Exception as e:  # 429 / 5xx / timeouts
            wait = 5 * 2 ** i
            print(f"  retry {i+1} in {wait}s: {e}", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f"giving up on {url}")


def crawl(first_url, out, source, max_pages):
    cur_file = out + ".cursor"
    url = open(cur_file).read().strip() if os.path.exists(cur_file) else first_url
    pages = 0
    with open(out, "a") as f:
        while url and pages < max_pages:
            d = get(url)
            for r in d.get("releases", []):
                r["_source"] = source
                f.write(json.dumps(r) + "\n")
            pages += 1
            url = (d.get("links") or {}).get("next")
            open(cur_file, "w").write(url or "")
            if pages % 20 == 0:
                print(f"{source}: {pages} pages", file=sys.stderr)
            time.sleep(0.5)
    print(f"{source}: done ({pages} pages) -> {out}", file=sys.stderr)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["awards", "tenders"])
    ap.add_argument("--from", dest="frm", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--to", dest="to")
    ap.add_argument("--max-pages", type=int, default=100000)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    if a.kind == "awards":
        crawl(f"{FTS}?" + urllib.parse.urlencode({"updatedFrom": a.frm + "T00:00:00", **({"updatedTo": a.to + "T00:00:00"} if a.to else {}), "stages": "award", "limit": 100}),
              a.out, "fts", a.max_pages)
    else:
        crawl(f"{FTS}?" + urllib.parse.urlencode({"updatedFrom": a.frm + "T00:00:00", "stages": "tender", "limit": 100}),
              a.out.replace(".jsonl", "_fts.jsonl"), "fts", a.max_pages)
        crawl(f"{CF}?" + urllib.parse.urlencode({"publishedFrom": a.frm, "stages": "tender", "limit": 100}),
              a.out.replace(".jsonl", "_cf.jsonl"), "cf", a.max_pages)
