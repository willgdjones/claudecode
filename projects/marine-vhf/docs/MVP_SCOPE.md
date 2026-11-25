# MarineWatch: MVP scope

*Working name. Live marine VHF radio + AIS ship map + AI transcripts + distress alerts.*
*Status: scoped Nov 25, 2026. A working prototype is in this folder (see `../README.md`).*

## 1. The bet

Copy the formula behind "ATC – Live Air Traffic Radio" (an estimated ~$400K/month): take a free public
radio feed, add AI transcripts, a live map and AI emergency alerts, polish the UI, and sell it as a
weekly/annual/lifetime subscription to an obsessive niche.

Marine is the most open version of this:

- **Consumer apps** stop at tracking and raw audio. MarineTraffic (now owned by Kpler) is the
  default ship tracker, but its Trustpilot score is 1.5/5, with complaints about pricing and the
  redesign. "Live Marine Traffic" plays radio audio but has no transcripts and no mayday/pan-pan
  alerts. CH16 and VesselSOS help *you* make a MAYDAY call. They don't listen for other people's.
- **Institutions** already do this, which shows it works: the Swedish Maritime Administration has
  transcribed its emergency channel with AI since 2022, Fintraffic and Fraunhofer CML are building
  VHF speech recognition for vessel traffic centres, and VAIATA sells transcription to rescue
  centres. None of them is a consumer product.

## 2. Who pays

| Segment | Why they care | What they pay for |
|---|---|---|
| Recreational boaters and their families ashore | "Is that MAYDAY someone I know?" Friends and family follow a passage | Alerts for a region, vessel watchlist |
| Ship spotters and scanner hobbyists (the ATC-app crowd) | Drama plus ships: the same itch as aviation | Live transcripts, replay, history |
| Fishing fleets and charter operators | Situational awareness, hazards (SECURITE) | Regional alerts, hazard digest |
| **Tow/salvage operators** (e.g. independent towing franchises) | A PAN-PAN "engine failure, requesting a tow" is a sales lead | **B2B tier**, per port |
| Local news and marine journalists | Breaking-incident tips | Pro tier / API |

The B2B tow/salvage tier is the non-obvious upside. Routine PAN-PANs on channel 16 are paying jobs
for them, and minutes matter.

## 3. MVP features (v1)

**In:**
1. Live map of AIS vessels for 3–5 launch harbors (name, speed, course, type).
2. Live channel 16 (+ the local Coast Guard working channel) audio, with a **scrolling AI transcript**.
3. **Safety-call detection**: MAYDAY / PAN-PAN / SECURITE, sorted into relay, acknowledgement or drill.
4. **Incident cards**: one incident per emergency, gathering the original call, the Coast Guard's
   acknowledgement, relays and updates into a timeline with an audio clip of each.
5. Extracted details: vessel name, position (spoken or last AIS fix), persons on board, nature of
   distress, all plotted on the map.
6. **Push alerts**, by region and by severity (MAYDAY only / + PAN-PAN), plus a vessel watchlist
   ("tell me if *Blue Heron* is mentioned").
7. Paywall: free = map + delayed transcript, one region. Pro = alerts, all regions, replay, history.

**Out of v1:** Android/web parity (iOS first, like the ATC app), satellite AIS (open ocean),
channels other than 16/22A, user-submitted feeds, social features, AI summaries of routine traffic,
non-US regions.

## 4. Data sources and licensing (the gating risk)

