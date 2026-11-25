"""MarineWatch CLI.

  python -m marinewatch demo                      # offline: fixtures -> console alerts
  python -m marinewatch serve --demo              # map UI on :8000 with replayed data
  python -m marinewatch serve --audio URL --aisstream-key KEY --bbox 47.2,-122.9,48.2,-122.2
  python -m marinewatch transcribe FILE_OR_URL    # audio -> transcripts -> detections
"""

from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path

from .ais import VesselStore, apply_aisstream_message, load_replay
from .classify import ClaudeClassifier
from .models import Transmission
from .pipeline import Pipeline, console_sink, webhook_sink

FIX = Path(__file__).resolve().parent.parent / "fixtures"
DEMO_AIS = FIX / "ais_puget_sound.jsonl"
DEMO_TX = FIX / "transcripts_puget_sound.jsonl"
SEATTLE_RX = (47.68, -122.41)


def _pipeline(args) -> Pipeline:
    classifier = None
    if not args.no_claude and ClaudeClassifier.available():
        classifier = ClaudeClassifier()
        print("Claude classifier: on")
    else:
        print("Claude classifier: off (set ANTHROPIC_API_KEY to enable); using rules only")
    sinks = [console_sink]
    if args.webhook:
        sinks.append(webhook_sink(args.webhook))
    return Pipeline(VesselStore(), classifier=classifier, sinks=sinks, receiver_pos=SEATTLE_RX)


def cmd_demo(args) -> None:
    p = _pipeline(args)
    for msg in load_replay(DEMO_AIS):
        apply_aisstream_message(p.store, msg)
    print(f"Loaded {len(p.store)} vessels from AIS replay\n")
    for line in open(DEMO_TX):
        r = json.loads(line)
        print(f"  ch{r['channel']} t+{r['t']:>3}s  {r['text'][:90]}{'…' if len(r['text']) > 90 else ''}")
        p.process(Transmission(text=r["text"], channel=r["channel"], feed_id="demo", started_at=1_700_000_000 + r["t"]))
    print(f"\n{len(p.incidents)} incidents:")
    for inc in p.incidents:
        print(f"  #{inc.id} {inc.headline.summary}  ({len(inc.events)} calls)")


def cmd_transcribe(args) -> None:
    from .audio import WhisperTranscriber, transmissions

    p = _pipeline(args)
    for tx in transmissions(args.source, WhisperTranscriber(args.model), channel=args.channel,
                            feed_id="cli", clip_dir=Path("clips")):
        print(f"[{tx.duration_s:4.1f}s] {tx.text}")
        p.process(tx)


def cmd_serve(args) -> None:
    import uvicorn

    from .server import create_app, live_ais, live_audio, replay_ais, replay_transcripts

    p = _pipeline(args)
    bg = []
    if args.demo:
        bg += [replay_ais(p.store, str(DEMO_AIS)), replay_transcripts(p, str(DEMO_TX), speed=args.speed)]
    key = args.aisstream_key or os.environ.get("AISSTREAM_API_KEY")
    if key:
        lat1, lon1, lat2, lon2 = map(float, args.bbox.split(","))
        bg.append(live_ais(p.store, key, [[[lat1, lon1], [lat2, lon2]]]))
    if args.audio:
        bg.append(live_audio(p, args.audio, args.channel, args.feed_id, args.model))
    uvicorn.run(create_app(p, bg), host=args.host, port=args.port, log_level="warning")


def main() -> None:
    ap = argparse.ArgumentParser(prog="marinewatch")
    ap.add_argument("--no-claude", action="store_true", help="rules only, even if a key is set")
    ap.add_argument("--webhook", help="POST alerts to this URL")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("demo")

    t = sub.add_parser("transcribe")
    t.add_argument("source")
    t.add_argument("--channel", default="16")
    t.add_argument("--model", default="small.en")

    s = sub.add_parser("serve")
    s.add_argument("--demo", action="store_true")
    s.add_argument("--speed", type=float, default=4.0, help="demo replay speed-up")
    s.add_argument("--audio", help="stream URL or file for live VHF audio")
    s.add_argument("--channel", default="16")
    s.add_argument("--feed-id", default="feed1")
    s.add_argument("--model", default="small.en")
    s.add_argument("--aisstream-key")
    s.add_argument("--bbox", default="47.0,-123.0,48.5,-122.0", help="lat1,lon1,lat2,lon2")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)

    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    {"demo": cmd_demo, "transcribe": cmd_transcribe, "serve": cmd_serve}[args.cmd](args)


if __name__ == "__main__":
    main()
