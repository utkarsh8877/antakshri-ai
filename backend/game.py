"""Room state management and the 4-gate Antakshari turn validator."""
from __future__ import annotations

import random
import string
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .dedup import find_duplicate_song
from .phonetics import get_first_sound, get_last_sound, get_script_hints, sounds_match
from .sarvam_client import LANGUAGE_LABELS, SarvamClient, build_announcement_text

AVATARS = ["🎤", "🥁", "🎸", "🎧", "🎶", "🪩", "🎹", "🔥", "🌟", "🪘"]


def _gen_code(length: int = 5) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(random.choice(alphabet) for _ in range(length))


def _gen_id() -> str:
    return "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(8))


@dataclass
class Player:
    id: str
    name: str
    language_code: str = "hi-IN"
    avatar: str = "🎤"
    score: int = 0
    streak: int = 0
    joined_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "language_code": self.language_code,
            "language_label": LANGUAGE_LABELS.get(self.language_code, self.language_code),
            "avatar": self.avatar,
            "score": self.score,
            "streak": self.streak,
        }


@dataclass
class Room:
    code: str
    players: List[Player] = field(default_factory=list)
    current_turn_index: int = 0
    target_sound: Optional[str] = None
    last_word: Optional[str] = None
    played_songs: List[Dict[str, Any]] = field(default_factory=list)
    last_event: Optional[Dict[str, Any]] = None
    round_number: int = 1
    created_at: float = field(default_factory=time.time)

    @property
    def current_player(self) -> Optional[Player]:
        if not self.players:
            return None
        return self.players[self.current_turn_index % len(self.players)]

    def add_player(self, name: str, language_code: str = "hi-IN", avatar: Optional[str] = None) -> Player:
        chosen_avatar = avatar or AVATARS[len(self.players) % len(AVATARS)]
        player = Player(
            id=_gen_id(),
            name=name.strip()[:24] or "Singer",
            language_code=language_code or "hi-IN",
            avatar=chosen_avatar,
        )
        self.players.append(player)
        return player

    def find_player(self, player_id: str) -> Optional[Player]:
        for p in self.players:
            if p.id == player_id:
                return p
        return None

    def advance_turn(self) -> None:
        if self.players:
            self.current_turn_index = (self.current_turn_index + 1) % len(self.players)
            self.round_number += 1

    def to_dict(self) -> Dict[str, Any]:
        cp = self.current_player
        target = self.target_sound
        return {
            "code": self.code,
            "players": [p.to_dict() for p in self.players],
            "current_player_id": cp.id if cp else None,
            "current_player_name": cp.name if cp else None,
            "target_sound": target,
            "target_scripts": get_script_hints(target) if target else {},
            "last_word": self.last_word,
            "played_songs": self.played_songs[-25:],
            "total_songs": len(self.played_songs),
            "round_number": self.round_number,
            "last_event": self.last_event,
        }


