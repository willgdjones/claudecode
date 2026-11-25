"""Generate a synthetic channel-16 recording for testing the audio front end.

espeak-ng TTS -> 300-3000 Hz band-pass (VHF voice bandwidth) -> static ->
squelched silence between transmissions. Real feeds are harder (accents, wind,
clipping), so treat results as a smoke test, not an accuracy benchmark.

  python tools/make_test_audio.py fixtures/transcripts_puget_sound.jsonl out.wav
"""

import json
import subprocess
import sys
import tempfile
import wave

import numpy as np

SR = 16_000


def tts(text: str, voice: str) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        subprocess.run(["espeak-ng", "-v", voice, "-s", "150", "-w", f.name, text], check=True)
        out = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", f.name, "-ac", "1", "-ar", str(SR),
                              "-af", "highpass=f=300,lowpass=f=3000", "-f", "s16le", "-"],
                             check=True, capture_output=True).stdout
    return np.frombuffer(out, dtype=np.int16).astype(np.float32) / 32768


def main(src: str, dst: str) -> None:
    rng = np.random.default_rng(0)
    voices = ["en-us", "en-us+m3", "en+m7", "en-us+f2"]
    parts = []
    for i, line in enumerate(open(src)):
        text = json.loads(line)["text"]
        speech = tts(text, voices[i % len(voices)])
        speech = speech / (np.abs(speech).max() + 1e-9) * 0.6
        tx = speech + rng.normal(0, 0.03, len(speech))           # carrier hiss while keyed
        tx = np.concatenate([rng.normal(0, 0.03, SR // 5), tx])  # key-up before speaking
        parts += [tx, np.zeros(int(SR * rng.uniform(2.0, 3.5)), dtype=np.float32)]  # squelched gap
    audio = np.clip(np.concatenate(parts), -1, 1)
    with wave.open(dst, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((audio * 32767).astype(np.int16).tobytes())
    print(f"wrote {dst}: {len(audio) / SR:.0f}s")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