| Need | Option | Terms / risk | Plan |
|---|---|---|---|
| VHF audio | **Broadcastify** marine feeds (e.g. "Ballard Marine – Ch 13, 14, 16" in Seattle, SF Offshore, Port Canaveral, Mobile) | Feeds are volunteer-run. Broadcastify offers a **Live Audio Feed Catalog API**, explicitly for "alerting and monitoring… AI uses", with custom terms through support. Free-tier streams carry pre-roll ads and run ~2 min behind live | **Email Broadcastify first**: commercial terms, price, delay, whether feed owners must opt in |
| VHF audio (own) | **Our own receivers**: an RTL-SDR dongle plus antenna on a Raspberry Pi or mini PC, about $150–300 per site, hosted by marinas, yacht clubs or volunteers | We own the audio, there's no delay, and we pick the channels. Takes setup and a host for each site | Run 1–2 of our own sites from day 1 as a fallback and quality benchmark |
| AIS | **aisstream.io** (free WebSocket, global terrestrial AIS) | Beta, no SLA, unstable schema; **commercial terms not published**. Ask them directly | Prototype uses it. For production, pay for a feed or use our own receivers (below) |
| AIS (own) | **AIS-catcher** on the *same* SDR box as the VHF audio | Free, our own data. Coverage only near our sites | Every receiver site also decodes AIS |
| AIS (pooled) | AISHub: free if you contribute a receiver | Share-to-access model. Check whether commercial redistribution is allowed | Join once we run our own receivers |
| Map tiles | OSM tiles in the prototype | OSM's tile policy forbids app-scale traffic | Paid tiles (MapTiler / Stadia), or NOAA charts as a nautical layer |

**Legal: monitoring and publishing marine VHF (US).** *This is not legal advice. Get a maritime/communications lawyer's opinion before launch.*
- 47 U.S.C. §605(a) generally bars divulging radio communications, but it **does not apply** to
  communications "transmitted by any station for the use of the general public, which relates to
  ships, aircraft, vehicles, or persons in distress". Distress traffic on channel 16 sits squarely
  in that exception. Routine ship-to-ship chatter is greyer.
- A Sea Grant Law Center advisory memo concluded there were no apparent prohibitions on
  rebroadcasting a public VHF station online, given its public-safety purpose.
- Precedent: LiveATC and Broadcastify have streamed this kind of audio publicly for years. Their
  terms put the legal responsibility on each feed provider.
- **Outside the US it is different.** The UK's Wireless Telegraphy Act 2006 (s.48) makes it an
  offence to listen to or disclose non-broadcast transmissions without authority. → **US-only at
  launch**, and check each country before expanding.
- App Store: present the app as **situational awareness, not a safety service**. Show a clear "not
  for navigation or emergency use; in an emergency call the Coast Guard on VHF 16 / 911" notice,
  and don't apply for Apple's Critical Alerts entitlement in v1.

## 5. Architecture

```
 ┌──────────── per receiver site / per feed ─────────────┐
 │ Broadcastify stream ─┐                                │
 │ or own RTL-SDR ──────┴─► ffmpeg ─► squelch segmenter ─┼─► clip.wav (object storage)
 │ AIS-catcher / aisstream ──────────────────────────────┼─► VesselStore (positions)
 └────────────────────────────────────┬──────────────────┘
                                      ▼
                 Whisper STT (with VHF vocabulary prompt)
                                      ▼
            rule detector: keywords, position, POB, nature   ← every transmission, free
                                      ▼  candidates only (~a few per feed per day)
     Claude classifier + nearby AIS names + last 5 transmissions
     → urgency, relay/drill, corrected vessel name, position, summary
                                      ▼
               AIS match (MMSI, or fuzzy name + distance)
                                      ▼
            incident grouping → push (new incident only) + live map (SSE)
```

What the prototype implements (`marinewatch/`):

| Module | What it does |
|---|---|
| `audio.py` | ffmpeg decode of any stream/file, energy-gate squelch segmentation, faster-whisper transcription with a VHF vocabulary prompt |
| `detect.py` | Offline rules: spoken-number normalisation ("four seven decimal five" → 47.5), MAYDAY/PAN-PAN/SECURITE with common STT misspellings, relay/acknowledgement/drill, position, POB, nature, vessel name |
| `classify.py` | Claude second pass with structured JSON output, nearby AIS names as context, server-side refusal fallback. Keeps the rule result if the API fails |
| `ais.py` | aisstream.io client (reconnects with backoff), handles AIS "not available" values, fuzzy name+distance matching |
| `pipeline.py` | Joins the stages, groups incidents (MMSI / fuzzy name / name mention / proximity), alert sinks (console, webhook) |
| `server.py` + `static/index.html` | FastAPI REST + Server-Sent Events, Leaflet map, incident cards, live transcript, browser notifications |

