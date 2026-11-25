"""Audio in: stream/file -> squelch segments -> transcripts.

VHF is push-to-talk and the receiver is squelched, so a feed is mostly silence
broken by individual transmissions. A simple energy gate with a hang time splits
it cleanly into one segment per transmission; no ML VAD needed for an MVP.
"""

from __future__ import annotations

import logging
import subprocess
import time
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Optional, Protocol

import numpy as np

from .models import Transmission

log = logging.getLogger(__name__)

SAMPLE_RATE = 16_000

# Vocabulary hint for Whisper. Biasing towards procedure words measurably
# reduces "may day" -> "Monday" / "pan pan" -> "pampa" style errors.
WHISPER_PROMPT = (
    "Marine VHF radio channel 16. Mayday, mayday, mayday. Pan-pan. Securite. "
    "This is the United States Coast Guard Sector. Over. Out. Roger. Switch to channel 22 alpha. "
    "My position four seven degrees four one decimal five north, one two two degrees two seven decimal one west. "
    "Three persons on board. This is a drill. "
    "Sailing vessel, motor vessel, fishing vessel. MMSI."
)


def pcm_from_ffmpeg(source: str, realtime: bool = False) -> Iterator[np.ndarray]:
    """Decode any URL/file ffmpeg understands (Icecast MP3, HLS, wav) to 16 kHz mono float32."""
    cmd = ["ffmpeg", "-nostdin", "-loglevel", "error"]
    if realtime:
        cmd.append("-re")
    cmd += ["-i", source, "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    chunk = SAMPLE_RATE // 10 * 2  # 100 ms of int16
    try:
        assert proc.stdout
        while buf := proc.stdout.read(chunk):
            yield np.frombuffer(buf, dtype=np.int16).astype(np.float32) / 32768.0
    finally:
        proc.kill()


@dataclass
class Segment:
    samples: np.ndarray
    started_at: float

    @property
    def duration_s(self) -> float:
        return len(self.samples) / SAMPLE_RATE


def squelch_segments(frames: Iterator[np.ndarray], threshold_db: float = -38.0,
                     hang_s: float = 1.2, min_s: float = 0.8, max_s: float = 90.0,
                     clock=time.time) -> Iterator[Segment]:
    """Group 100 ms frames into transmissions.

    A segment opens when RMS rises above threshold and closes after hang_s of
    quiet (speakers pause mid-sentence). Blips shorter than min_s (squelch tails,
    clicks) are dropped; long carriers are cut at max_s.
    """
    buf: list[np.ndarray] = []
    quiet = 0.0
    started = 0.0
    for f in frames:
        rms = float(np.sqrt(np.mean(f * f))) if len(f) else 0.0
        loud = 20 * np.log10(rms + 1e-9) > threshold_db
        dur = len(f) / SAMPLE_RATE
        if buf:
            buf.append(f)
            quiet = 0.0 if loud else quiet + dur
            total = sum(len(b) for b in buf) / SAMPLE_RATE
            if quiet >= hang_s or total >= max_s:
                seg = np.concatenate(buf)
                if quiet >= hang_s:
                    seg = seg[: max(0, len(seg) - int(quiet * SAMPLE_RATE))]
                if len(seg) / SAMPLE_RATE >= min_s:
                    yield Segment(seg, started)
                buf, quiet = [], 0.0
        elif loud:
            buf, quiet, started = [f], 0.0, clock()
    if buf:
        seg = np.concatenate(buf)
        if len(seg) / SAMPLE_RATE >= min_s:
            yield Segment(seg, started)


def save_wav(seg: Segment, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes((np.clip(seg.samples, -1, 1) * 32767).astype(np.int16).tobytes())
    return path


class Transcriber(Protocol):
    def transcribe(self, samples: np.ndarray) -> str: ...


class WhisperTranscriber:
    """Local faster-whisper. 'small.en' runs ~real-time on a few CPU cores;
    use 'medium.en' or 'large-v3' on a GPU for noisy feeds."""

    def __init__(self, model_size: str = "small.en", device: str = "auto", compute_type: str = "int8"):
        from faster_whisper import WhisperModel

        self.model = WhisperModel(model_size, device=device, compute_type=compute_type)

    def transcribe(self, samples: np.ndarray) -> str:
        segments, _ = self.model.transcribe(
            samples, language="en", initial_prompt=WHISPER_PROMPT,
            vad_filter=False, beam_size=5, condition_on_previous_text=False,
        )
        return " ".join(s.text.strip() for s in segments).strip()


def transmissions(source: str, transcriber: Transcriber, channel: str = "16", feed_id: str = "local",
                  clip_dir: Optional[Path] = None, realtime: bool = False) -> Iterator[Transmission]:
    """Full audio front end: decode -> segment -> (save clip) -> transcribe."""
    for i, seg in enumerate(squelch_segments(pcm_from_ffmpeg(source, realtime=realtime))):
        clip = save_wav(seg, clip_dir / f"{feed_id}-{int(seg.started_at)}-{i}.wav") if clip_dir else None
        text = transcriber.transcribe(seg.samples)
        if not text:
            continue
        log.info("[%s ch%s %.1fs] %s", feed_id, channel, seg.duration_s, text)
        yield Transmission(text=text, channel=channel, feed_id=feed_id, started_at=seg.started_at,
                           duration_s=seg.duration_s, audio_path=str(clip) if clip else None)
