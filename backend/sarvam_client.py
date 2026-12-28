"""Sarvam AI client for Antakshari AI.

Integrates five Sarvam products using a single SARVAM_API_KEY:
1. Saaras (saaras:v4)  -> Speech-to-Text in `translit` mode (English/Latin letters)
2. Sarvam-105B (/v2)   -> Real-song verifier (NEVER used for letter matching!)
3. Bulbul (bulbul:v3)  -> Voice host announcing the next sound ("ab N se gaao!")
4. Mayura (mayura:v1)  -> Hints and song cards in each player's own language
5. Sarvam Prism        -> How likely a line is gibberish, or just someone talking

Supports MOCK_MODE=true (or missing API key) so the UI & game loop work without
spending credits.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from .songbank import SongBank, title_was_sung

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
MAX_KEYTERMS = 50  # Saaras takes no more, and up to 64 characters each
GIBBERISH_CERTAINTY = 0.8  # below this, the singer gets the benefit of the doubt
# From this probability of plain talk, a line is turned away. None: only watch and report the scores.
# Measured on 195 lines: 0.85 stops 18 of 40 lines of talk and 3 of 155 songs. At 0.65 it is 29 and
# 16, because misheard songs often look like talk.
TALK_CERTAINTY: Optional[float] = 0.85
logger = logging.getLogger("antakshri.sarvam")

SUNG_LINE = (
    "This is a line from a player in a singing game, in an Indian language or English, written in "
    "Latin letters by speech-to-text. "
)
PRISM_QUESTIONS = {
    "gibberish": {
        "type": "noul",
        "instructions": (
            "This is a line sung in an Indian language or English, written in Latin "
            "letters by speech-to-text. Is it gibberish?"
        ),
        "criteria": {
            "true": "Keyboard mashing or made-up sounds, with almost no real word in any language.",
            "false": "It has real words, even if they are misspelt, misheard or in mixed languages.",
        },
    },
    "talking": {
        "type": "noul",
        "instructions": SUNG_LINE + "Is the player just talking instead of singing?",
        "criteria": {
            "true": (
                "Everyday talk that no song would contain: errands, food orders, work, school, travel, "
                "gadgets, appointments, or asking someone nearby for something."
            ),
            "false": (
                "It could be a song title or lyric: love, longing, dance, faith, nature, or a catchy or "
                "repeated phrase. Many real songs sound like simple questions or chat."
            ),
        },
    },
    "lyric": {
        "type": "noul",
        "instructions": SUNG_LINE + "Could it be the title or a line of a song?",
    },
}

TALK = {
    "is_real_song": False,
    "song_title": None,
    "reason": "That sounds like talking. Sing a line from a song!",
    "source": "prism",
}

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
    "od-IN": "Ebe {letter} ru gaa!",
    "en-IN": "Your turn! Sing from {letter}!",
}

# What the AI player says before its song.
MY_TURN_TEMPLATES: Dict[str, str] = {
    "hi-IN": "Meri baari! {title}!",
    "pa-IN": "Meri vaari! {title}!",
    "bn-IN": "Ebar amar pala! {title}!",
    "ta-IN": "Ippo en turn! {title}!",
    "te-IN": "Ippudu naa turn! {title}!",
    "mr-IN": "Aata maazi paali! {title}!",
    "gu-IN": "Have maro vaaro! {title}!",
    "kn-IN": "Iga nanna turn! {title}!",
    "ml-IN": "Ini ente turn! {title}!",
    "od-IN": "Ebe mo pali! {title}!",
    "en-IN": "My turn! {title}!",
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
    "od-IN": "Odia",
    "as-IN": "Assamese",
    "en-IN": "English",
    "unknown": "Auto",
}


def build_announcement_text(next_sound: str, language_code: str = "hi-IN") -> str:
    template = ANNOUNCE_TEMPLATES.get(language_code, ANNOUNCE_TEMPLATES["hi-IN"])
    return template.format(letter=next_sound.upper())


def extract_json(content: Optional[str]) -> Dict[str, Any]:
    """Pull the JSON object out of an LLM reply; raises ValueError if there is none."""
    match = re.search(r"\{.*\}", content or "", re.DOTALL)
    if not match:
        raise ValueError("The model returned no JSON")
    return json.loads(match.group(0))


class SarvamClient:
    def __init__(self, bank: Optional[SongBank] = None) -> None:
        self.bank = bank or SongBank()
        self._translations: Dict[Tuple[str, str], str] = {}
        self.api_key = os.getenv("SARVAM_API_KEY", "").strip()
        env_mock = os.getenv("MOCK_MODE", "true").strip().lower() in ("1", "true", "yes")
        self.has_real_key = bool(self.api_key and self.api_key != "your_sarvam_api_key_here")
        self.mock_mode = env_mock or not self.has_real_key
        self.stt_model = os.getenv("SARVAM_STT_MODEL", "saaras:v4").strip()
        self.use_keyterms = os.getenv("SARVAM_KEYTERMS", "false").strip().lower() in ("1", "true", "yes")
        self.tts_model = os.getenv("SARVAM_TTS_MODEL", "bulbul:v3").strip()
        self.tts_speaker = os.getenv("SARVAM_TTS_SPEAKER", "shubh").strip()
        self.decision_model = os.getenv("SARVAM_DECISION_MODEL", "sarvam-prism").strip()
        self.chat_model = os.getenv("SARVAM_CHAT_MODEL", "sarvam-105b-conversations").strip()

    @property
    def status(self) -> Dict[str, Any]:
        return {
            "mock_mode": self.mock_mode,
            "has_api_key": self.has_real_key,
            "stt_model": self.stt_model,
            "tts_model": self.tts_model,
            "chat_model": self.chat_model,
            "decision_model": self.decision_model,
        }

    def _headers(self) -> Dict[str, str]:
        return {"api-subscription-key": self.api_key}

    async def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: str = "singing.webm",
        content_type: str = "audio/webm",
        language_code: str = "unknown",
        keyterms: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Run Saaras v4 in translit mode to get Latin/English letters.

        Keyterms nudge it towards those words. They are off by default: in tests Saaras often
        wrote a different song from the list instead of the one that was sung.
        """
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
        if keyterms and self.use_keyterms and self.stt_model == "saaras:v4":  # the only model that takes them
            data["keyterms"] = json.dumps([term[:64] for term in keyterms[:MAX_KEYTERMS]], ensure_ascii=False)
        files = {"file": (filename, audio_bytes, content_type or "audio/webm")}

        async with httpx.AsyncClient(timeout=30.0) as client:
            url = f"{SARVAM_BASE}/speech-to-text"
            resp = await client.post(url, headers=self._headers(), data=data, files=files)
            if resp.status_code in (400, 422) and data.pop("keyterms", None):
                logger.warning("Saaras refused the keyterms: %s", resp.text[:200])
                resp = await client.post(url, headers=self._headers(), data=data, files=files)
            resp.raise_for_status()
            payload = resp.json()

        return {
            "transcript": payload.get("transcript", "").strip(),
            "language_code": payload.get("language_code") or language_code or "unknown",
            "mock": False,
        }

    async def judge_line(self, line: str) -> Dict[str, float]:
        """Sarvam Prism's probability for each of PRISM_QUESTIONS, or nothing if it can't say."""
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                resp = await client.post(
                    f"{SARVAM_BASE}/v2/systemone",
                    headers={**self._headers(), "Content-Type": "application/json"},
                    json={
                        "model": self.decision_model,
                        "state": line,
                        "questions": PRISM_QUESTIONS,
                    },
                )
                resp.raise_for_status()
                return {name: float(answer["noul"]) for name, answer in resp.json()["answers"].items()}
        except Exception as exc:
            logger.warning("Prism failed: %s: %s", type(exc).__name__, exc)
            return {}

    @staticmethod
    def _is_talk(judged: Dict[str, float]) -> bool:
        return TALK_CERTAINTY is not None and judged.get("talking", 0.0) >= TALK_CERTAINTY

    async def verify_real_song(self, translit_text: str, language_code: str = "unknown") -> Dict[str, Any]:
        """Check whether the lyric looks like a real song (NOT letter matching!)."""
        cleaned = (translit_text or "").strip()
        # Songs on our list need no LLM call: instant and always right. This runs before the
        # spam rules because many real titles are one word (Kesariya) or repeat (Chaiyya Chaiyya).
        known = self.bank.identify(cleaned)
        if known:
            return {
                "is_real_song": True,
                "song_title": known.title,
                "language": known.language_code,
                "about": known.about,
                "confidence": 0.95,
                "reason": f'Matched "{known.title}" on the song list.',
                "source": "song_list",
            }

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
            "spelling variations are fine), give one verdict:\n"
            '- "real": you recognise it as a line from a real song in any Indian language or English.\n'
            '- "unsure": it has real words but you do not recognise the song. Misheard, mixed-language, '
            "repeated or odd-looking lines belong here. There are far more songs than you know.\n"
            '- "gibberish": almost none of it is a word in any language, only keyboard mashing or '
            "made-up sounds.\n"
            "Only give song_title if you are sure of it, otherwise null. Never guess a title. "
            "Write it in Latin letters.\n"
            "Do NOT judge starting or ending letters.\n"
            "Respond ONLY with valid JSON: "
            '{"verdict": "real"/"unsure"/"gibberish", "song_title": string or null, '
            '"film_or_artist": string or null, "confidence": 0.0-1.0, "reason": "short fun explanation"}'
        )

        payload = {
            "model": self.chat_model,
            "temperature": 0.1,
            # sarvam-105b spends reasoning tokens from this budget first; too small a
            # number leaves the answer empty.
            "max_tokens": 400 if self.chat_model.endswith("-conversations") else 4096,
            "messages": [
                {"role": "system", "content": prompt},
                {
                    "role": "user",
                    "content": f'Detected language: {language_code}\nSung lyric (transliterated): "{cleaned}"',
                },
            ],
        }

        # Prism judges the line while 105B looks for the song, so the player waits only once.
        prism = asyncio.create_task(self.judge_line(cleaned))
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

            parsed = extract_json(data["choices"][0]["message"].get("content"))
            verdict = parsed.get("verdict")
            if verdict not in ("real", "unsure", "gibberish"):
                raise ValueError(f"Unknown verdict {verdict!r}")
            judged = await prism
            gibberish = judged.get("gibberish")
            checks = {"verdict": verdict, "named": parsed.get("song_title"), "by": parsed.get("film_or_artist"), **judged}
            # If Prism is unavailable, 105B's own verdict stands.
            if verdict == "gibberish" and gibberish is not None and gibberish < GIBBERISH_CERTAINTY:
                verdict = "unsure"
            elif verdict == "unsure" and gibberish is not None and gibberish >= GIBBERISH_CERTAINTY:
                verdict = "gibberish"
            title = parsed.get("song_title") or None
            listed = self.bank.find_title(title)
            # The model often names the wrong song, so the host only repeats a title that is
            # on our list or was actually sung.
            if verdict != "real" or not (listed or title_was_sung(title, cleaned)):
                title = listed = None
            source = parsed.get("film_or_artist")
            # A title the model knows beats Prism: plenty of real songs sound like chat.
            if verdict != "gibberish" and not title and self._is_talk(judged):
                return {**TALK, "language": language_code, "confidence": judged["talking"], "checks": checks}
            about = listed.about if listed else (f"{title}. It comes from: {source}." if title and source else None)
            return {
                "is_real_song": verdict != "gibberish",
                # A real song it doesn't know still counts, for fewer points.
                "unverified": verdict == "unsure",
                "song_title": listed.title if listed else title,
                "language": listed.language_code if listed else language_code,
                "about": about,
                "confidence": float(parsed.get("confidence") or 0.7),
                "reason": str(parsed.get("reason") or "Checked by Sarvam 105B."),
                "source": self.chat_model,
                "checks": checks,
            }
        except Exception as exc:
            # Keep the party moving, but say so: the game gives fewer points for these.
            logger.warning("Song check failed: %s: %s", type(exc).__name__, exc)
            judged = await prism
            gibberish = judged.get("gibberish")
            if self._is_talk(judged):
                return {**TALK, "language": language_code, "confidence": judged["talking"], "checks": judged}
            return {
                "is_real_song": gibberish is None or gibberish < GIBBERISH_CERTAINTY,
                "unverified": True,
                "song_title": None,
                "language": language_code,
                "confidence": 0.0,
                "reason": "That doesn't sound like real words. Try another line!",
                "source": "fallback",
                "checks": judged,
            }

    async def translate(self, text: str, language_code: str) -> str:
        """Translate short English text for a player; falls back to English."""
        if self.mock_mode or language_code == "en-IN" or language_code not in ANNOUNCE_TEMPLATES:
            return text
        key = (text, language_code)
        if key in self._translations:
            return self._translations[key]
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    f"{SARVAM_BASE}/translate",
                    headers=self._headers(),
                    json={
                        "input": text,
                        "source_language_code": "en-IN",
                        "target_language_code": language_code,
                        "model": "mayura:v1",
                        "mode": "modern-colloquial",
                    },
                )
                resp.raise_for_status()
                translated = resp.json().get("translated_text") or text
        except Exception as exc:
            logger.warning("Translation failed: %s: %s", type(exc).__name__, exc)
            return text
        if len(self._translations) > 2000:
            self._translations.clear()
        self._translations[key] = translated
        return translated

    async def synthesize_announcement(
        self,
        next_sound: str,
        target_language_code: str = "hi-IN",
        song_title: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Bulbul names the song (if known) and calls the next starting sound."""
        text = build_announcement_text(next_sound, target_language_code)
        if song_title:
            text = f"{song_title}! {text}"
        return await self.speak(text, target_language_code)

    async def speak(self, text: str, target_language_code: str = "hi-IN") -> Dict[str, Any]:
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
        except Exception as exc:
            logger.warning("Bulbul failed: %s: %s", type(exc).__name__, exc)
            return {
                "text": text,
                "audio_base64": None,
                "language_code": target_language_code,
                "mock": True,
            }
