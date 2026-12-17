"""Draft one outreach email per prospect firm (grouping their matched tenders).

Edit SENDER and FEE below, put the firms you want in out/curated.csv (a subset of
out/prospects.csv, plus an `email` column filled from public sources), then run:
  python outreach.py  ->  out/outreach.csv (to, subject, body) and out/outreach_emails.md
Nothing is sent: review the drafts and send them yourself.
"""
import csv, json, sys
from collections import defaultdict
from datetime import date
from analyse import load

SENDER = {"name": "[Your name]", "company": "[Your trading name]", "phone": "[Your phone]",
          "address": "[Business address]"}
FEE = "a success fee of 3% of the first year's contract value, payable only if you win"

# One-line plain-English scope per tender (edit freely).
SCOPE = {
    "Grounds Maintenance (Grass Cutting, Pruning, Weed Control)": "grass cutting of open spaces and private gardens, hedge and shrub pruning, and weed control",
    "Grounds Maintenance Contract 2027-2030": "grass and hedge cutting across parks, playing fields, the cemetery, verges and play areas, for 3 years from April 2027",
    "CA18773 - The Futures Trust - Grounds Maintenance": "grounds maintenance for the trust's sites, one supplier, April 2027 to March 2030",
    "Public Toilet Refurbishment": "refurbishment of the Back Lane car park public toilets, works March to May 2027",
    "Security Guarding Services": "licensed security guarding across the Peel Ports estate, about 3 years, potentially split between several providers",
    "FCS0134 Cleaning Services- Benbecula": "cleaning services for the Highlands and Islands Enterprise premises in Benbecula",
    "Treatment and Disposal of Garden Waste": "accepting and treating the council's collected garden waste (EWC 20 02 01), about 3 years",
}


def money(v):
    try: return f"£{float(v):,.0f}"
    except (TypeError, ValueError): return "value not published"


def nice_date(d):
    return date.fromisoformat(d).strftime("%-d %B %Y")


def short_win(ex):
    title, _, buyer = ex.partition(" for ")
    return f"{title.split(' - ')[-1].strip()} for {buyer.strip()}" if buyer else title


def draft(firm, ts):
    t0 = ts[0]
    subj = (f"{t0['buyer']} tender: {t0['title'].split(' - ')[-1]} (closes {nice_date(t0['deadline'])[:-5]})"
            if len(ts) == 1 else f"{len(ts)} open tenders near you that match your public sector work")
    lines = ["Hi,", "",
             f"I saw that {firm} won \"{short_win(t0['example_win'])}\", so I thought you'd want to know about "
             + ("a similar contract that's open for bids now:" if len(ts) == 1 else "these similar contracts that are open for bids now:"), ""]
    for t in ts:
        lines += [f"- {t['title']} ({t['buyer']})",
                  f"  What: {SCOPE.get(t['title'], t['family'].lower())}",
                  f"  Value: {money(t['value_gbp'])}  |  Deadline: {nice_date(t['deadline'])}  |  About {t['miles']} miles from you",
                  f"  Notice: {t['url']}", ""]
    lines += ["I write public sector bids for trade and service firms. If you'd like to go for "
              + ("it" if len(ts) == 1 else "any of these") + ", I'll handle the paperwork: the quality questions, "
              "method statements, policies and the pricing schedule (built from your rates). All you'd need to do is "
              "a one-hour call with me and a final check before you submit.",
              "",
              f"No upfront cost. I work on {FEE}. If the bid doesn't win, you pay nothing.",
              "",
              "Interested? Just reply and I'll send over the tender documents and a quick summary of what they're asking for.",
              "",
              f"{SENDER['name']}",
              f"{SENDER['company']}  |  {SENDER['phone']}",
              f"{SENDER['address']}",
              "",
              "If this isn't for you, just reply \"no thanks\" and I won't contact you again."]
    return subj, "\n".join(lines)


def main(src="out/curated.csv"):
    by_firm = defaultdict(list); emails = {}
    for r in csv.DictReader(open(src)):
        by_firm[r["firm"]].append(r)
        emails[r["firm"]] = emails.get(r["firm"]) or r.get("email", "")
    out, md = [], ["# Outreach drafts (review before sending)\n"]
    for firm, ts in by_firm.items():
        ts.sort(key=lambda t: t["deadline"])
        subj, body = draft(firm, ts)
        out.append({"firm": firm, "to": emails[firm], "phone": ts[0].get("phone", ""), "subject": subj, "body": body})
        md += [f"## {firm}", f"**To:** {emails[firm] or '(no public email found: phone ' + (ts[0].get('phone') or 'n/a') + ')'}  ",
               f"**Subject:** {subj}\n", "```", body, "```\n"]
    with open("out/outreach.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    open("out/outreach_emails.md", "w").write("\n".join(md))
    print(f"{len(out)} drafts, {sum(bool(o['to']) for o in out)} with an email address", file=sys.stderr)


if __name__ == "__main__":
    main(*sys.argv[1:])
