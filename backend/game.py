"""Rooms and the Antakshari turn engine.

One engine, two modes:
- group: people take turns and the AI hosts (names songs, calls sounds, gives hints)
- solo:  the AI is also a player and answers from the song list
"""
from __future__ import annotations

import asyncio
import random
import secrets
import string
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .dedup import find_duplicate_song
from .phonetics import first_sound_for, get_first_sounds, get_last_sound, get_script_hints, sounds_match
from .sarvam_client import LANGUAGE_LABELS, MY_TURN_TEMPLATES, SarvamClient, build_announcement_text
from .songbank import Song, same_song

AVATARS = ["🎤", "🥁", "🎸", "🎧", "🎶", "🪩", "🎹", "🔥", "🌟", "🪘"]
AI_NAME = "Bulbul"
AI_AVATAR = "🐦"

TURN_SECONDS = 60
START_COUNTDOWN_SECONDS = 3  # every phone shows 3, 2, 1 once the host starts a room
LEVEL_SECONDS = {"easy": 90, "medium": TURN_SECONDS, "hard": 40}  # solo only
AI_BLANKS = {"easy": 0.3}  # how often Bulbul can't think of a song, by level
AI_STREAK_LEVELS = {"hard"}  # where Bulbul earns the streak bonus, as players do
MIN_RETRY_SECONDS = 10
RECORDING_GRACE_SECONDS = 40  # a recording can last 30s, plus the upload
CLIP_SECONDS = 15  # how much of its song the AI plays
VOICE_SECONDS = 8  # room for Bulbul to speak before and after the clip
WIN_SCORE = 60
MAX_PLAYERS = 10
ROOM_TTL_SECONDS = 3 * 60 * 60

BASE_POINTS = 10
STREAK_BONUS = 5
HINT_COST = 2
HINT_STEPS = ("cover", "clip", "title")  # what each hint shows, in order
CLIP_LOADING_SECONDS = 2
UNVERIFIED_POINTS = 5
BEAT_AI_BONUS = 20
GUESS_POINTS = 5  # a waiting friend named the song that was sung
GUESS_TRY_POINTS = 1  # they didn't, but their song is on the list and fits the letter
MAX_GUESS_LENGTH = 60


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
    is_ai: bool = False
    reacted_at: float = 0.0
    # Never included in to_dict(): only the player's own browser gets it.
    token: str = field(default_factory=lambda: secrets.token_urlsafe(16))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "language_code": self.language_code,
            "language_label": LANGUAGE_LABELS.get(self.language_code, self.language_code),
            "avatar": self.avatar,
            "score": self.score,
            "streak": self.streak,
            "is_ai": self.is_ai,
        }


