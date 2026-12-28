"""Automated end-to-end REAL AUDIO test runner for Antakshri AI.

Generates real spoken .wav recordings using Sarvam Bulbul v3 (saved in test_audio/),
creates a live Group room on your deployed Render URL (or localhost), uploads each
audio clip to POST /api/rooms/{code}/sing-audio, and verifies the FULL pipeline:
  1. Saaras v4 STT (translit + auto language detection)
  2. Deterministic phonetic sound matcher (last word -> first word)
  3. Duplicate song blocker
  4. Curated song bank + Sarvam-105B real-song check
  5. Bulbul v3 host announcement + Mayura v1 translation

Usage:
  export SARVAM_API_KEY="your_real_key"
  python3 backend/e2e_audio_test.py
  python3 backend/e2e_audio_test.py --url http://127.0.0.1:8000
  python3 backend/e2e_audio_test.py --reuse-audio   # skip TTS if test_audio/*.wav exist
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"
DEFAULT_APP_URL = "https://antakshri-ai.onrender.com"
AUDIO_DIR = Path(__file__).resolve().parent.parent / "test_audio"

# Each step: (filename, player, tts_lang, spoken_text, expect_accepted, expect_gate)
TEST_SCENARIO: List[Tuple[str, str, str, str, bool, Optional[str]]] = [
    ("01_punjabi_rakhna.wav", "p1", "pa-IN", "mundian to bach ke rakhna", True, None),
    ("02_bengali_wrong_tumi.wav", "p2", "bn-IN", "tumi jake bhalobasho", False, "sound_match"),
    ("03_bengali_right_nodi.wav", "p2", "bn-IN", "nodi bhora naan", True, None),
    ("04_duplicate_repeat.wav", "p1", "bn-IN", "nodi bhora naan", False, "duplicate"),
    ("05_spam_na_na.wav", "p1", "hi-IN", "na na na na", False, "real_song"),
]


def load_env_key() -> str:
    key = os.getenv("SARVAM_API_KEY", "").strip()
    if key and key != "your_sarvam_api_key_here":
        return key
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("SARVAM_API_KEY="):
                val = line.split("=", 1)[1].strip().strip('"').strip("'")
                if val and val != "your_sarvam_api_key_here":
                    return val
    return ""


def http_json(method: str, url: str, payload: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    req_headers = {"Accept": "application/json", **(headers or {})}
    if body is not None:
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=req_headers, method=method)
    with urllib.request.urlopen(req, timeout=45) as resp:
        return json.loads(resp.read().decode("utf-8"))


def start_room(base_url: str, code: str, host_token: str) -> None:
    """Nobody can sing until the host has started the room and the countdown is over."""
    http_json("POST", f"{base_url}/api/rooms/{code}/start", headers={"X-Player-Token": host_token})
    time.sleep(3.2)


def upload_audio(url: str, audio_path: Path, player_token: str, language_code: str = "unknown") -> Dict[str, Any]:
    boundary = f"----AntakshriBoundary{uuid.uuid4().hex}"
    audio_bytes = audio_path.read_bytes()

    parts = [
        f"--{boundary}\r\n".encode("utf-8"),
        b'Content-Disposition: form-data; name="language_code"\r\n\r\n',
        language_code.encode("utf-8"),
        b"\r\n",
        f"--{boundary}\r\n".encode("utf-8"),
        f'Content-Disposition: form-data; name="audio"; filename="{audio_path.name}"\r\n'.encode("utf-8"),
        b"Content-Type: audio/wav\r\n\r\n",
        audio_bytes,
        b"\r\n",
        f"--{boundary}--\r\n".encode("utf-8"),
    ]
    body = b"".join(parts)

    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "X-Player-Token": player_token,
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def synthesize_wav(api_key: str, text: str, language_code: str, out_path: Path) -> None:
    payload = {
        "text": text,
        "target_language_code": language_code,
        "model": "bulbul:v3",
        "speaker": "shubh",
        "pace": 0.95,
    }
    data = http_json(
        "POST",
        SARVAM_TTS_URL,
        payload=payload,
        headers={"api-subscription-key": api_key},
    )
    audios = data.get("audios") or []
    if not audios:
        raise RuntimeError(f"Bulbul returned no audio for: {text!r}")
    out_path.write_bytes(base64.b64decode(audios[0]))


def main() -> int:
    parser = argparse.ArgumentParser(description="Real-audio E2E tester for Antakshri AI")
    parser.add_argument("--url", default=DEFAULT_APP_URL, help="Target server base URL")
    parser.add_argument("--reuse-audio", action="store_true", help="Reuse existing test_audio/*.wav files")
    args = parser.parse_args()

    base_url = args.url.rstrip("/")
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    print(f"\nChecking {base_url}/api/health ...")
    health = http_json("GET", f"{base_url}/api/health")
    sarvam_info = health.get("sarvam", {})
    print(f"  OK | mock_mode={sarvam_info.get('mock_mode')} | stt={sarvam_info.get('stt_model')} | tts={sarvam_info.get('tts_model')}")

    if sarvam_info.get("mock_mode"):
        print("\nERROR: Server is in MOCK_MODE=true. Live audio tests need MOCK_MODE=false on the server.")
        return 1

    # Step 1: Prepare real .wav recordings
    api_key = load_env_key()
    need_tts = any(not (AUDIO_DIR / fname).is_file() for fname, *_ in TEST_SCENARIO)
    if not args.reuse_audio or need_tts:
        if not api_key:
            print("\nERROR: Set SARVAM_API_KEY in your shell or .env to generate test .wav recordings.")
            return 1
        print(f"\nGenerating {len(TEST_SCENARIO)} real .wav recordings via Bulbul v3 into {AUDIO_DIR} ...")
        for fname, _, tts_lang, text, _, _ in TEST_SCENARIO:
            out_path = AUDIO_DIR / fname
            if args.reuse_audio and out_path.is_file():
                continue
            synthesize_wav(api_key, text, tts_lang, out_path)
            print(f"  saved {fname} ({out_path.stat().st_size:,} bytes) — [{tts_lang}] {text}")

    # Step 2: Create a fresh live Group room with 2 players
    print(f"\nCreating live test room on {base_url} ...")
    p1_res = http_json(
        "POST",
        f"{base_url}/api/rooms",
        {"host_name": "Harpreet-Bot", "language_code": "pa-IN", "mode": "group"},
    )
    room_code = p1_res["room"]["code"]
    tokens = {"p1": p1_res["token"]}

    p2_res = http_json(
        "POST",
        f"{base_url}/api/rooms/{room_code}/join",
        {"player_name": "Rina-Bot", "language_code": "bn-IN"},
    )
    tokens["p2"] = p2_res["token"]
    start_room(base_url, room_code, tokens["p1"])
    print(f"  Room: {room_code} (Harpreet-Bot [pa-IN] vs Rina-Bot [bn-IN])\n")

    # Step 3: Upload each real .wav clip and assert outcomes
    passed = 0
    for fname, who, _, original_text, expect_accepted, expect_gate in TEST_SCENARIO:
        path = AUDIO_DIR / fname
        try:
            res = upload_audio(f"{base_url}/api/rooms/{room_code}/sing-audio", path, tokens[who], "unknown")
        except urllib.error.HTTPError as exc:
            print(f"  [FAIL] {fname}: HTTP {exc.code} — {exc.read().decode('utf-8', 'replace')}")
            continue

        accepted = bool(res.get("accepted"))
        gate = res.get("gate_failed")
        transcript = res.get("transcript", "")
        lang = res.get("language_label") or res.get("language_code") or "?"
        ok = (accepted == expect_accepted) and (expect_gate is None or gate == expect_gate)
        if ok:
            passed += 1

        tag = "PASS" if ok else "FAIL"
        print(f"  [{tag}] {fname} (spoken: {original_text!r})")
        print(f"         Saaras -> [{lang}] {transcript!r}")
        print(f"         Verdict -> accepted={accepted} gate={gate} | {res.get('message', '')}")
        if res.get("announcement_text"):
            print(f"         Bulbul -> {res['announcement_text']!r}")
        print()

    total = len(TEST_SCENARIO)
    print(f"Summary: {passed}/{total} real-audio checks matched expectations.")
    return 0 if passed == total else 2


if __name__ == "__main__":
    sys.exit(main())
