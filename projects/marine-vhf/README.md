# MarineWatch (prototype)

Live marine VHF + AIS ship map + AI transcripts + MAYDAY/PAN-PAN alerts.
Product scope, licensing and build plan: [`docs/MVP_SCOPE.md`](docs/MVP_SCOPE.md).

![Map UI running the demo scenario](docs/screenshot.png)

## Run it

```bash
pip install -r requirements.txt          # Python 3.10+, ffmpeg on PATH

python -m marinewatch demo               # offline: replay a Puget Sound scenario, alerts to console
python -m marinewatch serve --demo       # same scenario on a live map: http://127.0.0.1:8000
python -m pytest -q tests                # 20 tests, no network needed
```

Live data:

```bash
export ANTHROPIC_API_KEY=...             # optional: Claude second-pass classifier
export AISSTREAM_API_KEY=...             # free key from aisstream.io
python -m marinewatch serve \
  --audio "https://<stream-url>" --channel 16 \
  --bbox 47.0,-123.0,48.5,-122.0 \
  --webhook https://example.com/alerts   # optional: POST each alert as JSON
```

Transcribe a recording (e.g. a downloaded feed archive):

```bash
python -m marinewatch transcribe recording.mp3 --model small.en   # or medium.en
python tools/make_test_audio.py fixtures/transcripts_puget_sound.jsonl ch16.wav   # synthetic clip (needs espeak-ng)
```

Without `ANTHROPIC_API_KEY` the pipeline runs on rules alone. `--no-claude` forces that.
The Claude model defaults to `claude-opus-5-5`. Override it with `MARINEWATCH_MODEL`.

## Layout

```
marinewatch/
  audio.py      ffmpeg → squelch segmentation → faster-whisper (VHF vocabulary prompt)
  detect.py     offline rules: MAYDAY/PAN-PAN/SECURITE, relay/drill, position, POB, nature, name
  classify.py   Claude structured-output refinement with AIS names as context
  ais.py        aisstream.io client, vessel store, fuzzy name + distance matching
  pipeline.py   detect → refine → AIS match → incident grouping → alert sinks
  server.py     FastAPI REST + SSE; static/index.html is the Leaflet map UI
fixtures/       synthetic AIS + channel 16 transcripts (Puget Sound)
tools/          synthetic VHF audio generator
```

Rebroadcast and commercial-use terms for audio and AIS feeds are **unresolved**. See section 4 of
the scope doc before pointing this at anything public-facing.