@dataclass
class Room:
    code: str
    mode: str = "group"
    level: str = "medium"  # how tough the AI is in solo
    players: List[Player] = field(default_factory=list)
    starts_at: Optional[float] = None  # None until the host starts the game
    current_turn_index: int = 0
    target_sound: Optional[str] = None
    last_word: Optional[str] = None
    played_songs: List[Dict[str, Any]] = field(default_factory=list)
    round_number: int = 1
    turn_deadline: Optional[float] = None
    hints_used: int = 0
    hint_song: Optional[Song] = None
    hint_swapped: Optional[Song] = None  # the song the player asked to change, once a turn
    seconds_kept: Optional[float] = None  # what was left on the clock when the player began singing
    guesses: Dict[str, str] = field(default_factory=dict)  # by player id: what friends think this turn's song will be
    guessed_songs: Dict[str, Optional[Song]] = field(default_factory=dict)  # the same guesses, if they are on the list
    guesses_locked: bool = False
    passes_in_a_row: int = 0
    winner_id: Optional[str] = None
    busy: bool = False  # a turn is being checked: no other turn, pass or timeout may run
    last_active: float = field(default_factory=time.time)

    @property
    def current_player(self) -> Optional[Player]:
        if not self.players:
            return None
        return self.players[self.current_turn_index % len(self.players)]

    @property
    def humans(self) -> List[Player]:
        return [p for p in self.players if not p.is_ai]

    @property
    def started(self) -> bool:
        return self.starts_at is not None and time.time() >= self.starts_at

    def add_player(
        self, name: str, language_code: str = "hi-IN", avatar: Optional[str] = None, is_ai: bool = False
    ) -> Player:
        player = Player(
            id=_gen_id(),
            name=name.strip()[:24] or "Singer",
            language_code=language_code if language_code in LANGUAGE_LABELS else "hi-IN",
            avatar=(avatar or AVATARS[len(self.players) % len(AVATARS)])[:8],
            is_ai=is_ai,
        )
        self.players.append(player)
        return player

    def find_player(self, player_id: str) -> Optional[Player]:
        return next((p for p in self.players if p.id == player_id), None)

    def start_turn(self) -> None:
        """Reset everything that belongs to a single turn."""
        self.hints_used = 0
        self.hint_song = self.hint_swapped = None
        self.seconds_kept = None
        self.guesses, self.guessed_songs = {}, {}
        self.guesses_locked = False
        player = self.current_player
        # The opening song is untimed: any song will do, and it can take a while to choose.
        timed = bool(self.played_songs) and player and not player.is_ai and not self.winner_id
        self.turn_deadline = time.time() + LEVEL_SECONDS[self.level] if timed else None

    def advance_turn(self) -> None:
        if self.players:
            self.current_turn_index = (self.current_turn_index + 1) % len(self.players)
            self.round_number += 1
        self.start_turn()

    def to_dict(self) -> Dict[str, Any]:
        cp = self.current_player
        winner = self.find_player(self.winner_id) if self.winner_id else None
        remaining = max(0.0, self.turn_deadline - time.time()) if self.turn_deadline else None
        return {
            "code": self.code,
            "mode": self.mode,
            "level": self.level,
            # None while the host has yet to start, then the countdown, then 0 for the rest of the game
            "starts_in": None if self.starts_at is None else round(max(0.0, self.starts_at - time.time()), 2),
            "players": [p.to_dict() for p in self.players],
            "current_player_id": cp.id if cp else None,
            "current_player_name": cp.name if cp else None,
            "target_sound": self.target_sound,
            "target_scripts": get_script_hints(self.target_sound) if self.target_sound else {},
            "last_word": self.last_word,
            "played_songs": self.played_songs[-25:],
            "total_songs": len(self.played_songs),
            "round_number": self.round_number,
            "seconds_left": round(remaining, 1) if remaining is not None else None,
            "turn_seconds": LEVEL_SECONDS[self.level],
            "singing": self.seconds_kept is not None,
            "hints_used": self.hints_used,
            # Only who has guessed. What they guessed stays secret until the song is accepted.
            "guessed": list(self.guesses),
            "guesses_locked": self.guesses_locked,
            "win_score": WIN_SCORE,
            "winner": winner.to_dict() if winner else None,
        }


