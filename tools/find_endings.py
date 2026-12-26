"""Find the last word sung in each song's clip, so the next sound follows the singing.

Each clip is cut at a quiet moment between 9 and 15 seconds, and Saaras writes down what was
sung up to there. Uses SARVAM_API_KEY (about 12 seconds of speech-to-text per song).

Run from the repo root after tools/fetch_previews.py:
    pip install av numpy
    python tools/find_endings.py hi-IN pa-IN     (no language = every song)
Only songs without an ending are looked up.
"""
import io
import json
import os
import sys
import time
import wave
from pathlib import Path

import av
import httpx
import numpy as np
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backend.phonetics import extract_words  # noqa: E402
from backend.songbank import PREVIEWS_FILE  # noqa: E402

RATE = 16000
EARLIEST, LATEST = 9.0, 15.0


def decode(data):
    with av.open(io.BytesIO(data)) as clip:
        to_mono = av.AudioResampler(format="s16", layout="mono", rate=RATE)
        frames = [out.to_ndarray()[0] for frame in clip.decode(audio=0) for out in to_mono.resample(frame)]
    return np.concatenate(frames)


def quietest_moment(sound):
    """The quietest 0.3 seconds between EARLIEST and LATEST, in seconds."""
    window, step = int(0.3 * RATE), int(0.05 * RATE)
    starts = range(int(EARLIEST * RATE), min(len(sound), int(LATEST * RATE)) - window, step)
    loudness = {s: float(np.mean(sound[s:s + window].astype(np.float64) ** 2)) for s in starts}
    return (min(loudness, key=loudness.get) + window // 2) / RATE


def to_wav(sound):
    out = io.BytesIO()
    with wave.open(out, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(sound.astype("<i2").tobytes())
    return out.getvalue()


def listen(http, wav, language):
    for wait in (0, 5, 20):
        time.sleep(wait)
        res = http.post(
            "https://api.sarvam.ai/speech-to-text",
            headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]},
            data={"model": "saaras:v4", "mode": "translit", "language_code": language},
            files={"file": ("clip.wav", wav, "audio/wav")},
        )
        if res.status_code == 402:
            raise SystemExit("Sarvam credits have run out. The endings found so far are saved.")
        if res.status_code == 200:
            return res.json().get("transcript", "")
    res.raise_for_status()


def main():
    load_dotenv(ROOT / ".env")
    languages = sys.argv[1:]
    previews = json.loads(PREVIEWS_FILE.read_text(encoding="utf-8"))
    todo = [
        k for k, p in previews.items()
        if "sung" not in p and (not languages or k.split("|")[0] in languages)
    ]
    seconds = 0.0
    with httpx.Client(timeout=40) as http:
        for key in todo:
            try:
                sound = decode(http.get(previews[key]["url"]).raise_for_status().content)
                cut = quietest_moment(sound)
                words = extract_words(listen(http, to_wav(sound[: int(cut * RATE)]), key.split("|")[0]))
            except (httpx.HTTPError, av.error.FFmpegError, ValueError) as exc:
                print(f"{key}: skipped ({type(exc).__name__})")
                continue
            seconds += cut
            # Fewer than three words means mostly music, so the game uses the title instead.
            previews[key]["sung"] = " ".join(words[-5:]) if len(words) >= 3 else ""
            previews[key]["seconds"] = round(cut, 1)
            print(f"{key}: {cut:.1f}s ... {previews[key]['sung'] or '(mostly music)'}", flush=True)
            PREVIEWS_FILE.write_text(json.dumps(previews, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    print(f"{len(todo)} songs, {seconds / 60:.1f} minutes of audio heard")


if __name__ == "__main__":
    main()
