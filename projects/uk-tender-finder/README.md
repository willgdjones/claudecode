# UK tender finder

A UK version of the viral "let an AI find tenders nobody bids on" idea, tested against real data.

## What it does
1. `fetch.py awards` downloads a year of **Find a Tender** award notices (OCDS API, no key needed).
   UK award notices publish **how many bids each lot received**, so we can see where competition is actually thin.
2. `fetch.py tenders` downloads current tender notices from **Find a Tender** and **Contracts Finder**.
3. `analyse.py` keeps service categories a small firm can subcontract to local trades (cleaning, grounds,
   printing, line painting, waste, pest control and similar). It skips direct awards and scores each open tender by how often
   that buyer/category received ≤1 bid in the past year.

```bash
python3 fetch.py awards  --from 2025-12-01 --out data/fts_awards.jsonl
python3 fetch.py tenders --from 2026-09-01 --out data/open_tenders.jsonl
python3 analyse.py   # -> out/shortlist.csv, out/family_competition.csv, out/low_bid_examples.json
```

## What the data says (run on 17 Dec 2026: 11,073 award releases, Dec 2025 to Dec 2026)
- **Boring UK contracts are still competitive.** Median bids per lot: cleaning 6, car park/surfacing 8,
  printing 6, pest control 6, grounds 4, painting 4. Only 0–9% of awards drew ≤1 bid.
- The real low-bid pockets are:
  - **Waste** (33% ≤1 bid). These are mostly treatment or disposal contracts that only the owner of a nearby facility can deliver, so a reseller can't win them.
  - **Events** (26%).
  - **Remote geographies** such as the Highlands, the Islands and Dumfries & Galloway, where few contractors are within reach.
- So the post's "64 tenders nobody bid on" doesn't carry over to the UK. Remote rural and island
  service contracts are the realistic version.

## Before bidding for real
- You need a company, a supplier registration on the Central Digital Platform (Procurement Act 2023), and usually public
  liability insurance of £5–10m plus employer's liability insurance. Many tenders also ask for 2–3 references from similar contracts, and a new company with
  no track record scores badly on the quality criteria, which are often 30–60% of marks.
- UK rules allow subcontracting, but you stay liable for delivery. If the subcontractor doesn't show up, the problem is yours.
- A margin of 18% on top of a local trade's quote often loses to that same trade bidding directly. Your edge is only in markets where
  the trades don't bid themselves.
