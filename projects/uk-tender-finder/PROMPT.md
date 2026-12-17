Build me a UK public-tender lead-generation pipeline. I'll act as a bid writer: I find open public contracts that local firms probably haven't spotted, email those firms, and offer to write the bid for a success fee. Work in a new folder `uk-tender-finder/` using Python with the standard library only. Raw data goes in `data/` (git-ignored) and results go in `out/`.

## 1. Download data (free OCDS APIs, no key needed)
- **Find a Tender award notices.** Download the last 12 months from `https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages?stages=award&limit=100&updatedFrom=YYYY-MM-DDT00:00:00&updatedTo=...` and follow `links.next` to page through. Requests are slow (~15s), so run one-month windows in parallel. Make the script resumable by saving the cursor.
- **Open tenders.** Download the last ~3 months from the same Find a Tender endpoint with `stages=tender`, and from Contracts Finder at `https://www.contractsfinder.service.gov.uk/Published/Notices/OCDS/Search?stages=tender&limit=100&publishedFrom=YYYY-MM-DD`.
- Deduplicate by ocid, keeping the latest release.

## 2. Measure competition (`analyse.py`)
- UK award notices include `bids.statistics[]` with `measure == "bids"`, which is the number of bids each lot received.
- Exclude `tender.procurementMethod == "limited"`. Those are direct awards, so their bid count means nothing.
- Map CPV codes (from `tender.classification` and `items[].additionalClassifications`) to subcontractable "boring" service families by prefix:
  - 9091 cleaning, 9092 pest control, 7731 grounds maintenance, 7734 tree surgery
  - 798/2200 printing, 4544 painting, 45233 surfacing/line painting
  - 905x waste, 50413 fire equipment, 50750 lifts, 5071–5073 M&E servicing
  - 79710 security guarding, 98392 removals, 5552 catering, 79952 events
  - 45261/45262 roofing and building works, 45421 joinery, 45342 fencing
- Output `out/family_competition.csv` with, per family: awards with ≤1 bid, total awards, and median bids.
- Score open tenders. Start from the family's base rate of ≤1-bid awards, then adjust it with that buyer's own history. Keep tenders worth £5k–£500k that haven't closed yet. Record the price weighting from `lots[].awardCriteria`.
- Output `out/shortlist.csv` with title, buyer, value, deadline, region, score and URL. Notice URLs are `find-tender.service.gov.uk/Notice/{release.id}` for Find a Tender and `contractsfinder.service.gov.uk/Notice/{guid part of ocid}` for Contracts Finder.
- Expected finding from my last run: most families have a median of 4–8 bids, and only waste (~33%) and events (~26%) often get ≤1 bid. Plain "nobody bids" arbitrage doesn't really exist in the UK. Remote and rural areas such as the Highlands, the Islands and Dumfries & Galloway are where competition is thin.

## 3. Find prospect firms (`prospects.py`)
- In the award releases, supplier `parties` include their name, Companies House number (`identifier.id`), postcode, `details.scale` (sme or large), and sometimes `contactPoint.email`/`telephone` and `details.url`.
- For each shortlisted tender, keep only those with a **deadline at least 21 days away**. Then find firms that:
  - won awards in the same family
  - are SMEs (large firms have their own bid teams)
  - are within 60 miles. Geocode postcodes in bulk with `POST https://api.postcodes.io/postcodes` and cache the results. Some postcodes return null coordinates, so skip those.
  - **have NOT already won this kind of work from this buyer.** Incumbents already know about the tender.
- Require relevance. Either a past win shares a 5-digit CPV prefix with the tender, or its title/description shares keywords with it (use a stopword list). Matching on family alone gave poor matches, for example a document-shredding firm for garden waste.
- Watch out when a tender lists no delivery postcode. The buyer's HQ postcode gets used instead, which can be far from the actual site.
- Output `out/prospects.csv` with the firm, distance, best matching past win, and contact details.

## 4. Check prospects by hand, then look up contacts
- Drop weak matches, such as firms that only matched through generic multi-trade frameworks, and big operators.
- Use a subagent with web search to find **public business contact emails only**. Sources are the firm's own website, Companies House, and trade directories such as BALI. Never guess an address from a pattern.
- Also check Companies House status. Drop dissolved companies.
- Record the legal form. Under UK email rules (PECR), limited companies may receive B2B marketing email if it identifies the sender and offers an opt-out. Sole traders and partnerships need consent first, so mark those as phone or post only.
- Save the result as `out/curated.csv`.

## 5. Draft the emails (`outreach.py`)
Write one email per firm, combining all their matched tenders. Keep it short and plain:
- Open with "I saw that {firm} won "{similar past contract}", so I thought you'd want to know about a similar contract that's open now".
- For each tender, list: what the work is (in one plain-English line), value, deadline, distance, and the notice link.
- Make the offer: I write the whole bid (quality questions, method statements, policies, and a pricing schedule from their rates). They give a one-hour call and do a final check. No upfront cost; my success fee is [3% of first-year value], paid only if they win.
- Use "Just reply and I'll send the tender documents" as the call to action.
- Add a signature with my name, trading name, phone and address, which UK email rules require.
- End with an opt-out line: "reply 'no thanks' and I won't contact you again".
- Subject: "{Buyer} tender: {title} (closes {date})".
- Output `out/outreach.csv` (to, subject, body) and `out/outreach_emails.md`.

## Rules
- Never send email yourself. At most, create Gmail drafts after I've reviewed them and given you my sender details.
- Pitch only one firm per tender once one agrees. Writing bids for two competitors on the same tender risks breaching competition law.
- Remind me that the firm signs, and is responsible for, every claim in the bid.
- At the end, show me a table of the firms with an email address, those that need a phone call, and their tenders and deadlines.
