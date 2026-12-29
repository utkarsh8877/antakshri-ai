"""Curated song list: identifies what was sung, picks the AI's songs and hint songs.

The AI only ever sings or hints at songs from songs.txt, so it can't invent one.
"""
from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .dedup import normalize_title
from .phonetics import extract_words, get_first_sound, get_first_sounds, get_last_sound, how_hard, sounds_match

SONGS_FILE = Path(__file__).resolve().parent / "songs.txt"
PREVIEWS_FILE = Path(__file__).resolve().parent / "previews.json"  # made by tools/fetch_previews.py
LANGUAGE_NAMES = {
    "hi-IN": "Hindi", "pa-IN": "Punjabi", "bn-IN": "Bengali", "ta-IN": "Tamil",
    "te-IN": "Telugu", "mr-IN": "Marathi", "gu-IN": "Gujarati", "kn-IN": "Kannada",
    "ml-IN": "Malayalam", "od-IN": "Odia", "en-IN": "English",
}


# How alike a misheard line and a title must be, and how far ahead of the next title.
# In tests with 45 noisy song clips and 16 of plain talking, this named no wrong song.
NEAR_MATCH, NEAR_LEAD = 0.7, 0.1


@lru_cache(maxsize=4096)  # every lookup goes through every title
def _loose(text: str) -> str:
    """Spelling-tolerant key: 'Chhaiyyaa' and 'chaiya' collapse to the same letters."""
    out = re.sub(r"[^a-z0-9 ]", "", (text or "").lower().replace("-", " "))
    for a, b in (("chh", "ch"), ("sh", "s"), ("ph", "f"), ("w", "v"), ("z", "j"), ("ee", "i"), ("oo", "u"), ("th", "t"), ("dh", "d")):
        out = out.replace(a, b)
    out = re.sub(r"(.)\1+", r"\1", out)
    return " ".join(out.split())


def title_was_sung(title: Optional[str], sung_line: str) -> bool:
    """True if every word of the title is in the line, in any order and allowing for spelling."""
    title_words = _loose(re.sub(r"\(.*?\)", "", title or "")).split()
    sung = _loose(sung_line).split()
    return bool(title_words) and all(
        any(SequenceMatcher(None, word, other).ratio() >= 0.8 for other in sung) for word in title_words
    )


def same_song(guess: str, title: Optional[str], sung_line: str) -> bool:
    """Whether a guess that isn't on the list names what was sung. Without a title, the sung words decide."""
    said = _loose(guess)
    if title:
        return SequenceMatcher(None, said, _loose(re.sub(r"\(.*?\)", "", title))).ratio() >= 0.85
    # Two short common words ("tu hai") turn up in far too many songs to count.
    return len(said.split()) >= 2 and len(said) >= 8 and title_was_sung(guess, sung_line)


@dataclass(frozen=True)
class Song:
    title: str
    source: str
    year: Optional[str]
    language_code: str

    @property
    def language(self) -> str:
        return LANGUAGE_NAMES[self.language_code]

    @property
    def first_sound(self) -> str:
        return get_first_sound(self.title)[0]

    @property
    def last_sound(self) -> str:
        return get_last_sound(self.title, self.language_code)[0]

    @property
    def about(self) -> str:
        year = f" ({self.year})" if self.year else ""
        article = "an" if self.language[0] in "EO" else "a"
        return f"{self.title} is {article} {self.language} song. It comes from: {self.source}{year}."

    @property
    def blanks(self) -> str:
        """The title with only the first letter of each word: C______ C______"""
        return re.sub(r"(?<=\w)\w", "_", self.title)

    @property
    def is_title_song(self) -> bool:
        """Naming the film would give the song away: Kal Ho Naa Ho is from Kal Ho Naa Ho."""
        return _loose(self.title) in _loose(self.source)


def song_key(song: Song) -> str:
    return f"{song.language_code}|{song.title}"


def load_previews(path: Path = PREVIEWS_FILE) -> Dict[str, Dict[str, str]]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def load_songs(path: Path = SONGS_FILE) -> List[Song]:
    songs: List[Song] = []
    lang = ""
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            lang = line.strip("[]")
            continue
        title, source, year = [part.strip() for part in line.split("|")]
        songs.append(Song(title, source, year or None, lang))
    return songs


