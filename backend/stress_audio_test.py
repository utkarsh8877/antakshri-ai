"""Multilingual real-audio stress-test harness for Antakshri AI.

Covers all 10 Indian languages + English and tricky singing edge cases:
- Cross-lingual sound matching across scripts
- Digraphs (kh, ch, sh, th, dh, bh, ph) & phonetic aliases (v/w, sh/s, ph/f)
- Held/elongated vowels
- Real song recognition + spam rejection

Every generated .wav is cached under test_audio/stress/ so you only pay TTS
credits once and can re-run infinitely while tuning phonetics.py or songs.txt.
Saves a detailed JSON accuracy report to test_audio/stress_report.json.

Usage:
  python3 backend/stress_audio_test.py
  python3 backend/stress_audio_test.py --reuse-audio
  python3 backend/stress_audio_test.py --url http://127.0.0.1:8000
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
STRESS_DIR = Path(__file__).resolve().parent.parent / "test_audio" / "stress"
REPORT_FILE = Path(__file__).resolve().parent.parent / "test_audio" / "stress_report.json"

# (id, language_code, spoken_line, expected_first_sound, expected_last_sound)
CASES: List[Tuple[str, str, str, str, str]] = [
    ("hi_kesariya", "hi-IN", "kesariya tera ishq hai piya", "K", "Y"),
    ("pa_mundian", "pa-IN", "mundian to bach ke rakhna", "M", "N"),
    ("bn_nodi", "bn-IN", "nodi bhora dheu", "N", "DH"),
    ("ta_rowdy", "ta-IN", "rowdy baby", "R", "B"),
    ("te_naatu", "te-IN", "naatu naatu naatu", "N", "T"),
    ("mr_zingaat", "mr-IN", "zingaat", "J", "T"),
    ("gu_chogada", "gu-IN", "chogada tara rangila tara", "CH", "R"),
    ("kn_butta", "kn-IN", "ra ra rakkamma", "R", "M"),
    ("ml_jimikki", "ml-IN", "jimikki kammal", "J", "L"),
    ("od_rangabati", "od-IN", "rangabati rangabati", "R", "T"),
    ("en_shape", "en-IN", "shape of you", "S", "Y"),
    ("edge_digraph_kh", "hi-IN", "khuda jaane", "KH", "N"),
    ("edge_held_vowel", "hi-IN", "dil de diya naaaa", "D", "N"),
    ("edge_alias_vw", "ta-IN", "munbe vaa", "M", "V"),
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


def synthesize_wav(api_key: str, text: str, language_code: str, out_path: Path) -> None:
    data = http_json(
        "POST",
        SARVAM_TTS_URL,
        payload={
            "text": text,
            "target_language_code": language_code,
            "model": "bulbul:v3",
            "speaker": "shubh",
            "pace": 0.95,
        },
        headers={"api-subscription-key": api_key},
    )
    audios = data.get("audios") or []
    if not audios:
        raise RuntimeError(f"Bulbul returned no audio for: {text!r}")
    out_path.write_bytes(base64.b64decode(audios[0]))


def start_room(base_url: str, code: str, host_token: str) -> None:
    """Nobody can sing until the host has started the room and the countdown is over."""
    http_json("POST", f"{base_url}/api/rooms/{code}/start", headers={"X-Player-Token": host_token})
    time.sleep(3.2)


def upload_audio(url: str, audio_path: Path, token: str) -> Dict[str, Any]:
    boundary = f"----AntakshriStress{uuid.uuid4().hex}"
    body = b"".join([
        f"--{boundary}\r\n".encode(),
        b'Content-Disposition: form-data; name="language_code"\r\n\r\nunknown\r\n',
        f"--{boundary}\r\n".encode(),
        f'Content-Disposition: form-data; name="audio"; filename="{audio_path.name}"\r\n'.encode(),
        b"Content-Type: audio/wav\r\n\r\n",
        audio_path.read_bytes(),
        b"\r\n",
        f"--{boundary}--\r\n".encode(),
    ])
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "X-Player-Token": token,
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Multilingual real-audio stress test for Antakshri AI")
    parser.add_argument("--url", default=DEFAULT_APP_URL)
    parser.add_argument("--reuse-audio", action="store_true")
    args = parser.parse_args()

    base_url = args.url.rstrip("/")
    STRESS_DIR.mkdir(parents=True, exist_ok=True)
    api_key = load_env_key()

    results: List[Dict[str, Any]] = []
    passed = 0

    for case_id, lang, line, exp_first, exp_last in CASES:
        wav_path = STRESS_DIR / f"{case_id}.wav"
        if not (args.reuse_audio and wav_path.is_file()):
            if not api_key:
                print("ERROR: Set SARVAM_API_KEY in .env or shell to generate stress-test clips.")
                return 1
            synthesize_wav(api_key, line, lang, wav_path)

        # Fresh solo-like group room per clip so target_sound=None (tests pure recognition + extraction).
        room_res = http_json(
            "POST",
            f"{base_url}/api/rooms",
            {"host_name": "StressBot", "language_code": lang, "mode": "group"},
        )
        code = room_res["room"]["code"]
        token = room_res["token"]
        start_room(base_url, code, token)

        try:
            res = upload_audio(f"{base_url}/api/rooms/{code}/sing-audio", wav_path, token)
        except urllib.error.HTTPError as exc:
            entry = {"id": case_id, "lang": lang, "spoken": line, "error": f"HTTP {exc.code}"}
            results.append(entry)
            print(f"[FAIL] {case_id} ({lang}): HTTP {exc.code}")
            continue

        got_first = res.get("first_sound") or ""
        got_last = res.get("next_sound") or ""
        transcript = res.get("transcript") or ""
        ok = bool(res.get("accepted")) and got_first == exp_first and got_last == exp_last
        if ok:
            passed += 1

        entry = {
            "id": case_id,
            "lang": lang,
            "spoken": line,
            "transcript": transcript,
            "detected_lang": res.get("language_code"),
            "song_title": res.get("song_title"),
            "expected": {"first": exp_first, "last": exp_last},
            "got": {"first": got_first, "last": got_last},
            "accepted": res.get("accepted"),
            "gate_failed": res.get("gate_failed"),
            "ok": ok,
        }
        results.append(entry)
        tag = "PASS" if ok else "FAIL"
        print(
            f"[{tag}] {case_id:16s} [{lang}] heard={transcript!r} "
            f"first={got_first}(exp {exp_first}) last={got_last}(exp {exp_last}) "
            f"title={res.get('song_title')!r}"
        )

    REPORT_FILE.write_text(json.dumps({"passed": passed, "total": len(CASES), "results": results}, indent=2), encoding="utf-8")
    print(f"\nStress Summary: {passed}/{len(CASES)} passed. Report saved to {REPORT_FILE}")
    return 0 if passed == len(CASES) else 2


if __name__ == "__main__":
    sys.exit(main())