## 6. What the prototype showed

The test clip was synthetic: 11 transmissions read by robotic text-to-speech (espeak), band-limited
to 300–3000 Hz with static and squelch gaps (`tools/make_test_audio.py`). Real voices transcribe
better than espeak. Real feeds add wind, clipping, accents and overlapping calls.

| | `small.en` | `medium.en` |
|---|---|---|
| Speed (4 vCPU, int8) | 152 s audio in 29 s (**~5× real time**) | 72 s (~2× real time) |
| Transmissions segmented | 11/11 | 11/11 |
| MAYDAY / PAN-PAN / SECURITE detected | all | all |
| False alerts ("Monday", radio check, drill) | 0 | 0 |
| Spoken position decoded | ✅ | ✅ |
| Vessel name | "Blue Parrot" ✗ | "Blue Heron" ✅ |
| Incidents (expected 2 alerting) | 2 (relay grouped by name mention) | 2 |

Lessons:
1. **Spotting the keywords is easy. Getting the details right is hard.** The distress keywords got
   through even a robotic voice. Names and numbers didn't, until we added a **vocabulary prompt**
   ("decimal", "persons on board", "this is a drill"). That one change fixed position, persons on
   board and drill detection on `small.en`.
2. **AIS context is the moat for names.** STT turned "Blue Heron" into "Blue Parents". Giving Claude
   the names of vessels currently on AIS nearby lets it correct the name. A transcript-only
   competitor can't do this.
3. **Incident grouping matters as much as detection.** One emergency produced 3–4 transmissions.
   Without grouping, that's 3–4 push notifications, and users uninstall.
4. Drills must never push. Garbled drill wording ("this is not real") needs patterns *and* the
   Claude check.

## 7. Unit economics (rough)

- **Speech-to-text:** channel 16 is mostly silence (a squelched duty cycle of maybe 10–20%), and
  `small.en` runs at ~5× real time on 4 vCPU. So one ~$60/month 4-vCPU box handles roughly 20+
  feeds. A GPU (or `large-v3` on a cheap GPU host) only becomes worthwhile for noisy feeds.
- **Claude:** only rule-flagged candidates are sent, at a few per feed per day. Each call is about
  1.5–2.5K input tokens (transcript + ≤200 AIS names + context) and a few hundred output tokens on
  `claude-opus-5-5` at low effort ($4/$20 per MTok). That's about **$0.01–0.02 per call**, under
  $1/day even for 20 feeds.
- **Per receiver site** (if we run our own): $150–300 hardware once, plus host goodwill (a free Pro
  account for the marina).