class SongBank:
    def __init__(self, songs: Optional[List[Song]] = None) -> None:
        self.songs = songs if songs is not None else load_songs()
        self.previews = load_previews()

    def preview(self, song: Song) -> Optional[Dict[str, str]]:
        return self.previews.get(song_key(song))

    def ending(self, song: Song) -> Optional[str]:
        """The last words heard in the song's clip, if another song can follow them."""
        sung = (self.preview(song) or {}).get("sung")
        sound = get_last_sound(sung or "", song.language_code)[0]
        return sung if sound and any(sounds_match(sound, s.first_sound) for s in self.songs) else None

    def find_title(self, title: Optional[str]) -> Optional[Song]:
        """Map a title from the LLM ('Rowdy Baby (Maari 2)') onto the list."""
        key = _loose(re.sub(r"\(.*?\)", "", title or ""))
        if not key:
            return None
        best = max(self.songs, key=lambda s: SequenceMatcher(None, key, _loose(s.title)).ratio())
        return best if SequenceMatcher(None, key, _loose(best.title)).ratio() >= 0.88 else None

    def identify(self, sung_line: str) -> Optional[Song]:
        """Find a listed song whose title is sung somewhere in the line."""
        words = _loose(" ".join(extract_words(sung_line))).split()
        best: Optional[Song] = None
        best_score = 0.0
        for song in self.songs:
            title = _loose(" ".join(extract_words(song.title)))
            size = len(title.split())
            # A one-word title inside a longer line proves nothing ("happy", "perfect").
            if size == 1 and len(words) > 2:
                continue
            for i in range(max(1, len(words) - size + 1)):
                score = SequenceMatcher(None, " ".join(words[i:i + size]), title).ratio()
                if score > best_score or (score == best_score and best and len(title) > len(_loose(best.title))):
                    best, best_score = song, score
        return best if best_score >= 0.9 else self._nearest(sung_line)

    def _nearest(self, sung_line: str) -> Optional[Song]:
        """The title a whole misheard line is closest to: 'Sheel ki jawane' is Sheila Ki Jawani.

        Only titles on the letter that was heard count, so this never changes who gets buzzed.
        """
        words = extract_words(sung_line)
        starts = get_first_sounds(sung_line)
        # With and without an opening call, since a title may include it: Hey Jude, O Re Piya.
        lines = {_loose("".join(words[words.index(word):])) for _, word in starts if word in words}
        # Allow 1-word merged STT outputs of real titles (e.g. "Mundeva" -> "Munbe Vaa"),
        # while still blocking short filler like "la la la" or "hi".
        total_len = sum(len(w) for w in words)
        if (len(words) < 2 and total_len < 6) or max(map(len, words)) < 3:
            return None  # "la la la" is close to Laila O Laila, but it is not singing it
        scores = sorted(
            (
                (max(SequenceMatcher(None, line, _loose("".join(extract_words(s.title)))).ratio() for line in lines), i)
                for i, s in enumerate(self.songs)
                if any(sounds_match(sound, s.first_sound) for sound, _ in starts)
            ),
            reverse=True,
        )
        if not scores or scores[0][0] < NEAR_MATCH:
            return None
        best = self.songs[scores[0][1]]
        # The same title can be listed in two languages, and is no rival to itself.
        rival = next((score for score, i in scores if self.songs[i].title != best.title), 0.0)
        return best if scores[0][0] - rival >= NEAR_LEAD else None

    def titles_for(self, target_sound: Optional[str]) -> List[str]:
        """Titles that would answer this sound, for Saaras to listen out for."""
        if not target_sound:
            return []  # anything goes, so there is nothing to expect
        return list(dict.fromkeys(s.title for s in self.songs if sounds_match(target_sound, s.first_sound)))

    def pick(
        self,
        target_sound: Optional[str],
        languages: Iterable[str],
        played: Iterable[Dict[str, Any]],
        any_language: bool = True,
        playable: bool = False,
        level: str = "medium",
    ) -> Optional[Song]:
        """Pick an unplayed song for the sound, preferring earlier languages.

        With playable=True, songs with an audio clip come first, and in each language those whose
        last sung word is known. On easy the pick leaves a friendly sound for the next player,
        and on hard a nasty one, as far as the songs for this sound allow.
        """
        used = {normalize_title(p.get("song_title")) for p in played}
        used |= {normalize_title(p.get("translit_text")) for p in played}
        options = [
            s for s in self.songs
            if normalize_title(s.title) not in used
            and (not target_sound or sounds_match(target_sound, s.first_sound))
        ]
        if playable:
            options = [s for s in options if self.preview(s)] or options
        for lang in languages:
            matches = [s for s in options if s.language_code == lang]
            if playable:
                matches = [s for s in matches if self.ending(s)] or matches
            if matches:
                return self._choose(matches, level)
        return self._choose(options, level) if options and any_language else None

    def _choose(self, songs: List[Song], level: str) -> Song:
        if level != "medium":
            songs = sorted(
                songs,
                key=lambda s: how_hard(get_last_sound(self.ending(s) or s.title, s.language_code)[0]),
                reverse=level == "hard",
            )
            songs = songs[: (len(songs) + 1) // 2]  # half of them, so games don't repeat
        return random.choice(songs)