class GameManager:
    def __init__(self, sarvam: SarvamClient) -> None:
        self.rooms: Dict[str, Room] = {}
        self.sarvam = sarvam
        self.bank = sarvam.bank

    # ---------- rooms ----------
    def create_room(
        self, host_name: str, language_code: str = "hi-IN", avatar: Optional[str] = None, mode: str = "group",
        level: str = "medium",
    ) -> Tuple[Room, Player]:
        self._drop_stale_rooms()
        code = _gen_code()
        while code in self.rooms:
            code = _gen_code()
        room = Room(code=code, mode=mode, level=level if mode == "solo" else "medium")
        host = room.add_player(host_name, language_code, avatar)
        if mode == "solo":
            room.add_player(AI_NAME, host.language_code, AI_AVATAR, is_ai=True)
            room.starts_at = time.time()  # nobody to wait for
        self.rooms[code] = room
        return room, host

    def _drop_stale_rooms(self) -> None:
        cutoff = time.time() - ROOM_TTL_SECONDS
        for code in [c for c, r in self.rooms.items() if r.last_active < cutoff]:
            del self.rooms[code]

    def get_room(self, code: str) -> Optional[Room]:
        room = self.rooms.get((code or "").strip().upper())
        if room:
            room.last_active = time.time()
        return room

    def join_room(
        self, code: str, name: str, language_code: str = "hi-IN", avatar: Optional[str] = None
    ) -> Tuple[Optional[Room], Optional[Player]]:
        room = self.get_room(code)
        if not room or room.mode == "solo" or len(room.players) >= MAX_PLAYERS:
            return room, None
        return room, room.add_player(name, language_code, avatar)

    def start(self, room: Room) -> None:
        """The host starts the game. A second tap doesn't begin the countdown again."""
        if room.starts_at is None:
            room.starts_at = time.time() + START_COUNTDOWN_SECONDS

    def leave_room(self, room: Room, player: Player) -> None:
        index = room.players.index(player)
        was_current = room.current_player is player
        room.players.remove(player)
        room.guesses.pop(player.id, None)
        if not room.humans:
            self.rooms.pop(room.code, None)
            return
        if index < room.current_turn_index:
            room.current_turn_index -= 1
        room.current_turn_index %= len(room.players)
        if was_current:
            room.start_turn()

    def restart(self, room: Room) -> Dict[str, Any]:
        for p in room.players:
            p.score = p.streak = 0
        room.played_songs = []
        room.target_sound = room.last_word = room.winner_id = None
        room.current_turn_index = room.passes_in_a_row = 0
        room.round_number = 1
        room.start_turn()
        return self._result(room, None, True, "New game! Sing any song to start.", kind="restart")

    # ---------- turns ----------
    def _result(
        self, room: Room, player: Optional[Player], accepted: bool, message: str, **extra: Any
    ) -> Dict[str, Any]:
        event = {"accepted": accepted, "message": message, "timestamp": time.time(), **extra}
        if player:
            event.update(player_id=player.id, player_name=player.name, player_avatar=player.avatar)
        return {**event, "room": room.to_dict()}

    def _reject(self, room: Room, player: Player, gate: str, message: str, **extra: Any) -> Dict[str, Any]:
        if gate in ("sound_match", "duplicate", "real_song"):
            player.streak = 0
        return self._result(room, player, False, message, gate_failed=gate, **extra)

    async def process_turn(
        self, room: Room, player: Player, translit_text: str, detected_language: str = "unknown"
    ) -> Dict[str, Any]:
        """Check one sung line: turn -> sound -> repeat -> real song."""
        if room.winner_id:
            return self._reject(room, player, "finished", "This game is over. Start a new one!")
        if room.current_player is not player:
            return self._reject(room, player, "turn", f"Hold the mic! It's {room.current_player.name}'s turn.")
        if room.busy:
            return self._reject(room, player, "busy", "Still checking the last line, one second!")
        room.busy = True
        try:
            return await self._check_turn(room, player, translit_text, detected_language)
        finally:
            room.busy = False

    async def _check_turn(
        self, room: Room, player: Player, translit_text: str, detected_language: str
    ) -> Dict[str, Any]:
        cleaned = (translit_text or "").strip()[:500]
        first_sound, first_word = first_sound_for(room.target_sound, cleaned)
        last_sound, last_word = get_last_sound(cleaned, detected_language)
        heard = {
            "transcript": cleaned,
            "first_word": first_word,
            "last_word": last_word,
            "heard_first_sound": first_sound,
            "heard_last_sound": last_sound,
            "language_label": LANGUAGE_LABELS.get(detected_language, detected_language),
        }
        if not first_sound or not last_sound:
            return self._reject(
                room, player, "stt", "Couldn't hear any words! Try singing a little louder.", transcript=cleaned
            )
        if room.target_sound and not sounds_match(room.target_sound, first_sound):
            starts = " and ".join(f'"{word}" starts with "{sound}"' for sound, word in get_first_sounds(cleaned))
            return self._reject(
                room, player, "sound_match",
                f'Nope! We needed "{room.target_sound}", but {starts}.',
                expected_sound=room.target_sound, **heard,
            )

        known = self.bank.identify(cleaned)
        is_dup, _, reason = find_duplicate_song(cleaned, room.played_songs, known.title if known else None)
        if is_dup:
            return self._reject(room, player, "duplicate", reason, **heard)

        verdict = await self.sarvam.verify_real_song(cleaned, detected_language)
        heard["checks"] = verdict.get("checks")  # so the limits can be tuned on real lines
        if not verdict["is_real_song"]:
            # Friends are about to hear a song that may well be tried again.
            room.guesses_locked = True
            return self._reject(
                room, player, "real_song", verdict.get("reason") or "That doesn't sound like a real song!", **heard
            )
        title = verdict.get("song_title")
        if title and not known:
            is_dup, _, reason = find_duplicate_song(cleaned, room.played_songs, title)
            if is_dup:
                return self._reject(room, player, "duplicate", reason, **heard)
        if player not in room.players:
            return self._reject(room, player, "turn", "You left the room.")

        player.streak += 1
        if verdict.get("unverified"):
            points = UNVERIFIED_POINTS
        else:
            points = BASE_POINTS + (STREAK_BONUS if player.streak >= 2 else 0) - HINT_COST * room.hints_used
        # Trust the title we matched; otherwise the language Saaras detected.
        language = verdict.get("language") or detected_language
        result = await self._accept(
            room, player, cleaned, title, language, points, about=verdict.get("about"),
            unverified=bool(verdict.get("unverified")),
        )
        return {**result, "checks": verdict.get("checks")}

    async def _accept(
        self, room: Room, player: Player, line: str, title: Optional[str], language: str, points: int,
        about: Optional[str] = None, unverified: bool = False, ai_song: Optional[Song] = None,
    ) -> Dict[str, Any]:
        first_sound, first_word = first_sound_for(room.target_sound, line)
        # What was sung last counts, not the title. The AI's clip has its own last words.
        sung = (self.bank.ending(ai_song) if ai_song else None) or line
        last_sound, last_word = get_last_sound(sung, language)
        player.score += points
        room.played_songs.append({
            "id": _gen_id(),
            "round": room.round_number,
            "player_id": player.id,
            "player_name": player.name,
            "player_avatar": player.avatar,
            "translit_text": line,
            "song_title": title,
            "language_code": language,
            "language_label": LANGUAGE_LABELS.get(language, language),
            "first_word": first_word,
            "first_sound": first_sound,
            "last_word": last_word,
            "last_sound": last_sound,
            "points": points,
            "unverified": unverified,
            "about": {"en-IN": about} if about else {},
        })
        room.target_sound, room.last_word = last_sound, last_word
        room.passes_in_a_row = 0
        guesses = self._score_guesses(room, title, line)
        if player.score >= WIN_SCORE:
            room.winner_id = player.id
        room.advance_turn()

        next_player = room.current_player
        announcement = performance = None
        if ai_song:
            performance, announcement = await self._perform(room, ai_song, last_sound)
        elif not room.winner_id and next_player and not next_player.is_ai:
            announcement = await self.sarvam.synthesize_announcement(last_sound, next_player.language_code, title)
            room.start_turn()  # the clock starts once the host has spoken

        if room.winner_id:
            message = f"{player.name} wins the game with {player.score} points!"
        elif ai_song:
            heard = "..." + sung if sung != line else sung
            message = f'{player.name} sang "{title}" and ended on "{heard}". You sing from {last_sound}!'
        elif next_player and next_player.is_ai:
            named = f"That's {title}!" if title else f'I heard "{line}".'
            message = f'{named} You ended on "{last_word}", so I sing from {last_sound}.'
        elif unverified:
            message = f"Accepted for {points} points, but I don't know that song. Next sound: {last_sound}."
        else:
            message = f'{title or player.name + " got it"}! {player.name} ended on "{last_word}", so the next sound is {last_sound}.'
        return self._result(
            room, player, True, message,
            transcript=line, song_title=title, song_id=room.played_songs[-1]["id"],
            language_code=language, language_label=LANGUAGE_LABELS.get(language, language),
            first_word=first_word, first_sound=first_sound, last_word=last_word, next_sound=last_sound,
            points_earned=points, unverified=unverified, announcement=announcement, performance=performance,
            guesses=guesses,
            # Only a person is told what to sing next; on the AI's turn there is nobody to call.
            announcement_text=None if room.winner_id or not next_player or next_player.is_ai
            else (announcement or {}).get("text") or build_announcement_text(last_sound, next_player.language_code),
        )

    # ---------- guessing ----------
    def guess(self, room: Room, player: Player, text: str) -> Dict[str, Any]:
        """A waiting friend says which song they think the singer will pick. They may change it until the singing ends."""
        def no(message: str) -> Dict[str, Any]:
            return {"ok": False, "message": message}

        if room.winner_id or room.mode == "solo" or not room.target_sound:
            return no("There is nothing to guess right now.")
        if room.current_player is player:
            return no("It's your turn to sing!")
        if room.busy or room.guesses_locked:
            return no("Too late, guesses are closed for this song.")
        text = " ".join((text or "").split())[:MAX_GUESS_LENGTH]
        first_sound, _ = first_sound_for(room.target_sound, text)
        if not first_sound:
            return no("Type the song's name in English letters.")
        if not sounds_match(room.target_sound, first_sound):
            return no(f"That starts with {first_sound}. The song has to start with {room.target_sound}.")
        song = self._guessed_song(text)
        is_dup, _, reason = find_duplicate_song(text, room.played_songs, song.title if song else None)
        if is_dup:
            return no(reason)
        room.guesses[player.id] = song.title if song else text
        room.guessed_songs[player.id] = song
        return {"ok": True, "guess": room.guesses[player.id], "listed": bool(song)}

    def _guessed_song(self, text: str) -> Optional[Song]:
        return self.bank.find_title(text) or self.bank.identify(text)

    def _score_guesses(self, room: Room, title: Optional[str], line: str) -> List[Dict[str, Any]]:
        """Give friends their guess points. Guessing alone can't win: the last point has to be sung for."""
        scored = []
        for player in room.humans:
            guess = room.guesses.get(player.id)
            if not guess:
                continue
            song = room.guessed_songs.get(player.id)
            if song and title:
                right = song.title == title or same_song(song.title, title, line)
            else:
                right = same_song(guess, title, line)
            points = GUESS_POINTS if right else GUESS_TRY_POINTS if song else 0
            points = max(0, min(points, WIN_SCORE - 1 - player.score))
            player.score += points
            scored.append({
                "player_id": player.id, "name": player.name, "avatar": player.avatar,
                "guess": guess, "right": right, "points": points,
            })
        return sorted(scored, key=lambda g: not g["right"])

    async def _perform(
        self, room: Room, song: Song, next_sound: str
    ) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
        """The AI's turn as the player hears it: 'My turn!', the real song, then the next sound."""
        language = room.humans[0].language_code
        my_turn = MY_TURN_TEMPLATES.get(language, MY_TURN_TEMPLATES["hi-IN"]).format(title=song.title)
        lines = [self.sarvam.speak(my_turn, language)]
        if not room.winner_id:
            lines.append(self.sarvam.synthesize_announcement(next_sound, language))
        spoken = await asyncio.gather(*lines)
        clip = self.bank.preview(song)
        clip_seconds = (clip or {}).get("seconds", CLIP_SECONDS)  # stops right after its last words
        room.start_turn()
        if room.turn_deadline:
            room.turn_deadline += VOICE_SECONDS + (clip_seconds if clip else 0)
        performance = {
            "title": song.title,
            "source": song.source,
            "year": song.year,
            "language_label": song.language,
            "intro": spoken[0],
            "clip": clip,
            "clip_seconds": clip_seconds,
        }
        return performance, (spoken[1] if len(spoken) > 1 else None)

    async def play_ai_turn(self, room: Room) -> Optional[Dict[str, Any]]:
        """The AI answers in the language the human just sang in."""
        ai = room.current_player
        if not ai or not ai.is_ai or room.busy or room.winner_id:
            return None
        room.busy = True
        try:
            human = room.humans[0]
            sung_in = room.played_songs[-1]["language_code"] if room.played_songs else human.language_code
            if room.target_sound and random.random() < AI_BLANKS.get(room.level, 0):
                return self._ai_blank(room, ai)
            song = self.bank.pick(
                room.target_sound, [sung_in, human.language_code, "hi-IN"], room.played_songs, playable=True,
                level=room.level,
            )
            if song:
                ai.streak += 1
                bonus = STREAK_BONUS if room.level in AI_STREAK_LEVELS and ai.streak >= 2 else 0
                return await self._accept(
                    room, ai, song.title, song.title, song.language_code, BASE_POINTS + bonus, about=song.about, ai_song=song
                )
            ai.streak = 0
            # Beating the AI only counts if the player didn't pass on the same sound.
            beaten = not room.passes_in_a_row
            if beaten:
                human.score += BEAT_AI_BONUS
                if human.score >= WIN_SCORE:
                    room.winner_id = human.id
            stuck_on, room.target_sound = room.target_sound, None
            room.passes_in_a_row = 0
            room.advance_turn()
            outcome = f"You beat me! +{BEAT_AI_BONUS} points." if beaten else "Sing any song you like!"
            return self._result(
                room, ai, False, f"I have no song left for {stuck_on}. {outcome}", gate_failed="ai_stuck",
            )
        finally:
            room.busy = False

    def _ai_blank(self, room: Room, ai: Player) -> Dict[str, Any]:
        """Bulbul had songs left but lets this turn go, so there is no bonus for beating it."""
        ai.streak = 0
        missed, room.target_sound = room.target_sound, None
        room.passes_in_a_row = 0
        room.advance_turn()
        return self._result(
            room, ai, False, f"I can't think of a song for {missed}. Sing any song you like!", gate_failed="ai_stuck",
        )

    # ---------- hints, passing and time ----------
    def give_hint(self, room: Room, player: Player, action: str = "next") -> Dict[str, Any]:
        """Help the player remember one song: its cover, then a clip of it, then its title.

        "next" pays for the next step. "another" changes the song for free, once a turn, and keeps
        the steps already paid for. "show" repeats the card, for a page that was refreshed.
        """
        if room.current_player is not player or room.winner_id:
            return {"ok": False, "message": "Hints are for the player on the mic."}
        if room.busy:
            return {"ok": False, "message": "Still checking your song, one second!"}
        if action == "next":
            if room.hint_song and not self._hint_card(room)["next"]:
                return {"ok": False, "message": "No hints left for this turn."}
            room.hint_song = room.hint_song or self._pick_hint(room, player)
            if not room.hint_song:
                return {"ok": False, "message": "No hint for this sound. You can pass."}
            room.hints_used += 1
        elif not room.hint_song:
            return {"ok": False, "message": "Ask for a hint first."}
        elif action == "another":
            if room.hint_swapped:
                return {"ok": False, "message": "You can change the song once a turn."}
            song = self._pick_hint(room, player)
            if not song:
                return {"ok": False, "message": "That's the only song I have for this sound."}
            room.hint_swapped, room.hint_song = room.hint_song, song
        card = self._hint_card(room)
        new_clip = card["clip"] and (action == "another" or card["next"] == "title" and action == "next")
        if new_clip and room.turn_deadline and room.seconds_kept is None:
            room.turn_deadline += card["clip"]["seconds"] + CLIP_LOADING_SECONDS  # listening is free
        return {"ok": True, "play": bool(new_clip), **card}

    def _pick_hint(self, room: Room, player: Player) -> Optional[Song]:
        seen = [{"song_title": room.hint_song.title}] if room.hint_song else []
        return self.bank.pick(
            room.target_sound, [player.language_code, "hi-IN"], room.played_songs + seen, playable=True
        )

    def _hint_card(self, room: Room) -> Dict[str, Any]:
        """Only what has been paid for, so the page never holds an answer it isn't showing."""
        song = room.hint_song
        preview = self.bank.preview(song)
        steps = [step for step in HINT_STEPS if preview or step != "clip"]
        shown = steps[:room.hints_used]
        told = "title" in shown
        hidden = song.is_title_song and not told
        return {
            "blanks": song.blanks,
            "title": song.title if told else None,
            "source": None if hidden else song.source,
            "year": song.year,
            "language_label": song.language,
            # A film's cover has its name on it, so a title song's cover has to wait.
            "artwork": preview["artwork"] if preview and not hidden else None,
            "clip": {"url": preview["url"], "seconds": preview["seconds"]} if "clip" in shown else None,
            "link": preview["link"] if preview and told else None,
            "next": steps[len(shown)] if len(shown) < len(steps) else None,
            "can_swap": room.hint_swapped is None,
        }

    def recording(self, room: Room, player: Player) -> None:
        """Pause the clock while the player sings. The recording itself has a time limit."""
        if room.current_player is player and room.turn_deadline and room.seconds_kept is None:
            room.seconds_kept = max(0.0, room.turn_deadline - time.time())
            room.turn_deadline = time.time() + RECORDING_GRACE_SECONDS

    def recording_over(self, room: Room) -> None:
        """Carry on from where the clock was paused, with time for another try."""
        if room.seconds_kept is not None:
            room.turn_deadline = time.time() + max(room.seconds_kept, MIN_RETRY_SECONDS)
            room.seconds_kept = None

    def pass_turn(self, room: Room, timed_out: bool = False) -> Dict[str, Any]:
        player = room.current_player
        player.streak = 0
        room.passes_in_a_row += 1
        solo = room.mode == "solo"  # the AI takes the same sound, and the points for it
        reset = not solo and bool(room.target_sound) and room.passes_in_a_row >= len(room.humans)
        if reset:
            room.target_sound = None
            room.passes_in_a_row = 0
        room.advance_turn()
        what = "ran out of time" if timed_out else "passed the mic"
        if solo:
            next_up = f"{AI_NAME} takes {room.target_sound}!" if room.target_sound else f"{AI_NAME} starts."
        else:
            next_up = "Sing any song you like!" if reset else f"Over to {room.current_player.name}."
        return self._result(
            room, player, False, f"{player.name} {what}. {next_up}", gate_failed="timeout" if timed_out else "skipped"
        )

    def expired(self, room: Room) -> bool:
        return bool(room.turn_deadline and not room.busy and not room.winner_id and time.time() > room.turn_deadline)

    async def add_song_card(self, room: Room, song_id: Optional[str]) -> bool:
        """Translate 'what did they just sing?' for every language in the room."""
        entry = next((s for s in room.played_songs if s["id"] == song_id), None)
        if not entry or not entry["about"]:
            return False
        for lang in {p.language_code for p in room.humans} - {"en-IN"}:
            entry["about"][lang] = await self.sarvam.translate(entry["about"]["en-IN"], lang)
        return True
