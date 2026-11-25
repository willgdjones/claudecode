"""FastAPI app: REST + Server-Sent Events for the live map, plus background sources."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Optional

from fastapi import FastAPI
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .ais import VesselStore, aisstream_messages, apply_aisstream_message, load_replay
from .models import Transmission
from .pipeline import Pipeline

log = logging.getLogger(__name__)
STATIC = Path(__file__).parent / "static"


def create_app(pipeline: Pipeline, background: Optional[list] = None) -> FastAPI:
    app = FastAPI(title="MarineWatch")
    app.state.pipeline = pipeline
    tasks: list[asyncio.Task] = []

    @app.on_event("startup")
    async def _start() -> None:
        for coro_fn in background or []:
            tasks.append(asyncio.create_task(coro_fn()))

    @app.on_event("shutdown")
    async def _stop() -> None:
        for t in tasks:
            t.cancel()

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/vessels")
    def vessels():
        return [v.to_dict() for v in pipeline.store.all() if v.lat is not None]

    @app.get("/api/incidents")
    def incidents():
        return [i.to_dict() for i in reversed(pipeline.incidents)]

    @app.get("/api/transcripts")
    def transcripts(limit: int = 100):
        return [{"text": t.text, "channel": t.channel, "feed_id": t.feed_id, "started_at": t.started_at}
                for t in list(pipeline.transcripts)[-limit:]][::-1]

    @app.get("/api/stream")
    async def stream():
        q: asyncio.Queue = asyncio.Queue(maxsize=1000)
        loop = asyncio.get_running_loop()

        def push(kind: str, payload: dict) -> None:
            loop.call_soon_threadsafe(q.put_nowait, (kind, payload))

        pipeline.listeners.append(push)

        async def gen():
            try:
                yield "retry: 3000\n\n"
                while True:
                    try:
                        kind, payload = await asyncio.wait_for(q.get(), timeout=15)
                        yield f"event: {kind}\ndata: {json.dumps(payload, default=str)}\n\n"
                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"
            finally:
                pipeline.listeners.remove(push)

        return StreamingResponse(gen(), media_type="text/event-stream")

    app.mount("/clips", StaticFiles(directory=str(Path("clips").resolve()), check_dir=False), name="clips")
    return app


# --- Background source factories --------------------------------------------

def replay_ais(store: VesselStore, path: str, interval_s: float = 2.0, loop_forever: bool = True):
    async def run():
        while True:
            for msg in load_replay(path):
                apply_aisstream_message(store, msg)
                if msg.get("MessageType") == "PositionReport":
                    await asyncio.sleep(interval_s / 8)
            if not loop_forever:
                return
    return run


def live_ais(store: VesselStore, api_key: str, bboxes):
    async def run():
        async for msg in aisstream_messages(api_key, bboxes):
            apply_aisstream_message(store, msg)
    return run


def replay_transcripts(pipeline: Pipeline, path: str, speed: float = 4.0, feed_id: str = "demo"):
    """Feed recorded transcripts through the pipeline with their original spacing / speed."""
    async def run():
        await asyncio.sleep(2)
        rows = [json.loads(line) for line in open(path) if line.strip()]
        prev = 0.0
        for r in rows:
            await asyncio.sleep(max(0.0, (r["t"] - prev) / speed))
            prev = r["t"]
            tx = Transmission(text=r["text"], channel=r.get("channel", "16"), feed_id=feed_id, started_at=time.time())
            await asyncio.to_thread(pipeline.process, tx)
    return run


def live_audio(pipeline: Pipeline, source: str, channel: str, feed_id: str, model_size: str):
    """Decode + transcribe a live stream in a worker thread (Whisper is CPU-bound)."""
    async def run():
        from .audio import WhisperTranscriber, transmissions

        def work():
            tr = WhisperTranscriber(model_size)
            for tx in transmissions(source, tr, channel=channel, feed_id=feed_id, clip_dir=Path("clips")):
                pipeline.process(tx)
        await asyncio.to_thread(work)
    return run
