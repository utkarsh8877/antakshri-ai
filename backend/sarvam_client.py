"""Sarvam AI client for Antakshari AI.

Integrates three Sarvam APIs using a single SARVAM_API_KEY:
1. Saaras (saaras:v4)  -> Speech-to-Text in `translit` mode (English/Latin letters)
2. Sarvam-105B (/v2)   -> Real-song verifier (NEVER used for letter matching!)
3. Bulbul (bulbul:v3)  -> Voice host announcing the next sound ("ab N se gaao!")

Supports MOCK_MODE=true (or missing API key) so the UI & game loop work without
spending credits.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, Optional

try:
    import httpx
except ImportError:  # pragma: no cover - required only for live Sarvam API calls
    httpx = None  # type: ignore

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # pragma: no cover
    pass

SARVAM_BASE = "https://api.sarvam.ai"

ANNOUNCE_TEMPLATES: Dict[str, str] = {
    "hi-IN": "Ab {letter} se gaao!",
    "pa-IN": "Hun {letter} ton gaao!",
    "bn-IN": "Ebar {letter} diye gao!",
    "ta-IN": "Ippo {letter}-la paadunga!",
    "te-IN": "Ippudu {letter} tho paadandi!",
    "mr-IN": "Aata {letter} varun ga!",
    "gu-IN": "Have {letter} parthi gao!",
    "kn-IN": "Iga {letter} inda haadi!",
    "ml-IN": "Ippo {letter}-il paadoo!",
    "en-IN": "Your turn! Sing from {letter}!",
}

# Known fun songs for instant heuristic/mock verification during demos.
DEMO_REAL_SONGS: Dict[str, Dict[str, str]] = {
    "lag ja gale": {"title": "Lag Ja Gale", "language": "hi-IN"},
    "kal ho naa ho": {"title": "Kal Ho Naa Ho", "language": "hi-IN"},
    "tunak tunak": {"title": "Tunak Tunak Tun", "language": "pa-IN"},
    "mundian to bach": {"title": "Mundian To Bach Ke", "language": "pa-IN"},
    "naatu naatu": {"title": "Naatu Naatu", "language": "te-IN"},
    "nodi bhora": {"title": "Nodi Bhora Dheu", "language": "bn-IN"},
    "nodi": {"title": "Nodi Bhora Dheu", "language": "bn-IN"},
    "tumi jake": {"title": "Tumi Jake Bhalobasho", "language": "bn-IN"},
    "ami je tomar": {"title": "Ami Je Tomar", "language": "bn-IN"},
    "munbe vaa": {"title": "Munbe Vaa", "language": "ta-IN"},
    "rowdy baby": {"title": "Rowdy Baby", "language": "ta-IN"},
    "kesariya": {"title": "Kesariya", "language": "hi-IN"},
    "chaiyya chaiyya": {"title": "Chaiyya Chaiyya", "language": "hi-IN"},
    "channa mereya": {"title": "Channa Mereya", "language": "hi-IN"},
    "dilbaro": {"title": "Dilbaro", "language": "hi-IN"},
    "tum hi ho": {"title": "Tum Hi Ho", "language": "hi-IN"},
    "apna bana le": {"title": "Apna Bana Le", "language": "hi-IN"},
    "brown munde": {"title": "Brown Munde", "language": "pa-IN"},
    "laung da lashkara": {"title": "Laung Da Lashkara", "language": "pa-IN"},
    "lover": {"title": "Lover", "language": "pa-IN"},
}

LANGUAGE_LABELS: Dict[str, str] = {
    "hi-IN": "Hindi",
    "pa-IN": "Punjabi",
    "bn-IN": "Bengali",
    "ta-IN": "Tamil",
    "te-IN": "Telugu",
    "mr-IN": "Marathi",
    "gu-IN": "Gujarati",
    "kn-IN": "Kannada",
    "ml-IN": "Malayalam",
    "or-IN": "Odia",
    "as-IN": "Assamese",
    "en-IN": "English",
    "unknown": "Auto",
}


def build_announcement_text(next_sound: str, language_code: str = "hi-IN") -> str:
    template = ANNOUNCE_TEMPLATES.get(language_code, ANNOUNCE_TEMPLATES["hi-IN"])
    return template.format(letter=next_sound.upper())


class SarvamClient:
    def __init__(self) -> None:
        self.api_key = os.getenv("SARVAM_API_KEY", "").strip()
        env_mock = os.getenv("MOCK_MODE", "true").strip().lower() in ("1", "true", "yes")
        self.has_real_key = bool(self.api_key and self.api_key != "your_sarvam_api_key_here")
        self.mock_mode = env_mock or not self.has_real_key
        self.stt_model = os.getenv("SARVAM_STT_MODEL", "saaras:v4").strip()
        self.tts_model = os.getenv("SARVAM_TTS_MODEL", "bulbul:v3").strip()
        self.tts_speaker = os.getenv("SARVAM_TTS_SPEAKER", "shubh").strip()
        self.chat_model = os.getenv("SARVAM_CHAT_MODEL", "sarvam-105b").strip()

    @property
    def status(self) -> Dict[str, Any]:
        return {
            "mock_mode": self.mock_mode,
            "has_api_key": self.has_real_key,
            "stt_model": self.stt_model,
            "tts_model": self.tts_model,
            "chat_model": self.chat_model,
        }

    def _headers(self) -> Dict[str, str]:
        return {"api-subscription-key": self.api_key}

    async def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: str = "singing.webm",
        content_type: str = "audio/webm",
        language_code: str = "unknown",
    ) -> Dict[str, Any]:
        """Run Saaras v4 in translit mode to get Latin/English letters."""
        if self.mock_mode:
            return {
                "transcript": "",
                "language_code": language_code if language_code != "unknown" else "hi-IN",
                "mock": True,
                "error": (
                    "Mock mode is active. Use the lyrics/demo buttons, or add SARVAM_API_KEY "
                    "and set MOCK_MODE=false in .env for live mic transcription."
                ),
            }

        data = {
            "model": self.stt_model,
            "mode": "translit",
            "language_code": language_code or "unknown",
        }
        files = {"file": (filename, audio_bytes, content_type or "audio/webm")}

        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{SARVAM_BASE}/speech-to-text",
                headers=self._headers(),
                data=data,
                files=files,
            )
            resp.raise_for_status()
            payload = resp.json()

        return {
            "transcript": payload.get("transcript", "").strip(),
            "language_code": payload.get("language_code") or language_code or "unknown",
            "mock": False,
        }

    async def verify_real_song(self, translit_text: str, language_code: str = "unknown") -> Dict[str, Any]:
        """Check whether the lyric looks like a real song (NOT letter matching!)."""
        cleaned = (translit_text or "").strip()
        words = re.findall(r"[A-Za-z]+", cleaned)
        if len(words) < 2:
            return {
                "is_real_song": False,
                "song_title": None,
                "language": language_code,
                "confidence": 0.95,
                "reason": "Too short! Sing at least a short line of a real song.",
                "source": "rule",
            }

        # Catch obvious spam like "na na na na"
        unique_words = {w.lower() for w in words}
        if len(unique_words) == 1:
            return {
                "is_real_song": False,
                "song_title": None,
                "language": language_code,
                "confidence": 0.95,
                "reason": f'Nice try! Repeating "{words[0]}" is not a song lyric.',
                "source": "rule",
            }

        if self.mock_mode:
            lowered = cleaned.lower()
            for key, info in DEMO_REAL_SONGS.items():
                if key in lowered:
                    return {
                        "is_real_song": True,
                        "song_title": info["title"],
                        "language": info["language"],
                        "confidence": 0.92,
                        "reason": f'Matched "{info["title"]}" (demo verifier).',
                        "source": "mock",
                    }
            # In mock mode, allow reasonably multi-word inputs so friends can test freely.
            return {
                "is_real_song": True,
                "song_title": None,
                "language": language_code,
                "confidence": 0.65,
                "reason": "Accepted in demo mode (set MOCK_MODE=false for live Sarvam-105B verification).",
                "source": "mock",
            }

        prompt = (
            "You are the song-validity judge for a multilingual Indian Antakshari game.\n"
            "Given a short transliterated line sung by a player (from speech-to-text, so minor "
            "spelling variations are fine), decide whether it is a real song lyric in any Indian "
            "language or English, versus gibberish or random filler words.\n"
            "Do NOT judge starting or ending letters.\n"
            "Respond ONLY with valid JSON: "
            '{"is_real_song": true/false, "song_title": string or null, '
            '"language": string, "confidence": 0.0-1.0, "reason": "short fun explanation"}'
        )

        payload = {
            "model": self.chat_model,
            "temperature": 0.1,
            "max_tokens": 220,
            "messages": [
                {"role": "system", "content": prompt},
                {
                    "role": "user",
                    "content": f'Detected language: {language_code}\nSung lyric (transliterated): "{cleaned}"',
                },
            ],
        }

        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    f"{SARVAM_BASE}/v2/chat/completions",
                    headers={
                        "api-subscription-key": self.api_key,
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()

            raw_content = data["choices"][0]["message"]["content"].strip()
            match = re.search(r"\{.*\}", raw_content, re.DOTALL)
            parsed = json.loads(match.group(0) if match else raw_content)
            return {
                "is_real_song": bool(parsed.get("is_real_song", True)),
                "song_title": parsed.get("song_title") or None,
                "language": parsed.get("language") or language_code,
                "confidence": float(parsed.get("confidence", 0.7)),
                "reason": str(parsed.get("reason", "Checked by Sarvam-105B.")),
                "source": self.chat_model,
            }
        except Exception as exc:
            # Fail open on transient verifier errors so the party game keeps moving.
            return {
                "is_real_song": True,
                "song_title": None,
                "language": language_code,
                "confidence": 0.5,
                "reason": f"Song verifier unavailable ({type(exc).__name__}); letting it slide!",
                "source": "fallback",
            }

    async def synthesize_announcement(
        self,
        next_sound: str,
        target_language_code: str = "hi-IN",
    ) -> Dict[str, Any]:
        """Generate Bulbul voice audio announcing the next starting sound."""
        text = build_announcement_text(next_sound, target_language_code)
        if self.mock_mode:
            return {
                "text": text,
                "audio_base64": None,
                "language_code": target_language_code,
                "mock": True,
            }

        payload = {
            "text": text,
            "target_language_code": target_language_code if target_language_code in ANNOUNCE_TEMPLATES else "hi-IN",
            "model": self.tts_model,
            "speaker": self.tts_speaker,
            "pace": 1.05,
        }

        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    f"{SARVAM_BASE}/text-to-speech",
                    headers={
                        "api-subscription-key": self.api_key,
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
            audios = data.get("audios") or []
            return {
                "text": text,
                "audio_base64": audios[0] if audios else None,
                "language_code": target_language_code,
                "mock": False,
            }
        except Exception:
            return {
                "text": text,
                "audio_base64": None,
                "language_code": target_language_code,
                "mock": True,
            }