- **Pricing hypotheses** (copying the ATC app's structure): Pro **$4.99/week, $39.99/year,
  $99 lifetime**. B2B tow/salvage alerts **$99–299/month per port**. Validate with a paywall test.

## 8. Launch regions

Pick harbors with heavy recreational traffic, an active Coast Guard sector and existing feeds:
**Puget Sound** (Ballard feed exists; the demo data is set here), **SF Bay** (SF Offshore feed),
**Southern California** (LA/Long Beach, San Diego), **New York Harbor**, **South Florida / Port
Canaveral**. Five regions, each with one or two feeds, plus one receiver of our own.

## 9. Build plan (≈6 weeks to TestFlight)

| Week | Work |
|---|---|
| 0 | **Licensing emails**: Broadcastify (API terms), aisstream.io (commercial use). Lawyer's opinion on §605 for routine traffic. Order 2 SDR kits |
| 1 | Backend hardening: Postgres for incidents/transcripts, S3 for clips, one worker per feed, metrics on false positives |
| 2 | Run on 3 live feeds for a week, **label every flagged call** → an eval set. Tune rules, the Whisper model and the Claude prompt against it |
| 3 | iOS app (SwiftUI + MapKit): map, live transcript, incident cards, audio replay |
| 4 | Push (APNs), region and watchlist alerts, RevenueCat paywall (weekly/annual/lifetime) |
| 5 | Own receiver site live (VHF + AIS-catcher). App Store review copy and disclaimers. Landing page |
| 6 | TestFlight with ~50 boaters/spotters (sailing clubs, r/sailing, scanner forums) |

**Success bar for v1:** ≥95% of real MAYDAY/PAN-PANs on the covered feeds alerted within 60 s of
the end of the transmission. Fewer than 1 false push per region per week. Trial-to-paid ≥10%.

## 10. Risks

| Risk | Mitigation |
|---|---|
| Broadcastify says no, or prices too high | Own receiver network (we planned for it anyway). Partner with marinas and yacht clubs |
| False MAYDAY pushes erode trust | Claude second pass, drill handling, grouping, conservative push thresholds, confidence shown in the UI |
| Liability ("your app missed my friend's MAYDAY") | Positioned as awareness only, clear disclaimers and terms. Never claim coverage we don't have |
| Hoax calls and prank MAYDAYs | Show what was *heard*, never claim verification. Show the Coast Guard's response when there is one |
| Thin coverage early | Launch regions only. Show live coverage areas on the map honestly |
| aisstream.io instability | It's a beta service. Own AIS-catcher at each site. Budget for a paid feed |
| A big player adds it (Kpler/MarineTraffic) | Move fast. The ATC app showed execution beats incumbents |

## 11. Decisions needed next

1. Send the licensing emails (Broadcastify, aisstream.io). Draft them?
2. Native iOS (SwiftUI) or React Native/Expo for v1?
3. Buy 1–2 SDR receiver kits for a first owned site? Where is the user based or connected?
4. Name and brand. "MarineWatch" is a placeholder and needs a trademark check.

## Sources

- [Broadcastify Live Audio Feed Catalog API](https://support.broadcastify.com/hc/en-us/articles/204740425-Live-Audio-Feed-Catalog-API) · [Feed Provider ToS](https://wiki.radioreference.com/index.php/Feed_Provider_Terms_of_Service) · [Ballard Marine feed](https://www.broadcastify.com/listen/feed/30659) · [SF Offshore feed](https://www.broadcastify.com/listen/feed/44206)
- [aisstream.io docs](https://aisstream.io/documentation) · [AISHub join](https://aishub.net/join-us)
- [47 U.S.C. §605 (2023)](https://www.govinfo.gov/content/pkg/USCODE-2023-title47/html/USCODE-2023-title47-chap5-subchapVI-sec605.htm) · [Sea Grant Law Center VHF advisory memo](https://nsglc.olemiss.edu/Advisory/misc/pdfs/vhf-advisory-memo.pdf) · [DOJ manual on §605](https://www.justice.gov/jm/criminal-resource-manual-1066-interception-radio-communications-47-usc-605)
- [Swedish Maritime Administration AI transcription](https://www.marinelink.com/news/swedish-maritime-administration-using-ai-497868) · [Fintraffic + Fraunhofer CML](https://www.hellenicshippingnews.com/?p=977891) · [VAIATA](https://vaiata-cyber-preview.pages.dev/) · [SeaAlert paper](https://arxiv.org/abs/2604.14163)
- [MarineTraffic app](https://apps.apple.com/US/app/id563910324) · [MarineTraffic Trustpilot](https://uk.trustpilot.com/review/www.marinetraffic.com) · [CH16 app](https://apps.apple.com/app/ch16/id6761360179)
