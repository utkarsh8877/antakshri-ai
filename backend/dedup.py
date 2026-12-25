"""Deterministic duplicate-song detection for an Antakshari room.

Checks both:
1. Canonical song title match (if resolved by the real-song verifier).
2. Normalized lyric overlap (exact + SequenceMatcher + token Jaccard) so even
   slightly different Saaras transcriptions of the same song are caught.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple


def normalize_lyrics(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))


def normalize_title(title: Optional[str]) -> str:
    if not title:
        return ""
    return " ".join(re.findall(r"[a-z0-9]+", title.lower()))


def token_jaccard(a: str, b: str) -> float:
    set_a = set(a.split())
    set_b = set(b.split())
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


def find_duplicate_song(
    translit_text: str,
    played_songs: List[Dict[str, Any]],
    candidate_title: Optional[str] = None,
    lyric_threshold: float = 0.86,
) -> Tuple[bool, Optional[Dict[str, Any]], str]:
    """Return (is_duplicate, matched_entry, reason)."""
    norm_text = normalize_lyrics(translit_text)
    norm_title = normalize_title(candidate_title)

    for entry in played_songs:
        prev_title = normalize_title(entry.get("song_title"))
        if norm_title and prev_title and norm_title == prev_title:
            return (
                True,
                entry,
                f'"{entry.get("song_title")}" was already sung by {entry.get("player_name", "someone")}!',
            )

        if norm_title and prev_title:
            continue  # both songs are identified and they differ, so similar words are fine

        prev_text = normalize_lyrics(entry.get("translit_text", ""))
        if not norm_text or not prev_text:
            continue

        if norm_text == prev_text:
            return (
                True,
                entry,
                f'That exact line was already sung by {entry.get("player_name", "someone")}!',
            )

        seq_ratio = SequenceMatcher(None, norm_text, prev_text).ratio()
        jac_ratio = token_jaccard(norm_text, prev_text)
        if seq_ratio >= lyric_threshold or (len(norm_text.split()) >= 3 and jac_ratio >= 0.80):
            label = entry.get("song_title") or "that song"
            return (
                True,
                entry,
                f'Looks like {label} was already sung by {entry.get("player_name", "someone")}!',
            )

    return False, None, ""
