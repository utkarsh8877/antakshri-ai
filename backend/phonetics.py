"""Deterministic phonetic sound extraction for cross-lingual Antakshari.

Uses pure Python rules (NO LLM) so the starting and ending sounds are 100%
consistent across all Indian languages transliterated to Latin letters by Saaras.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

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

# From the letters people find songs for quickly to the ones that leave them stuck.
# A judgement call, not a measurement: reorder it freely.
EASY_TO_HARD = ("S", "A", "D", "M", "K", "H", "J", "T", "P", "B", "Y", "N", "CH", "R", "G", "L", "V", "E", "I", "O", "U", "F")

# Friendly display scripts for the fun akshar card across languages.
SOUND_SCRIPT_HINTS: Dict[str, Dict[str, str]] = {
    "A": {
        "hi-IN": "अ", "pa-IN": "ਅ", "bn-IN": "অ", "ta-IN": "அ", "te-IN": "అ", "mr-IN": "अ",
        "gu-IN": "અ", "kn-IN": "ಅ", "ml-IN": "അ", "od-IN": "ଅ", "en-IN": "A",
    },
    "B": {
        "hi-IN": "ब", "pa-IN": "ਬ", "bn-IN": "ব", "ta-IN": "ப", "te-IN": "బ", "mr-IN": "ब",
        "gu-IN": "બ", "kn-IN": "ಬ", "ml-IN": "ബ", "od-IN": "ବ", "en-IN": "B",
    },
    "BH": {
        "hi-IN": "भ", "pa-IN": "ਭ", "bn-IN": "ভ", "ta-IN": "ப", "te-IN": "భ", "mr-IN": "भ",
        "gu-IN": "ભ", "kn-IN": "ಭ", "ml-IN": "ഭ", "od-IN": "ଭ", "en-IN": "BH",
    },
    "CH": {
        "hi-IN": "च", "pa-IN": "ਚ", "bn-IN": "চ", "ta-IN": "ச", "te-IN": "చ", "mr-IN": "च",
        "gu-IN": "ચ", "kn-IN": "ಚ", "ml-IN": "ച", "od-IN": "ଚ", "en-IN": "CH",
    },
    "D": {
        "hi-IN": "द", "pa-IN": "ਦ", "bn-IN": "দ", "ta-IN": "த", "te-IN": "ద", "mr-IN": "द",
        "gu-IN": "દ", "kn-IN": "ದ", "ml-IN": "ദ", "od-IN": "ଦ", "en-IN": "D",
    },
    "DH": {
        "hi-IN": "ध", "pa-IN": "ਧ", "bn-IN": "ধ", "ta-IN": "த", "te-IN": "ధ", "mr-IN": "ध",
        "gu-IN": "ધ", "kn-IN": "ಧ", "ml-IN": "ധ", "od-IN": "ଧ", "en-IN": "DH",
    },
    "E": {
        "hi-IN": "ए", "pa-IN": "ਏ", "bn-IN": "এ", "ta-IN": "எ", "te-IN": "ఎ", "mr-IN": "ए",
        "gu-IN": "એ", "kn-IN": "ಎ", "ml-IN": "എ", "od-IN": "ଏ", "en-IN": "E",
    },
    "F": {
        "hi-IN": "फ", "pa-IN": "ਫ਼", "bn-IN": "ফ", "ta-IN": "ஃப", "te-IN": "ఫ", "mr-IN": "फ",
        "gu-IN": "ફ", "kn-IN": "ಫ", "ml-IN": "ഫ", "od-IN": "ଫ", "en-IN": "F",
    },
    "G": {
        "hi-IN": "ग", "pa-IN": "ਗ", "bn-IN": "গ", "ta-IN": "க", "te-IN": "గ", "mr-IN": "ग",
        "gu-IN": "ગ", "kn-IN": "ಗ", "ml-IN": "ഗ", "od-IN": "ଗ", "en-IN": "G",
    },
    "GH": {
        "hi-IN": "घ", "pa-IN": "ਘ", "bn-IN": "ঘ", "ta-IN": "க", "te-IN": "ఘ", "mr-IN": "घ",
        "gu-IN": "ઘ", "kn-IN": "ಘ", "ml-IN": "ഘ", "od-IN": "ଘ", "en-IN": "GH",
    },
    "H": {
        "hi-IN": "ह", "pa-IN": "ਹ", "bn-IN": "হ", "ta-IN": "ஹ", "te-IN": "హ", "mr-IN": "ह",
        "gu-IN": "હ", "kn-IN": "ಹ", "ml-IN": "ഹ", "od-IN": "ହ", "en-IN": "H",
    },
    "I": {
        "hi-IN": "इ", "pa-IN": "ਇ", "bn-IN": "ই", "ta-IN": "இ", "te-IN": "ఇ", "mr-IN": "इ",
        "gu-IN": "ઇ", "kn-IN": "ಇ", "ml-IN": "ഇ", "od-IN": "ଇ", "en-IN": "I",
    },
    "J": {
        "hi-IN": "ज", "pa-IN": "ਜ", "bn-IN": "জ", "ta-IN": "ஜ", "te-IN": "జ", "mr-IN": "ज",
        "gu-IN": "જ", "kn-IN": "ಜ", "ml-IN": "ജ", "od-IN": "ଜ", "en-IN": "J",
    },
    "JH": {
        "hi-IN": "झ", "pa-IN": "ਝ", "bn-IN": "ঝ", "ta-IN": "ஜ", "te-IN": "ఝ", "mr-IN": "झ",
        "gu-IN": "ઝ", "kn-IN": "ಝ", "ml-IN": "ഝ", "od-IN": "ଝ", "en-IN": "JH",
    },
    "K": {
        "hi-IN": "क", "pa-IN": "ਕ", "bn-IN": "ক", "ta-IN": "க", "te-IN": "క", "mr-IN": "क",
        "gu-IN": "ક", "kn-IN": "ಕ", "ml-IN": "ക", "od-IN": "କ", "en-IN": "K",
    },
    "KH": {
        "hi-IN": "ख", "pa-IN": "ਖ", "bn-IN": "খ", "ta-IN": "க", "te-IN": "ఖ", "mr-IN": "ख",
        "gu-IN": "ખ", "kn-IN": "ಖ", "ml-IN": "ഖ", "od-IN": "ଖ", "en-IN": "KH",
    },
    "L": {
        "hi-IN": "ल", "pa-IN": "ਲ", "bn-IN": "ল", "ta-IN": "ல", "te-IN": "ల", "mr-IN": "ल",
        "gu-IN": "લ", "kn-IN": "ಲ", "ml-IN": "ല", "od-IN": "ଲ", "en-IN": "L",
    },
    "M": {
        "hi-IN": "म", "pa-IN": "ਮ", "bn-IN": "ম", "ta-IN": "ம", "te-IN": "మ", "mr-IN": "म",
        "gu-IN": "મ", "kn-IN": "ಮ", "ml-IN": "മ", "od-IN": "ମ", "en-IN": "M",
    },
    "N": {
        "hi-IN": "न", "pa-IN": "ਨ", "bn-IN": "ন", "ta-IN": "ந", "te-IN": "న", "mr-IN": "न",
        "gu-IN": "ન", "kn-IN": "ನ", "ml-IN": "ന", "od-IN": "ନ", "en-IN": "N",
    },
    "O": {
        "hi-IN": "ओ", "pa-IN": "ਓ", "bn-IN": "ও", "ta-IN": "ஒ", "te-IN": "ఒ", "mr-IN": "ओ",
        "gu-IN": "ઓ", "kn-IN": "ಒ", "ml-IN": "ഒ", "od-IN": "ଓ", "en-IN": "O",
    },
    "P": {
        "hi-IN": "प", "pa-IN": "ਪ", "bn-IN": "প", "ta-IN": "ப", "te-IN": "ప", "mr-IN": "प",
        "gu-IN": "પ", "kn-IN": "ಪ", "ml-IN": "പ", "od-IN": "ପ", "en-IN": "P",
    },
    "R": {
        "hi-IN": "र", "pa-IN": "ਰ", "bn-IN": "র", "ta-IN": "ர", "te-IN": "ర", "mr-IN": "र",
        "gu-IN": "ર", "kn-IN": "ರ", "ml-IN": "ര", "od-IN": "ର", "en-IN": "R",
    },
    "S": {
        "hi-IN": "स", "pa-IN": "ਸ", "bn-IN": "স", "ta-IN": "ச", "te-IN": "స", "mr-IN": "स",
        "gu-IN": "સ", "kn-IN": "ಸ", "ml-IN": "സ", "od-IN": "ସ", "en-IN": "S",
    },
    "T": {
        "hi-IN": "त", "pa-IN": "ਤ", "bn-IN": "ত", "ta-IN": "த", "te-IN": "త", "mr-IN": "त",
        "gu-IN": "ત", "kn-IN": "ತ", "ml-IN": "ത", "od-IN": "ତ", "en-IN": "T",
    },
    "TH": {
        "hi-IN": "थ", "pa-IN": "ਥ", "bn-IN": "থ", "ta-IN": "த", "te-IN": "థ", "mr-IN": "थ",
        "gu-IN": "થ", "kn-IN": "ಥ", "ml-IN": "ഥ", "od-IN": "ଥ", "en-IN": "TH",
    },
    "U": {
        "hi-IN": "उ", "pa-IN": "ਉ", "bn-IN": "উ", "ta-IN": "உ", "te-IN": "ఉ", "mr-IN": "उ",
        "gu-IN": "ઉ", "kn-IN": "ಉ", "ml-IN": "ഉ", "od-IN": "ଉ", "en-IN": "U",
    },
    "V": {
        "hi-IN": "व", "pa-IN": "ਵ", "bn-IN": "ব", "ta-IN": "வ", "te-IN": "వ", "mr-IN": "व",
        "gu-IN": "વ", "kn-IN": "ವ", "ml-IN": "വ", "od-IN": "ୱ", "en-IN": "V",
    },
    "Y": {
        "hi-IN": "य", "pa-IN": "ਯ", "bn-IN": "য", "ta-IN": "ய", "te-IN": "య", "mr-IN": "य",
        "gu-IN": "ય", "kn-IN": "ಯ", "ml-IN": "യ", "od-IN": "ୟ", "en-IN": "Y",
    },
}

FILLER_WORDS = {"hmm", "hm", "uh", "um", "ah", "aah", "oh", "ooh", "la", "laa", "nan"}


# Calls that singers put before a song: "Aa kesariya", "O jaane jaana", "Hey jaana".
OPENING_CALL = re.compile(r"a+h?|o+h?|ho+|hey+|arr?ey?|a[ey]|aye|oye?")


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


# Hindi and Punjabi words often end in a nasal vowel, which Latin letters write as an N:
# aankhen is आँखें and ends on KH, but jaan is जान and does end on N. Endings that are almost
# always nasal are matched by shape, and the rest are listed.
NASAL_SHAPE = re.compile(r"\w{2,}ein|\w+iya+n|\w+iyon|\w{3,}aun|\w{3,}(?<!o)on")
NASAL_WORDS = set(
    # me, is/are, no, where, here, there, yes, why, thus
    "mein main hain nahin kahan kahaan yahan yahaan wahan wahaan vahan vahaan jahan jahaan kahin yahin wahin vahin "
    "haan tun kyun kyon kyoon yun yoon "
    # I am, I do, I say ...
    "hoon loon doon dun lun karoon karun kahoon kahun rahoon rahun jaoon jaaoon jaun jaaun aaoon aaun sunoon sunun "
    "dekhoon dekhun chahoon chahun chaahoon chaahun bolun likhun marun jiyun bhulun maanun rakhun pukarun sochun milun "
    # plurals and verbs spelt -en, and Punjabi plurals in -aan
    "aankhen ankhen baaten raaten yaaden saansen nazren raahen palken dhadkanen mohabbaten hawayen ummeeden "
    "tumhen hamen humen unhen inhen jinhen karen chalen milen kahen rahen dekhen "
    "saanson raataan akhaan ankhaan yaadaan baahaan gallaan saahaan".split()
)
# English words, and a few others, that have the shape but a real N.
REAL_N = re.compile(
    r"\w*([ts]ion|llion|shion|pion|nion|gion|son|tton|ston)|protein|therein|wherein|stein|einstein|london|melon|lemon|salon|"
    r"common|iron|crayon|dragon|weapon|horizon|carbon|ribbon|bacon|python|marathon|pardon|abandon|canon|upon|pokemon|"
    r"gaon|paon|cha+on|chha+on"  # these end on a V: see SPOKEN_END
)
# Tamil vandhein, Bengali kashbon and English main have a real N.
NOT_NASAL_LANGUAGES = {"en-IN", "ta-IN", "te-IN", "kn-IN", "ml-IN", "bn-IN", "od-IN"}


def _drop_nasal(word: str, language: Optional[str]) -> str:
    if language in NOT_NASAL_LANGUAGES:
        return word
    nasal = word in NASAL_WORDS or (NASAL_SHAPE.fullmatch(word) and not REAL_N.fullmatch(word))
    return word[:-1] if nasal else word


# English spellings that don't sound the way they look.
SPOKEN_START = [
    (re.compile(r"^kn"), "n"), (re.compile(r"^wr"), "r"), (re.compile(r"^who"), "ho"), (re.compile(r"^chr"), "kr"),
    (re.compile(r"^c(?=[eiy])"), "s"), (re.compile(r"^g(?=entle|eneral|eneration|enius|eorge|iant|ym|ypsy)"), "j"),
]
SPOKEN_END = [
    (re.compile(r"ce$"), "se"), (re.compile(r"dge$"), "j"), (re.compile(r"(?<=[iou])mb$"), "m"),
    (re.compile(r"^(change|strange|orange|challenge|page|stage|message|village|image|college|marriage)$"), "j"),
    (re.compile(r"^(gaon|paon|chh?a+on)$"), "v"),  # गाँव, पाँव, छाँव
    (re.compile(r"^(enough|rough|tough|laugh|cough)$"), "f"),
]


def _respell(word: str, rules: List[Tuple["re.Pattern[str]", str]]) -> str:
    for pattern, spoken in rules:
        word = pattern.sub(spoken, word)
    return word


def _sound_from_word(word: str, from_end: bool) -> str:
    letters = re.sub(r"[^a-z]", "", word.lower())
    if not letters:
        return ""
    if not from_end:
        letters = _respell(letters, SPOKEN_START)
    letters = re.sub(r"c*ch+", "ch", letters)  # achha, bachcha -> ach-a

    if from_end:
        return normalize_sound(_last_sound_token(letters))
    for dg in DIGRAPHS:
        if letters.startswith(dg):
            return normalize_sound(dg)
    return normalize_sound(letters[0])


# English endings whose last letters are silent: "high" ends on H and "know" on N.
SILENT_ENDING = re.compile(r"(?<=[a-z])(igh|ough|ow)$")


def get_first_sound(translit_text: str) -> Tuple[str, str]:
    """Return (sound_code, first_word) from transliterated text."""
    words = extract_words(translit_text)
    if not words:
        return "", ""
    return _sound_from_word(words[0], from_end=False), words[0]


def get_first_sounds(translit_text: str) -> List[Tuple[str, str]]:
    """Every (sound_code, word) a line may fairly be said to start with.

    Usually just one. After an opening call it is the call or the first word of the song
    itself, because "O Re Piya" starts on O but "Aa kesariya" is Kesariya to most people.
    """
    words = extract_words(translit_text)
    if not words:
        return []
    # extract_words drops "oh" and "aah", but they are the same call as "o" and "aa".
    opening = re.findall(r"[a-z]+", translit_text.lower())[0]
    if OPENING_CALL.fullmatch(opening):
        starts = [opening] + [w for w in words if not OPENING_CALL.fullmatch(w)][:1]
    else:
        starts = [words[0]]
    sounds = [(_sound_from_word(w, from_end=False), w) for w in starts]
    if starts[0] in ("one", "once"):
        sounds.append(("V", starts[0]))  # written with an O, sung with a W
    return sounds


def first_sound_for(target_sound: Optional[str], translit_text: str) -> Tuple[str, str]:
    """The start of the line that answers the target, or the plain start if none does."""
    starts = get_first_sounds(translit_text)
    fits = [s for s in starts if target_sound and sounds_match(target_sound, s[0])]
    return (fits or starts or [("", "")])[0]


def get_last_sound(translit_text: str, language: Optional[str] = None) -> Tuple[str, str]:
    """Return (sound_code, last_word) from transliterated text.

    The language, if known, settles endings that sound different from one to another.
    """
    words = extract_words(translit_text)
    if not words:
        return "", ""
    heard = _respell(_drop_nasal(words[-1].lower(), language), SPOKEN_END)
    heard = SILENT_ENDING.sub("o", heard)
    return _sound_from_word(heard, from_end=True), words[-1]


def sounds_match(target_sound: str, candidate_sound: str) -> bool:
    if not target_sound or not candidate_sound:
        return False
    target, candidate = normalize_sound(target_sound), normalize_sound(candidate_sound)
    return ASPIRATED.get(target, target) == ASPIRATED.get(candidate, candidate)


def how_hard(sound: str) -> int:
    """Where a sound sits in EASY_TO_HARD. Aspirated sounds accept their plain partner, so they rank with it."""
    key = normalize_sound(sound)
    key = ASPIRATED.get(key, key)
    return EASY_TO_HARD.index(key) if key in EASY_TO_HARD else len(EASY_TO_HARD)


def get_script_hints(sound: str) -> Dict[str, str]:
    key = normalize_sound(sound)
    return SOUND_SCRIPT_HINTS.get(key, {"en-IN": key, "hi-IN": key})
