"""Deterministic phonetic sound extraction for cross-lingual Antakshari.

Uses pure Python rules (NO LLM) so the starting and ending sounds are 100%
consistent across all Indian languages transliterated to Latin letters by Saaras.
"""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

# Order matters: check longer consonant digraphs before single letters.
DIGRAPHS: Tuple[str, ...] = (
    "kh",
    "gh",
    "ch",
    "jh",
    "th",
    "dh",
    "ph",
    "bh",
    "sh",
    "zh",
)

# Fold phonetically close sounds so accents/transliteration quirks don't punish players.
ALIASES: Dict[str, str] = {
    "w": "v",
    "z": "j",
    "q": "k",
    "c": "k",
    "x": "k",
    "ph": "f",
    "sh": "s",
    "zh": "l",  # Tamil/Malayalam zh (as in Tamizh, mazha) is closest to L
}

# Players rarely agree on aspiration, and Tamil/Telugu romanise a plain T as "th",
# so an aspirated sound also accepts its plain partner (KH <-> K, TH <-> T ...).
ASPIRATED: Dict[str, str] = {"KH": "K", "GH": "G", "JH": "J", "TH": "T", "DH": "D", "BH": "B"}

# Friendly display scripts for the fun akshar card across languages.
SOUND_SCRIPT_HINTS: Dict[str, Dict[str, str]] = {
    "A": {"hi-IN": "अ", "pa-IN": "ਅ", "bn-IN": "অ", "ta-IN": "அ", "te-IN": "అ", "en-IN": "A"},
    "B": {"hi-IN": "ब", "pa-IN": "ਬ", "bn-IN": "ব", "ta-IN": "ப", "te-IN": "బ", "en-IN": "B"},
    "BH": {"hi-IN": "भ", "pa-IN": "ਭ", "bn-IN": "ভ", "ta-IN": "ப", "te-IN": "భ", "en-IN": "BH"},
    "CH": {"hi-IN": "च", "pa-IN": "ਚ", "bn-IN": "চ", "ta-IN": "ச", "te-IN": "చ", "en-IN": "CH"},
    "D": {"hi-IN": "द", "pa-IN": "ਦ", "bn-IN": "দ", "ta-IN": "த", "te-IN": "ద", "en-IN": "D"},
    "DH": {"hi-IN": "ध", "pa-IN": "ਧ", "bn-IN": "ধ", "ta-IN": "த", "te-IN": "ధ", "en-IN": "DH"},
    "E": {"hi-IN": "ए", "pa-IN": "ਏ", "bn-IN": "এ", "ta-IN": "எ", "te-IN": "ఎ", "en-IN": "E"},
    "F": {"hi-IN": "फ", "pa-IN": "ਫ਼", "bn-IN": "ফ", "ta-IN": "ஃப", "te-IN": "ఫ", "en-IN": "F"},
    "G": {"hi-IN": "ग", "pa-IN": "ਗ", "bn-IN": "গ", "ta-IN": "க", "te-IN": "గ", "en-IN": "G"},
    "GH": {"hi-IN": "घ", "pa-IN": "ਘ", "bn-IN": "ঘ", "ta-IN": "க", "te-IN": "ఘ", "en-IN": "GH"},
    "H": {"hi-IN": "ह", "pa-IN": "ਹ", "bn-IN": "হ", "ta-IN": "ஹ", "te-IN": "హ", "en-IN": "H"},
    "I": {"hi-IN": "इ", "pa-IN": "ਇ", "bn-IN": "ই", "ta-IN": "இ", "te-IN": "ఇ", "en-IN": "I"},
    "J": {"hi-IN": "ज", "pa-IN": "ਜ", "bn-IN": "জ", "ta-IN": "ஜ", "te-IN": "జ", "en-IN": "J"},
    "JH": {"hi-IN": "झ", "pa-IN": "ਝ", "bn-IN": "ঝ", "ta-IN": "ஜ", "te-IN": "ఝ", "en-IN": "JH"},
    "K": {"hi-IN": "क", "pa-IN": "ਕ", "bn-IN": "ক", "ta-IN": "க", "te-IN": "క", "en-IN": "K"},
    "KH": {"hi-IN": "ख", "pa-IN": "ਖ", "bn-IN": "খ", "ta-IN": "க", "te-IN": "ఖ", "en-IN": "KH"},
    "L": {"hi-IN": "ल", "pa-IN": "ਲ", "bn-IN": "ল", "ta-IN": "ல", "te-IN": "ల", "en-IN": "L"},
    "M": {"hi-IN": "म", "pa-IN": "ਮ", "bn-IN": "ম", "ta-IN": "ம", "te-IN": "మ", "en-IN": "M"},
    "N": {"hi-IN": "न", "pa-IN": "ਨ", "bn-IN": "ন", "ta-IN": "ந", "te-IN": "న", "en-IN": "N"},
    "O": {"hi-IN": "ओ", "pa-IN": "ਓ", "bn-IN": "ও", "ta-IN": "ஒ", "te-IN": "ఒ", "en-IN": "O"},
    "P": {"hi-IN": "प", "pa-IN": "ਪ", "bn-IN": "প", "ta-IN": "ப", "te-IN": "ప", "en-IN": "P"},
    "R": {"hi-IN": "र", "pa-IN": "ਰ", "bn-IN": "র", "ta-IN": "ர", "te-IN": "ర", "en-IN": "R"},
    "S": {"hi-IN": "स", "pa-IN": "ਸ", "bn-IN": "স", "ta-IN": "ச", "te-IN": "స", "en-IN": "S"},
    "T": {"hi-IN": "त", "pa-IN": "ਤ", "bn-IN": "ত", "ta-IN": "த", "te-IN": "త", "en-IN": "T"},
    "TH": {"hi-IN": "थ", "pa-IN": "ਥ", "bn-IN": "থ", "ta-IN": "த", "te-IN": "థ", "en-IN": "TH"},
    "U": {"hi-IN": "उ", "pa-IN": "ਉ", "bn-IN": "উ", "ta-IN": "உ", "te-IN": "ఉ", "en-IN": "U"},
    "V": {"hi-IN": "व", "pa-IN": "ਵ", "bn-IN": "ব", "ta-IN": "வ", "te-IN": "వ", "en-IN": "V"},
    "Y": {"hi-IN": "य", "pa-IN": "ਯ", "bn-IN": "য", "ta-IN": "ய", "te-IN": "య", "en-IN": "Y"},
}