class GameManager:
    def __init__(self, sarvam: SarvamClient) -> None:
        self.rooms: Dict[str, Room] = {}
        self.sarvam = sarvam

    def create_room(self, host_name: str, language_code: str = "hi-IN", avatar: Optional[str] = None) -> tuple[Room, Player]:
        code = _gen_code()
        while code in self.rooms:
            code = _gen_code()
        room = Room(code=code)
        host = room.add_player(host_name, language_code, avatar)
        self.rooms[code] = room
        return room, host

    def get_room(self, code: str) -> Optional[Room]:
        return self.rooms.get((code or "").strip().upper())

    def join_room(
        self, code: str, name: str, language_code: str = "hi-IN", avatar: Optional[str] = None
    ) -> tuple[Optional[Room], Optional[Player]]:
        room = self.get_room(code)
        if not room:
            return None, None
        player = room.add_player(name, language_code, avatar)
        return room, player

    async def process_turn(
        self,
        room: Room,
        player: Player,
        translit_text: str,
        detected_language: str = "unknown",
        skip_turn_check: bool = False,
    ) -> Dict[str, Any]:
        """Run the 4-gate turn validator and update room state."""
        if not skip_turn_check and room.current_player and room.current_player.id != player.id:
            return {
                "accepted": False,
                "gate_failed": "turn",
                "message": f"Hold the mic! It's {room.current_player.name}'s turn right now.",
                "room": room.to_dict(),
            }

        cleaned = (translit_text or "").strip()
        first_sound, first_word = get_first_sound(cleaned)
        last_sound, last_word = get_last_sound(cleaned)

        if not first_sound or not last_sound:
            event = {
                "accepted": False,
                "gate_failed": "stt",
                "player_id": player.id,
                "player_name": player.name,
                "message": "Couldn't hear any words! Try singing a little louder into the mic.",
                "transcript": cleaned,
                "timestamp": time.time(),
            }
            room.last_event = event
            return {**event, "room": room.to_dict()}

        # Gate 2: Deterministic first-sound match against previous song's last sound
        if room.target_sound and not sounds_match(room.target_sound, first_sound):
            player.streak = 0
            event = {
                "accepted": False,
                "gate_failed": "sound_match",
                "player_id": player.id,
                "player_name": player.name,
                "language_code": detected_language,
                "language_label": LANGUAGE_LABELS.get(detected_language, detected_language),
                "transcript": cleaned,
                "expected_sound": room.target_sound,
                "heard_first_sound": first_sound,
                "first_word": first_word,
                "last_word": last_word,
                "message": (
                    f'Nope! We needed "{room.target_sound}", but "{first_word}" starts with "{first_sound}".'
                ),
                "timestamp": time.time(),
            }
            room.last_event = event
            return {**event, "room": room.to_dict()}

        # Gate 3a: Fast deterministic duplicate check on lyrics before calling LLM verifier
        is_dup, matched, dup_reason = find_duplicate_song(cleaned, room.played_songs)
        if is_dup:
            player.streak = 0
            event = {
                "accepted": False,
                "gate_failed": "duplicate",
                "player_id": player.id,
                "player_name": player.name,
                "transcript": cleaned,
                "message": f"Already sung! {dup_reason}",
                "matched_song": matched,
                "timestamp": time.time(),
            }
            room.last_event = event
            return {**event, "room": room.to_dict()}

        # Gate 4: Real-song check (Sarvam-105B / demo verifier) — NEVER does letter matching
        verdict = await self.sarvam.verify_real_song(cleaned, detected_language)
        if not verdict.get("is_real_song", True):
            player.streak = 0
            event = {
                "accepted": False,
                "gate_failed": "real_song",
                "player_id": player.id,
                "player_name": player.name,
                "transcript": cleaned,
                "message": verdict.get("reason") or "That doesn't sound like a real song!",
                "verifier": verdict,
                "timestamp": time.time(),
            }
            room.last_event = event
            return {**event, "room": room.to_dict()}

        # Gate 3b: Re-check duplicate using resolved canonical song title
        song_title = verdict.get("song_title")
        if song_title:
            is_dup_title, matched_title, dup_title_reason = find_duplicate_song(
                cleaned, room.played_songs, candidate_title=song_title
            )
            if is_dup_title:
                player.streak = 0
                event = {
                    "accepted": False,
                    "gate_failed": "duplicate",
                    "player_id": player.id,
                    "player_name": player.name,
                    "transcript": cleaned,
                    "message": f"Already sung! {dup_title_reason}",
                    "matched_song": matched_title,
                    "timestamp": time.time(),
                }
                room.last_event = event
                return {**event, "room": room.to_dict()}

        # All gates passed! Award points & update chain.
        player.streak += 1
        points_earned = 10 + (5 if player.streak >= 2 else 0)
        player.score += points_earned

        resolved_lang = verdict.get("language") or detected_language
        song_entry = {
            "round": room.round_number,
            "player_id": player.id,
            "player_name": player.name,
            "player_avatar": player.avatar,
            "translit_text": cleaned,
            "song_title": song_title,
            "language_code": resolved_lang,
            "language_label": LANGUAGE_LABELS.get(resolved_lang, resolved_lang),
            "first_word": first_word,
            "first_sound": first_sound,
            "last_word": last_word,
            "last_sound": last_sound,
            "points": points_earned,
        }
        room.played_songs.append(song_entry)
        room.target_sound = last_sound
        room.last_word = last_word
        room.advance_turn()

        next_player = room.current_player
        next_lang = next_player.language_code if next_player else "hi-IN"
        announcement = await self.sarvam.synthesize_announcement(last_sound, next_lang)

        title_note = f' ({song_title})' if song_title else ""
        event = {
            "accepted": True,
            "player_id": player.id,
            "player_name": player.name,
            "player_avatar": player.avatar,
            "language_code": resolved_lang,
            "language_label": LANGUAGE_LABELS.get(resolved_lang, resolved_lang),
            "transcript": cleaned,
            "song_title": song_title,
            "first_word": first_word,
            "first_sound": first_sound,
            "last_word": last_word,
            "next_sound": last_sound,
            "next_scripts": get_script_hints(last_sound),
            "points_earned": points_earned,
            "announcement": announcement,
            "announcement_text": announcement.get("text") or build_announcement_text(last_sound, next_lang),
            "message": f'BOOM! {player.name} nailed it{title_note}! Ends in "{last_word}" → next is {last_sound}!',
            "verifier": verdict,
            "timestamp": time.time(),
        }
        room.last_event = event
        return {**event, "room": room.to_dict()}

    def skip_turn(self, room: Room) -> Dict[str, Any]:
        skipped = room.current_player
        room.advance_turn()
        next_p = room.current_player
        event = {
            "accepted": False,
            "gate_failed": "skipped",
            "player_name": skipped.name if skipped else "Player",
            "message": f"{skipped.name if skipped else 'Player'} passed the mic! Over to {next_p.name if next_p else 'next'}.",
            "timestamp": time.time(),
        }
        room.last_event = event
        return {**event, "room": room.to_dict()}