FILLER_WORDS = {"hmm", "hm", "uh", "um", "ah", "aah", "oh", "ooh", "la", "laa", "nan"}


def extract_words(text: str) -> List[str]:
    """Return alphabetic Latin words from transliterated text."""
    joined = re.sub(r"['\u2019]", "", text or "")  # keep "don't" as one word
    raw_words = re.findall(r"[A-Za-z]+", joined)
    cleaned = [w.lower() for w in raw_words if w.strip()]
    # Drop pure trailing vocal noise only if there are real words left.
    non_filler = [w for w in cleaned if w not in FILLER_WORDS]
    return non_filler if non_filler else cleaned


def normalize_sound(token: str) -> str:
    lowered = token.lower()
    return ALIASES.get(lowered, lowered).upper()


def _last_sound_token(letters: str) -> str:
    """Return the consonant that carries the final syllable of a word."""
    trimmed = letters.rstrip("aeiou")
    had_vowel = trimmed != letters
    if trimmed.endswith("y"):
        if had_vowel:
            return "y"  # piya, gaye, kya: the last syllable is ya/ye
        trimmed = trimmed.rstrip("aeiouy")  # baby, day: y is only a vowel here
    if not trimmed:
        return letters[-1]
    if trimmed.endswith("ng"):
        return "g"  # rang, sang: no song starts with NG
    for dg in DIGRAPHS:
        if trimmed.endswith(dg):
            return dg
    return trimmed[-1]


def _sound_from_word(word: str, from_end: bool) -> str:
    letters = re.sub(r"[^a-z]", "", word.lower())
    if not letters:
        return ""
    letters = re.sub(r"c*ch+", "ch", letters)  # achha, bachcha -> ach-a

    if from_end:
        return normalize_sound(_last_sound_token(letters))
    for dg in DIGRAPHS:
        if letters.startswith(dg):
            return normalize_sound(dg)
    return normalize_sound(letters[0])


def get_first_sound(translit_text: str) -> Tuple[str, str]:
    """Return (sound_code, first_word) from transliterated text."""
    words = extract_words(translit_text)
    if not words:
        return "", ""
    return _sound_from_word(words[0], from_end=False), words[0]


def get_last_sound(translit_text: str) -> Tuple[str, str]:
    """Return (sound_code, last_word) from transliterated text."""
    words = extract_words(translit_text)
    if not words:
        return "", ""
    return _sound_from_word(words[-1], from_end=True), words[-1]


def sounds_match(target_sound: str, candidate_sound: str) -> bool:
    if not target_sound or not candidate_sound:
        return False
    target, candidate = normalize_sound(target_sound), normalize_sound(candidate_sound)
    return ASPIRATED.get(target, target) == ASPIRATED.get(candidate, candidate)


def get_script_hints(sound: str) -> Dict[str, str]:
    key = normalize_sound(sound)
    return SOUND_SCRIPT_HINTS.get(key, {"en-IN": key, "hi-IN": key})
