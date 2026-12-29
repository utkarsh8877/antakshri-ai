"""Tests for the song list, the AI modes, the HTTP API and Sarvam failures."""
from __future__ import annotations

import asyncio
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import httpx
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend import limits, main, sarvam_client
from backend.dedup import find_duplicate_song
from backend.game import CLIP_LOADING_SECONDS, CLIP_SECONDS, WIN_SCORE, GameManager
from backend.limits import DailyCap, RateLimiter, visitor_ip
from backend.phonetics import SOUND_SCRIPT_HINTS, first_sound_for, get_first_sound, get_first_sounds, get_last_sound, how_hard, sounds_match
from backend.sarvam_client import SarvamClient
from backend.songbank import SongBank, song_key, title_was_sung


REAL_CLIENT = httpx.AsyncClient  # the tests swap in a fake one


def run(coro):
    return asyncio.run(coro)


def mock_manager() -> GameManager:
    sarvam = SarvamClient()
    sarvam.mock_mode = True
    return GameManager(sarvam)


class TestSounds(unittest.TestCase):
    def test_last_sounds(self) -> None:
        cases = {"piya": "Y", "gaye": "Y", "achha": "CH", "rang": "G", "baby": "B", "hai": "H", "gale": "L",
                 "high": "H", "know": "N", "yellow": "L", "though": "TH"}
        for word, sound in cases.items():
            self.assertEqual(get_last_sound(word)[0], sound, word)

    def test_nasal_endings_are_not_an_n(self) -> None:
        cases = {"aankhen": "KH", "baatein": "T", "raaton": "T", "khushiyan": "Y", "kahan": "H", "hoon": "H", "main": "M",
                 "kyun": "Y", "nahin": "H", "nahi": "H", "saanson": "S", "lagaun": "G", "kaun": "N", "gaon": "V", "chhaon": "V",
                 # A real N
                 "jaan": "N", "dhadkan": "N", "sukoon": "N", "chain": "N", "din": "N", "Pathaan": "N", "moon": "N",
                 "person": "N", "station": "N", "heaven": "N", "cartoon": "N"}
        for word, sound in cases.items():
            self.assertEqual(get_last_sound(word)[0], sound, word)
        for word, language, sound in (("vandhein", "ta-IN", "N"), ("kashbon", "bn-IN", "N"), ("main", "en-IN", "N"), ("main", "hi-IN", "M")):
            self.assertEqual(get_last_sound(word, language)[0], sound, word)

    def test_english_spelling_is_heard_not_read(self) -> None:
        for word, sound in {"dance": "S", "change": "J", "bridge": "J", "enough": "F", "climb": "M", "aayenge": "G", "lage": "G"}.items():
            self.assertEqual(get_last_sound(word)[0], sound, word)
        for word, sound in {"know": "N", "write": "R", "who": "H", "city": "S", "christmas": "K", "gentleman": "J",
                            "chand": "CH", "call": "K", "geet": "G", "why": "V"}.items():
            self.assertEqual(get_first_sound(word)[0], sound, word)
        self.assertEqual([s for s, _ in get_first_sounds("One Love")], ["O", "V"])

    def test_an_opening_call_leaves_the_song_its_own_letter(self) -> None:
        for line, sounds in {
            "Aa kesariya tera ishq hai": "A K", "O o jaane jaana": "O J", "Hey jaana": "H J", "Arre deewano": "A D",
            "Ae dil hai mushkil": "A D", "Aaaa kabira": "A K",
            "Oh jaane jaana": "O J", "Aah kesariya": "A K", "Oh oh": "O", "Hmm kabira": "K", "La la la kabira": "K",
            # Real first words, however much they look like a call
            "Aaja nachle": "A", "Aayega aayega": "A", "Hosanna hosanna": "H", "Aa": "A", "Kesariya": "K", "Ek o jaana": "E",
        }.items():
            self.assertEqual(" ".join(s for s, _ in get_first_sounds(line)), sounds, line)
        self.assertEqual(first_sound_for("K", "Aa kesariya"), ("K", "kesariya"))
        self.assertEqual(first_sound_for("A", "Aa kesariya"), ("A", "aa"))
        self.assertEqual(first_sound_for(None, "Aa kesariya"), ("A", "aa"))
        self.assertEqual(first_sound_for("K", ""), ("", ""))

    def test_an_opening_call_in_a_game(self) -> None:
        for target, fits in (("K", True), ("KH", True), ("A", True), ("T", False)):
            gm = mock_manager()
            room, player = gm.create_room("Asha")
            room.target_sound = target
            result = run(gm.process_turn(room, player, "Aa kesariya"))
            self.assertEqual(result["accepted"], fits, target)
            if fits:
                self.assertEqual(result["first_sound"], "A" if target == "A" else "K")
                self.assertEqual((result["song_title"], result["next_sound"]), ("Kesariya", "Y"))
            else:
                self.assertIn('"aa" starts with "A" and "kesariya" starts with "K"', result["message"])

    def test_aspirated_sounds_accept_their_plain_partner(self) -> None:
        self.assertTrue(sounds_match("KH", "K"))
        self.assertTrue(sounds_match("T", "TH"))
        self.assertFalse(sounds_match("CH", "K"))

    def test_every_sound_has_a_letter_in_every_language(self) -> None:
        for sound, letters in SOUND_SCRIPT_HINTS.items():
            self.assertEqual(set(letters), set(sarvam_client.ANNOUNCE_TEMPLATES), sound)


class TestSongBank(unittest.TestCase):
    def setUp(self) -> None:
        self.bank = SongBank()

    def test_every_ending_can_be_answered(self) -> None:
        for song in self.bank.songs:
            self.assertTrue(
                any(sounds_match(song.last_sound, other.first_sound) for other in self.bank.songs), song.title
            )

    def test_no_duplicate_titles(self) -> None:
        keys = [(s.title.lower(), s.language_code) for s in self.bank.songs]
        self.assertEqual(len(keys), len(set(keys)))

    def test_misheard_titles_are_recognised(self) -> None:
        # What Saaras really wrote for noisy clips of these songs.
        for heard, title in {
            "Sheel ki jawane.": "Sheila Ki Jawani", "Rattan Lambiayan.": "Raataan Lambiyan",
            "Rakamkeia Katu.": "Rakkamma Kaiya Thattu", "Nagara sang daal.": "Nagada Sang Dhol",
            "Salem Rocky Bay.": "Salaam Rocky Bhai", "Minchuji meenu bairalu.": "Minchagi Neenu Baralu",
        }.items():
            song = self.bank.identify(heard)
            self.assertEqual(song and song.title, title, heard)

    def test_talking_and_unclear_lines_are_not_named(self) -> None:
        for heard in ("Tum kahan ho abhi?", "Paani ka jalas de do.", "Mausam gadhak garam hai.", "Mera phone charge nahi hai.",
                      "Nilakeyanakru.", "Lose you pain.", "Keerthima.", "Butter Balm.", "", "la la la la", "ra ra ra ra"):
            self.assertIsNone(self.bank.identify(heard), heard)

    def test_songs_to_listen_for_all_fit_in_one_request(self) -> None:
        self.assertEqual(self.bank.titles_for(None), [])
        self.assertIn("Kabira", self.bank.titles_for("KH"))
        for sound in SOUND_SCRIPT_HINTS:
            titles = self.bank.titles_for(sound)
            self.assertTrue(0 < len(titles) <= sarvam_client.MAX_KEYTERMS, sound)
            self.assertTrue(all(len(t) <= 64 and sounds_match(sound, get_first_sound(t)[0]) for t in titles))

    def test_every_language_can_play(self) -> None:
        self.assertEqual({s.language_code for s in self.bank.songs}, set(sarvam_client.ANNOUNCE_TEMPLATES))
        self.assertEqual(len(sarvam_client.ANNOUNCE_TEMPLATES), 11)  # 10 Indian languages + English

    def test_identify(self) -> None:
        self.assertEqual(self.bank.identify("chaiya chaiya chaiya").title, "Chaiyya Chaiyya")
        self.assertEqual(self.bank.identify("rowdy baby hey").title, "Rowdy Baby")
        self.assertIsNone(self.bank.identify("blorp zindle quax"))
        self.assertIsNone(self.bank.identify("main bahut happy hoon"))

    def test_every_listed_title_is_accepted(self) -> None:
        gm = mock_manager()
        for song in gm.bank.songs:
            room, player = gm.create_room("Asha", song.language_code)
            result = run(gm.process_turn(room, player, song.title, song.language_code))
            self.assertTrue(result["accepted"], f"{song.title}: {result['message']}")
            self.assertEqual(result["song_title"], song.title)

    def test_spam_is_still_rejected(self) -> None:
        for line in ("na na na na", "la la la", "blorp", "hello hello hello hello"):
            gm = mock_manager()
            room, player = gm.create_room("Asha")
            self.assertEqual(run(gm.process_turn(room, player, line))["gate_failed"], "real_song", line)

    def test_similar_but_different_songs_are_not_repeats(self) -> None:
        played = [{"translit_text": "dil to pagal hai", "song_title": "Dil To Pagal Hai"}]
        self.assertFalse(find_duplicate_song("dil to bachcha hai", played)[0])


class TestModes(unittest.TestCase):
    def test_solo_ai_answers_in_the_language_sung(self) -> None:
        gm = mock_manager()
        room, me = gm.create_room("Asha", "hi-IN", mode="solo")
        self.assertTrue(run(gm.process_turn(room, me, "rowdy baby", "ta-IN"))["accepted"])
        self.assertTrue(room.current_player.is_ai)
        reply = run(gm.play_ai_turn(room))
        self.assertTrue(reply["accepted"])
        self.assertTrue(sounds_match("B", get_first_sound(reply["song_title"])[0]))
        self.assertIs(room.current_player, me)

        gm.bank.previews = {}  # so only the language decides
        room, me = gm.create_room("Asha", "hi-IN", mode="solo")
        run(gm.process_turn(room, me, "why this kolaveri di", "ta-IN"))  # ends in D
        self.assertEqual(run(gm.play_ai_turn(room))["language_code"], "ta-IN")

    def test_ai_performs_a_real_song_then_gives_the_next_sound(self) -> None:
        gm = mock_manager()
        song = next(s for s in gm.bank.songs if s.title == "Brown Munde")
        gm.bank.previews = {song_key(song): {"url": "https://example.com/clip.m4a"}}
        room, me = gm.create_room("Asha", "pa-IN", mode="solo")
        heard = run(gm.process_turn(room, me, "rowdy baby"))
        self.assertIn('ended on "baby"', heard["message"])
        reply = run(gm.play_ai_turn(room))
        self.assertEqual(reply["performance"]["title"], "Brown Munde")  # the only one with a clip
        self.assertEqual(reply["performance"]["clip"]["url"], "https://example.com/clip.m4a")
        self.assertIn("Brown Munde", reply["performance"]["intro"]["text"])
        self.assertIn("D", reply["announcement"]["text"])
        # The player's 60 seconds only start after the song.
        self.assertGreater(room.turn_deadline - time.time(), 60 + CLIP_SECONDS - 1)

    def test_next_sound_is_the_last_word_sung_not_the_title(self) -> None:
        gm = mock_manager()
        room, me = gm.create_room("Asha", mode="solo")
        heard = run(gm.process_turn(room, me, "tujhe dekha to ye jaana sanam"))
        self.assertEqual((heard["song_title"], heard["next_sound"]), ("Tujhe Dekha To", "M"))

        song = next(s for s in gm.bank.songs if s.title == "Malhari")
        gm.bank.previews = {song_key(song): {"url": "x", "sung": "khel khel mein baaji maari re", "seconds": 11.5}}
        reply = run(gm.play_ai_turn(room))
        self.assertEqual((reply["song_title"], reply["last_word"], room.target_sound), ("Malhari", "re", "R"))
        self.assertEqual(reply["performance"]["clip_seconds"], 11.5)

        gm.bank.previews[song_key(song)]["sung"] = ""  # mostly music: the title is all we have
        self.assertIsNone(gm.bank.ending(song))

    def test_levels_leave_easier_or_harder_sounds(self) -> None:
        bank = SongBank()

        def average(level: str) -> float:
            left = []
            for sound in "ABDEGHIJKLMNOPRSTUVY":
                for _ in range(30):
                    song = bank.pick(sound, ["hi-IN"], [], playable=True, level=level)
                    self.assertTrue(sounds_match(sound, song.first_sound))
                    self.assertEqual(song.language_code, "hi-IN")
                    left.append(how_hard(get_last_sound(bank.ending(song) or song.title)[0]))
            return sum(left) / len(left)

        easy, medium, hard = average("easy"), average("medium"), average("hard")
        self.assertLess(easy + 1, medium)
        self.assertLess(medium + 1, hard)

    def test_easy_bulbul_forgets_and_hard_bulbul_scores_streaks(self) -> None:
        def ai_turns(level: str, roll: float) -> list:
            gm = mock_manager()
            room, _ = gm.create_room("Asha", mode="solo", level=level)
            replies = []
            with mock.patch("backend.game.random.random", return_value=roll):
                for _ in range(3):
                    room.target_sound, room.current_turn_index = "K", 1
                    replies.append((run(gm.play_ai_turn(room)), room.target_sound, [p.score for p in room.players]))
            return replies

        blank, target, scores = ai_turns("easy", 0.0)[0]
        self.assertEqual((blank["accepted"], blank["gate_failed"], target, scores), (False, "ai_stuck", None, [0, 0]))
        self.assertIn("any song you like", blank["message"])
        self.assertEqual([s[1] for _, _, s in ai_turns("easy", 0.99)], [10, 20, 30])
        self.assertEqual([s[1] for _, _, s in ai_turns("medium", 0.0)], [10, 20, 30])
        self.assertEqual([s[1] for _, _, s in ai_turns("hard", 0.0)], [10, 25, 40])

    def test_levels_change_the_solo_clock_only(self) -> None:
        gm = GameManager(SarvamClient())
        for level, seconds in (("easy", 90), ("medium", 60), ("hard", 40)):
            room, _ = gm.create_room("Asha", mode="solo", level=level)
            room.played_songs.append({})
            room.start_turn()
            self.assertAlmostEqual(room.turn_deadline - time.time(), seconds, delta=1)
        self.assertEqual(gm.create_room("Asha", mode="group", level="hard")[0].level, "medium")

    def test_player_wins_bonus_when_ai_is_stuck(self) -> None:
        gm = mock_manager()
        room, me = gm.create_room("Asha", mode="solo")
        run(gm.process_turn(room, me, "rowdy baby"))
        gm.bank.songs = []
        before = me.score
        self.assertEqual(run(gm.play_ai_turn(room))["gate_failed"], "ai_stuck")
        self.assertGreater(me.score, before)
        self.assertIsNone(room.target_sound)
        self.assertIs(room.current_player, me)

    def test_passing_in_solo_gives_the_ai_the_sound(self) -> None:
        for timed_out in (False, True):
            gm = mock_manager()
            room, me = gm.create_room("Asha", mode="solo")
            run(gm.process_turn(room, me, "rowdy baby"))
            run(gm.play_ai_turn(room))
            sound, before = room.target_sound, room.players[1].score
            result = gm.pass_turn(room, timed_out=timed_out)
            self.assertIn(f"Bulbul takes {sound}", result["message"])
            self.assertTrue(room.current_player.is_ai)
            reply = run(gm.play_ai_turn(room))
            self.assertTrue(sounds_match(sound, get_first_sound(reply["song_title"])[0]))
            self.assertGreater(room.players[1].score, before)
            self.assertIs(room.current_player, me)

    def test_only_passing_loses_the_solo_game(self) -> None:
        gm = mock_manager()
        room, me = gm.create_room("Asha", mode="solo")
        for _ in range(WIN_SCORE // 10):
            gm.pass_turn(room)
            run(gm.play_ai_turn(room))
        self.assertEqual(room.winner_id, room.players[1].id)
        self.assertEqual(me.score, 0)

    def test_no_bonus_for_passing_on_a_sound_the_ai_cannot_sing(self) -> None:
        gm = mock_manager()
        room, me = gm.create_room("Asha", mode="solo")
        run(gm.process_turn(room, me, "rowdy baby"))
        run(gm.play_ai_turn(room))
        gm.bank.songs, before = [], me.score
        gm.pass_turn(room)
        self.assertEqual(run(gm.play_ai_turn(room))["gate_failed"], "ai_stuck")
        self.assertEqual(me.score, before)
        self.assertIsNone(room.target_sound)
        self.assertIs(room.current_player, me)

    def test_player_is_not_called_on_the_ai_turn(self) -> None:
        gm = mock_manager()
        room, me = gm.create_room("Asha", mode="solo")
        self.assertIsNone(run(gm.process_turn(room, me, "rowdy baby"))["announcement_text"])
        self.assertTrue(run(gm.play_ai_turn(room))["announcement_text"])

    def test_hints_fit_the_sound_cost_points_and_run_out(self) -> None:
        gm = mock_manager()
        room, p1 = gm.create_room("A", "ta-IN")
        _, p2 = gm.join_room(room.code, "B", "pa-IN")
        run(gm.process_turn(room, p1, "rowdy baby"))
        self.assertFalse(gm.give_hint(room, p1)["ok"])
        cover, clip, title = (gm.give_hint(room, p2) for _ in range(3))
        self.assertEqual([c["next"] for c in (cover, clip, title)], ["clip", "title", None])
        self.assertFalse(gm.give_hint(room, p2)["ok"])
        self.assertEqual(room.hint_song.language_code, "pa-IN")
        run(gm.process_turn(room, p2, title["title"]))
        self.assertEqual(p2.score, 4)

    def test_each_hint_holds_only_what_was_paid_for(self) -> None:
        gm = mock_manager()
        room, me = gm.create_room("A")
        gm.bank.pick = lambda *a, **k: next(s for s in gm.bank.songs if s.title == "Chaiyya Chaiyya")
        cover, clip, title = (gm.give_hint(room, me) for _ in range(3))
        self.assertEqual((cover["blanks"], cover["source"]), ("C______ C______", "Dil Se"))
        self.assertTrue(cover["artwork"])
        self.assertNotIn("Chaiyya", json.dumps(cover))
        self.assertIsNone(cover["clip"])
        self.assertTrue(clip["play"] and clip["clip"]["url"])
        self.assertNotIn("Chaiyya", json.dumps(clip))
        self.assertEqual(title["title"], "Chaiyya Chaiyya")
        self.assertFalse(title["play"])

    def test_a_title_song_does_not_name_its_film_early(self) -> None:
        gm = mock_manager()
        room, me = gm.create_room("A")
        gm.bank.pick = lambda *a, **k: next(s for s in gm.bank.songs if s.title == "Kal Ho Naa Ho")
        cover, _, title = (gm.give_hint(room, me) for _ in range(3))
        self.assertEqual((cover["source"], cover["artwork"]), (None, None))
        self.assertEqual(title["source"], "Kal Ho Naa Ho")
        self.assertTrue(title["artwork"])

    def test_a_song_without_a_clip_skips_that_hint(self) -> None:
        gm = mock_manager()
        gm.bank.previews = {}
        room, me = gm.create_room("A")
        self.assertEqual([gm.give_hint(room, me)["next"] for _ in range(2)], ["title", None])
        self.assertFalse(gm.give_hint(room, me)["ok"])
        self.assertEqual(room.hints_used, 2)

    def test_changing_the_hint_song_is_free_once_a_turn(self) -> None:
        gm = mock_manager()
        room, me = gm.create_room("A")
        self.assertFalse(gm.give_hint(room, me, "another")["ok"])
        gm.give_hint(room, me)
        first = room.hint_song
        self.assertFalse(gm.give_hint(room, me, "another")["can_swap"])
        self.assertNotEqual(room.hint_song, first)
        self.assertEqual(room.hints_used, 1)
        self.assertFalse(gm.give_hint(room, me, "another")["ok"])
        self.assertTrue(gm.give_hint(room, me, "show")["ok"])
        self.assertEqual(room.hints_used, 1)
        room.start_turn()
        self.assertFalse(gm.give_hint(room, me, "show")["ok"])

    def test_listening_to_a_hint_does_not_use_up_the_clock(self) -> None:
        gm = mock_manager()
        room, p1 = gm.create_room("A")
        _, p2 = gm.join_room(room.code, "B")
        run(gm.process_turn(room, p1, "rowdy baby"))
        start = room.turn_deadline
        gm.give_hint(room, p2)
        self.assertEqual(room.turn_deadline, start)
        clip = gm.give_hint(room, p2)["clip"]
        self.assertAlmostEqual(room.turn_deadline, start + clip["seconds"] + CLIP_LOADING_SECONDS)
        gm.give_hint(room, p2, "show")
        gm.give_hint(room, p2)
        self.assertAlmostEqual(room.turn_deadline, start + clip["seconds"] + CLIP_LOADING_SECONDS)

    def test_everyone_passing_frees_the_sound(self) -> None:
        gm = mock_manager()
        room, p1 = gm.create_room("A")
        gm.join_room(room.code, "B")
        run(gm.process_turn(room, p1, "rowdy baby"))
        gm.pass_turn(room)
        self.assertEqual(room.target_sound, "B")
        gm.pass_turn(room)
        self.assertIsNone(room.target_sound)

    def test_clock_only_runs_after_the_first_song(self) -> None:
        gm = mock_manager()
        room, p1 = gm.create_room("A")
        gm.join_room(room.code, "B")
        self.assertIsNone(room.turn_deadline)
        run(gm.process_turn(room, p1, "rowdy baby"))
        self.assertFalse(gm.expired(room))
        room.turn_deadline = time.time() - 1
        self.assertTrue(gm.expired(room))
        room.busy = True
        self.assertFalse(gm.expired(room))

    def test_singing_pauses_the_clock(self) -> None:
        gm = mock_manager()
        room, me = gm.create_room("Asha", mode="solo")
        run(gm.process_turn(room, me, "rowdy baby"))
        run(gm.play_ai_turn(room))
        room.turn_deadline = time.time() + 25
        gm.recording(room, me)
        self.assertTrue(room.to_dict()["singing"])
        room.turn_deadline -= 30  # half a minute of singing
        self.assertFalse(gm.expired(room))
        gm.recording_over(room)
        self.assertFalse(room.to_dict()["singing"])
        self.assertAlmostEqual(room.turn_deadline - time.time(), 25, delta=1)

        room.turn_deadline = time.time() + 2  # nearly out of time: still a fair second try
        gm.recording(room, me)
        gm.recording_over(room)
        self.assertGreater(room.turn_deadline - time.time(), 9)

    def test_win_and_restart(self) -> None:
        gm = mock_manager()
        room, p1 = gm.create_room("A")
        p1.score = WIN_SCORE - 1
        run(gm.process_turn(room, p1, "rowdy baby"))
        self.assertEqual(room.to_dict()["winner"]["id"], p1.id)
        self.assertEqual(run(gm.process_turn(room, p1, "brown munde"))["gate_failed"], "finished")
        gm.restart(room)
        self.assertEqual((p1.score, room.winner_id, room.target_sound), (0, None, None))

    def test_leaving_keeps_the_right_player_on_the_mic(self) -> None:
        gm = mock_manager()
        room, p1 = gm.create_room("A")
        _, p2 = gm.join_room(room.code, "B")
        _, p3 = gm.join_room(room.code, "C")
        run(gm.process_turn(room, p1, "rowdy baby"))
        gm.leave_room(room, p1)
        self.assertIs(room.current_player, p2)
        gm.leave_room(room, p2)
        self.assertIs(room.current_player, p3)
        gm.leave_room(room, p3)
        self.assertIsNone(gm.get_room(room.code))


class TestGuesses(unittest.TestCase):
    def setUp(self) -> None:
        self.manager = mock_manager()
        self.room, self.singer = self.manager.create_room("Riya")
        self.simran = self.room.add_player("Simran")
        self.arjun = self.room.add_player("Arjun")
        self.room.target_sound = "K"

    def guess(self, player, text):
        return self.manager.guess(self.room, player, text)

    def sing(self, line, **verdict):
        """Riya sings, and the song check answers as given."""
        checked = {"is_real_song": True, "song_title": None, **verdict}
        with mock.patch.object(self.manager.sarvam, "verify_real_song", mock.AsyncMock(return_value=checked)):
            return run(self.manager.process_turn(self.room, self.singer, line, "hi-IN"))

    def test_the_right_song_scores_five_and_a_fair_try_one(self) -> None:
        self.assertEqual(self.guess(self.simran, "kabiraa")["guess"], "Kabira")
        self.assertTrue(self.guess(self.arjun, "kesariya")["listed"])
        self.assertEqual(sorted(self.room.to_dict()["guessed"]), sorted([self.simran.id, self.arjun.id]))
        self.assertNotIn("Kabira", json.dumps(self.room.to_dict()))  # secret until the song is accepted
        res = self.sing("kabira kabira", song_title="Kabira")
        self.assertEqual([(g["name"], g["right"], g["points"]) for g in res["guesses"]], [("Simran", True, 5), ("Arjun", False, 1)])
        self.assertEqual([p.score for p in self.room.players], [10, 5, 1])
        self.assertEqual(self.room.to_dict()["guessed"], [])  # a fresh start for the next song

    def test_songs_that_are_not_on_the_list(self) -> None:
        self.assertFalse(self.guess(self.simran, "khoya hua sitara")["listed"])
        self.guess(self.arjun, "kuch aur gaana hai")
        res = self.sing("khoya hua sitara mera", unverified=True)  # nobody can name it, so the words decide
        self.assertEqual({g["name"]: g["points"] for g in res["guesses"]}, {"Simran": 5, "Arjun": 0})

    def test_short_common_words_do_not_match_an_unnamed_song(self) -> None:
        self.guess(self.simran, "ki hai")
        self.assertFalse(self.sing("kya baat ki hai tumne", unverified=True)["guesses"][0]["right"])

    def test_who_may_guess_and_what(self) -> None:
        for player, text in ((self.singer, "kabira"), (self.simran, "zinda"), (self.simran, "  "), (self.simran, "\u0915\u092c\u0940\u0930\u093e")):
            self.assertFalse(self.guess(player, text)["ok"], text)
        self.room.busy = True  # the recording has arrived
        self.assertIn("closed", self.guess(self.simran, "kabira")["message"])
        self.room.busy = False
        self.room.target_sound = None  # the opening song can be anything
        self.assertFalse(self.guess(self.simran, "kabira")["ok"])
        self.assertEqual(self.room.guesses, {})

    def test_a_song_already_sung_is_refused(self) -> None:
        self.sing("kabira kabira", song_title="Kabira")
        self.room.target_sound = "K"
        self.assertIn("already sung", self.guess(self.singer, "kabira")["message"])

    def test_a_guess_can_be_changed_and_survives_a_wrong_letter(self) -> None:
        self.guess(self.simran, "kesariya")
        self.guess(self.simran, "kabira")
        self.assertEqual(self.sing("zindagi")["gate_failed"], "sound_match")
        self.assertEqual(self.room.guesses, {self.simran.id: "Kabira"})
        self.assertTrue(self.guess(self.arjun, "kesariya")["ok"])

    def test_guesses_close_once_a_refused_song_has_been_heard(self) -> None:
        self.assertEqual(self.sing("kata pata zata", is_real_song=False)["gate_failed"], "real_song")
        self.assertFalse(self.guess(self.simran, "kabira")["ok"])
        self.manager.pass_turn(self.room)
        self.assertTrue(self.guess(self.arjun, "kabira")["ok"])

    def test_guessing_alone_cannot_win(self) -> None:
        self.simran.score, self.arjun.score = WIN_SCORE - 2, WIN_SCORE - 1
        self.guess(self.simran, "kabira")
        self.guess(self.arjun, "kabira")
        self.sing("kabira kabira", song_title="Kabira")
        self.assertEqual((self.simran.score, self.arjun.score), (WIN_SCORE - 1, WIN_SCORE - 1))
        self.assertIsNone(self.room.winner_id)

    def test_a_friend_who_leaves_takes_their_guess(self) -> None:
        self.guess(self.simran, "kabira")
        self.manager.leave_room(self.room, self.simran)
        self.assertEqual(self.sing("kabira kabira", song_title="Kabira")["guesses"], [])


class TestSarvamCalls(unittest.TestCase):
    """The live code path, with Sarvam's replies faked."""

    def client(self, handler) -> SarvamClient:
        patcher = mock.patch.object(
            sarvam_client.httpx, "AsyncClient",
            lambda **kw: REAL_CLIENT(transport=httpx.MockTransport(handler), **kw),
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        sarvam = SarvamClient()
        sarvam.mock_mode, sarvam.api_key = False, "test"
        return sarvam

    @staticmethod
    def chat(content):
        return lambda _: httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    def test_saaras_is_told_which_songs_fit(self) -> None:
        sent = []

        def handler(request):
            sent.append(request.content.decode("utf-8", "ignore"))
            return httpx.Response(200, json={"transcript": "Kabira Kabira", "language_code": "hi-IN"})

        sarvam = self.client(handler)
        self.assertFalse(sarvam.use_keyterms)  # off unless asked for
        sarvam.use_keyterms = True
        heard = run(sarvam.transcribe_audio(b"x", keyterms=[f"Song {i}" for i in range(60)]))
        self.assertEqual(heard["transcript"], "Kabira Kabira")
        self.assertIn('name="keyterms"', sent[0])
        self.assertIn('"Song 49"]', sent[0])  # 50 at most
        run(sarvam.transcribe_audio(b"x", keyterms=[]))
        sarvam.use_keyterms = False
        run(sarvam.transcribe_audio(b"x", keyterms=["Kabira"]))
        sarvam.use_keyterms, sarvam.stt_model = True, "saaras:v3"
        run(sarvam.transcribe_audio(b"x", keyterms=["Kabira"]))
        self.assertFalse(any("keyterms" in body for body in sent[1:]))

    def test_singing_still_works_if_saaras_refuses_the_songs(self) -> None:
        sent = []

        def handler(request):
            sent.append(b"keyterms" in request.content)
            self.assertIn(b"the singing", request.content)
            return httpx.Response(400 if sent[-1] else 200, json={"transcript": "Kabira"})

        sarvam = self.client(handler)
        sarvam.use_keyterms = True
        heard = run(sarvam.transcribe_audio(b"the singing", keyterms=["Kabira"]))
        self.assertEqual((heard["transcript"], sent), ("Kabira", [True, False]))

    def test_gibberish_is_rejected(self) -> None:
        sarvam = self.client(self.chat('{"verdict": "gibberish", "song_title": null, "reason": "Not a song"}'))
        self.assertFalse(run(sarvam.verify_real_song("blorp zindle quax"))["is_real_song"])

    def judges(self, verdict, gibberish, talking=0.0, title=None):
        """105B gives a verdict and Prism a probability, each at its own address."""
        def handler(request):
            if request.url.path == "/v2/systemone":
                body = json.loads(request.content)
                self.assertEqual((body["model"], body["state"]), ("sarvam-prism", "kuch ajeeb si line"))
                return httpx.Response(200, json={"answers": {
                    "gibberish": {"type": "noul", "noul": gibberish}, "talking": {"type": "noul", "noul": talking}}})
            if verdict is None:
                return httpx.Response(500)
            return self.chat(json.dumps({"verdict": verdict, "song_title": title}))(request)
        return run(self.client(handler).verify_real_song("kuch ajeeb si line"))

    def test_prism_decides_what_is_gibberish(self) -> None:
        saved = self.judges("gibberish", 0.3)
        self.assertTrue(saved["is_real_song"] and saved["unverified"])
        self.assertFalse(self.judges("gibberish", 0.95)["is_real_song"])
        self.assertFalse(self.judges("unsure", 0.95)["is_real_song"])
        self.assertTrue(self.judges("real", 0.95)["is_real_song"])

    def test_talking_is_turned_away_unless_the_song_is_known(self) -> None:
        with mock.patch("backend.sarvam_client.TALK_CERTAINTY", None):  # no limit: it only reports the score
            watching = self.judges("unsure", 0.0, talking=0.99)
        self.assertTrue(watching["is_real_song"])
        self.assertEqual(watching["checks"]["talking"], 0.99)
        with mock.patch("backend.sarvam_client.TALK_CERTAINTY", 0.85):
            talk = self.judges("unsure", 0.0, talking=0.95)
            self.assertFalse(talk["is_real_song"])
            self.assertIn("talking", talk["reason"])
            self.assertFalse(self.judges("real", 0.0, talking=0.95)["is_real_song"])  # "real", but can't say which
            self.assertTrue(self.judges("real", 0.0, talking=0.95, title="Ajeeb Si")["is_real_song"])
            self.assertTrue(self.judges("unsure", 0.0, talking=0.8)["is_real_song"])
            with self.assertLogs("antakshri.sarvam", "WARNING"):
                self.assertFalse(self.judges(None, 0.0, talking=0.95)["is_real_song"])

    def test_prism_still_works_when_the_llm_is_down(self) -> None:
        with self.assertLogs("antakshri.sarvam", "WARNING"):
            self.assertFalse(self.judges(None, 0.95)["is_real_song"])
            self.assertTrue(self.judges(None, 0.1)["is_real_song"])

    def test_empty_reply_is_marked_unverified_and_scores_less(self) -> None:
        sarvam = self.client(self.chat(None))
        gm = GameManager(sarvam)
        room, p1 = gm.create_room("A")
        with self.assertLogs("antakshri.sarvam", "WARNING"):
            result = run(gm.process_turn(room, p1, "blorp zindle quax"))
        self.assertTrue(result["unverified"])
        self.assertEqual(p1.score, 5)

    def test_unlisted_song_from_the_llm(self) -> None:
        sarvam = self.client(self.chat(
            '```json\n{"verdict": "real", "song_title": "Some Song", "film_or_artist": "Some Film"}\n```'
        ))
        verdict = run(sarvam.verify_real_song("song for some unlisted line"))
        self.assertEqual(verdict["song_title"], "Some Song")
        self.assertIn("Some Film", verdict["about"])

    def test_unknown_song_is_accepted_for_fewer_points_and_not_named(self) -> None:
        gm = GameManager(self.client(self.chat('{"verdict": "unsure", "song_title": "A Guess"}')))
        room, p1 = gm.create_room("A")
        result = run(gm.process_turn(room, p1, "some words from a rare song"))
        self.assertTrue(result["accepted"])
        self.assertIsNone(result["song_title"])
        self.assertEqual(p1.score, 5)

    def test_title_that_was_not_sung_is_not_repeated(self) -> None:
        sarvam = self.client(self.chat('{"verdict": "real", "song_title": "Papa Was a Rollin\' Stone", "film_or_artist": "X"}'))
        verdict = run(sarvam.verify_real_song("some other english line"))
        self.assertTrue(verdict["is_real_song"])
        self.assertIsNone(verdict["song_title"])
        self.assertIsNone(verdict["about"])

    def test_listed_title_from_the_llm_is_trusted(self) -> None:
        sarvam = self.client(self.chat('{"verdict": "real", "song_title": "Shape of You"}'))
        self.assertEqual(run(sarvam.verify_real_song("a verse without its title"))["song_title"], "Shape of You")

    def test_title_words_may_be_in_any_order(self) -> None:
        self.assertTrue(title_was_sung("Take Me Home, Country Roads", "country roads take me home"))
        self.assertFalse(title_was_sung("ऐरणीच्या देवा तुला", "airanichya deva tula"))

    def test_song_card_is_translated_once_per_language(self) -> None:
        calls = []

        def handler(request):
            calls.append(json.loads(request.content))
            return httpx.Response(200, json={"translated_text": "अनुवाद"})

        sarvam = self.client(handler)
        self.assertEqual(run(sarvam.translate("Hello", "hi-IN")), "अनुवाद")
        run(sarvam.translate("Hello", "hi-IN"))
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["target_language_code"], "hi-IN")


class FakePhone:
    """A socket that takes this long to receive a message."""

    def __init__(self, seconds: float = 0, broken: bool = False) -> None:
        self.seconds, self.broken = seconds, broken
        self.got, self.closed = [], False

    async def send_json(self, payload) -> None:
        if self.broken:
            raise RuntimeError("gone")
        await asyncio.sleep(self.seconds)
        self.got.append(payload)

    async def close(self, code: int = 1000) -> None:
        self.closed = True


class TestBroadcast(unittest.TestCase):
    def test_a_slow_phone_does_not_delay_the_others(self) -> None:
        async def play():
            hub, slow, quick = main.ConnectionHub(), FakePhone(0.5), FakePhone()
            hub.rooms["ROOM1"] = [slow, quick]
            sending = asyncio.create_task(hub.broadcast("ROOM1", {"n": 1}))
            await asyncio.sleep(0.05)
            self.assertEqual((len(quick.got), len(slow.got)), (1, 0))
            await sending
            self.assertEqual(len(slow.got), 1)

        run(play())

    def test_stuck_and_broken_phones_are_dropped(self) -> None:
        async def play():
            hub, stuck, broken, quick = main.ConnectionHub(), FakePhone(60), FakePhone(broken=True), FakePhone()
            hub.rooms["ROOM1"] = [stuck, broken, quick]
            with mock.patch.object(main, "SEND_SECONDS", 0.05):
                await hub.broadcast("ROOM1", {"n": 1})
            await asyncio.sleep(0)
            self.assertEqual(hub.rooms["ROOM1"], [quick])
            self.assertTrue(stuck.closed and broken.closed)
            self.assertEqual(len(quick.got), 1)

        run(play())

    def test_a_slow_phone_does_not_stop_the_clock_in_other_rooms(self) -> None:
        async def play():
            rooms = {"SLOW1": mock.Mock(code="SLOW1"), "FAST1": mock.Mock(code="FAST1")}
            for room in rooms.values():
                room.current_player = None
            slow, quick = FakePhone(0.5), FakePhone()
            hub = main.ConnectionHub()
            hub.rooms = {"SLOW1": [slow], "FAST1": [quick]}
            fake = mock.Mock(rooms=rooms, expired=lambda room: True, pass_turn=lambda room, timed_out: {})
            real_sleep = asyncio.sleep
            with mock.patch.object(main, "hub", hub), mock.patch.object(main, "manager", fake), \
                    mock.patch.object(main.asyncio, "sleep", lambda s: real_sleep(s if s < 1 else 0.05)):
                clock = asyncio.create_task(main.turn_clock())
                await real_sleep(0.08)
                clock.cancel()
                self.assertTrue(quick.got)
                self.assertFalse(slow.got)
                await real_sleep(0.6)

        run(play())


class TestLimits(unittest.TestCase):
    def refused(self, check, *args):
        try:
            check(*args)
        except HTTPException as exc:
            self.assertEqual(exc.status_code, 429)
            return exc
        return None

    def test_a_few_quick_tries_then_a_steady_pace(self) -> None:
        limiter = RateLimiter(burst=4, per_seconds=20)
        with mock.patch.object(limits.time, "monotonic", return_value=100.0) as clock:
            self.assertEqual([bool(self.refused(limiter.check, "a")) for _ in range(5)], [False] * 4 + [True])
            self.assertEqual(self.refused(limiter.check, "a").headers["Retry-After"], "5")
            self.assertIsNone(self.refused(limiter.check, "b"))  # someone else isn't held up
            clock.return_value = 104.0
            self.assertIn("in 1s", self.refused(limiter.check, "a").detail)
            clock.return_value = 105.0  # being refused didn't push the wait back
            self.assertIsNone(self.refused(limiter.check, "a"))
            self.assertIsNotNone(self.refused(limiter.check, "a"))
            limiter.tidy()
            self.assertEqual(list(limiter.buckets), ["a"])  # b has all four back
            clock.return_value = 9999.0
            limiter.tidy()
            self.assertEqual(limiter.buckets, {})

    def test_the_daily_cap_starts_again_at_midnight_in_india(self) -> None:
        cap = DailyCap(2)
        midnight = 20000 * 86400 - 5.5 * 3600
        with mock.patch.object(limits.time, "time", return_value=midnight - 1) as clock:
            self.assertEqual([bool(self.refused(cap.check)) for _ in range(3)], [False, False, True])
            clock.return_value = midnight
            self.assertIsNone(self.refused(cap.check))
        no_cap = DailyCap(0)
        self.assertFalse(any(self.refused(no_cap.check) for _ in range(50)))

    def test_whose_address_is_trusted(self) -> None:
        def ip(host, on_render=False, **headers):
            request = mock.Mock(headers={k.replace("_", "-"): v for k, v in headers.items()}, client=mock.Mock(host=host))
            with mock.patch.dict("os.environ", {"RENDER": "true" if on_render else ""}):
                return visitor_ip(request)

        self.assertEqual(ip("10.0.0.1", True, cf_connecting_ip="8.8.8.8", x_forwarded_for="1.1.1.1"), "8.8.8.8")
        self.assertIsNone(ip("10.0.0.1", True, x_forwarded_for="1.1.1.1"))  # never lump everyone under the proxy
        self.assertEqual(ip("9.9.9.9", cf_connecting_ip="8.8.8.8"), "9.9.9.9")  # easy to fake anywhere else
        self.assertIsNone(ip("127.0.0.1"))
        self.assertEqual(ip("2606:4700:1:2::5"), ip("2606:4700:1:2:ffff::9"))
        self.assertNotEqual(ip("2606:4700:1:2::5"), ip("2606:4700:1:3::5"))


class TestApi(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.object(main.sarvam, "mock_mode", True)
        patcher.start()
        self.addCleanup(patcher.stop)
        delay = mock.patch.object(main, "AI_THINKING_SECONDS", 0)
        delay.start()
        self.addCleanup(delay.stop)
        ctx = TestClient(main.app)
        self.http = ctx.__enter__()
        self.addCleanup(ctx.__exit__, None, None, None)

    def create(self, waiting=False, **extra):
        res = self.http.post("/api/rooms", json={"host_name": "A", **extra}).json()
        if not waiting:
            main.manager.get_room(res["room"]["code"]).starts_at = 0.0  # the countdown is long over
        return res["room"]["code"], {"X-Player-Token": res["token"]}

    def test_tokens_are_private_and_required(self) -> None:
        code, headers = self.create()
        public = self.http.get(f"/api/rooms/{code}").text
        self.assertNotIn(headers["X-Player-Token"], public)
        body = {"translit_text": "rowdy baby"}
        self.assertEqual(self.http.post(f"/api/rooms/{code}/sing-text", json=body).status_code, 403)
        self.assertTrue(self.http.post(f"/api/rooms/{code}/sing-text", json=body, headers=headers).json()["accepted"])

    def test_solo_game_over_the_socket(self) -> None:
        code, headers = self.create(mode="solo", language_code="pa-IN")
        with self.http.websocket_connect(f"/ws/{code}") as ws:
            self.assertEqual(ws.receive_json()["type"], "room_update")
            self.http.post(f"/api/rooms/{code}/sing-text", json={"translit_text": "rowdy baby"}, headers=headers)
            turns = []
            while len(turns) < 2:
                msg = ws.receive_json()
                if msg["type"] == "turn_result":
                    turns.append(msg)
        self.assertEqual([t["player_name"] for t in turns], ["A", "Bulbul"])
        self.assertTrue(turns[1]["accepted"])

    def test_every_phone_is_told_when_someone_starts_singing(self) -> None:
        code, headers = self.create()
        friend = {"X-Player-Token": self.http.post(f"/api/rooms/{code}/join", json={"player_name": "B"}).json()["token"]}
        with self.http.websocket_connect(f"/ws/{code}") as phone:
            phone.receive_json()
            self.http.post(f"/api/rooms/{code}/recording", headers=friend)  # not their turn: nobody goes quiet
            self.http.post(f"/api/rooms/{code}/recording", headers=headers)  # even the opening song, which has no clock
            self.assertEqual(phone.receive_json()["type"], "singing")

    def test_only_the_host_starts_a_room_and_nobody_sings_before_that(self) -> None:
        code, host = self.create(waiting=True)
        friend = self.join(code)
        room = main.manager.get_room(code)

        def post(action, headers, **kw):
            return self.http.post(f"/api/rooms/{code}/{action}", headers=headers, **kw).status_code

        def all_refused():
            self.assertEqual(post("sing-text", host, json={"translit_text": "rowdy baby"}), 409)
            self.assertEqual(post("sing-audio", host, files={"audio": ("a.webm", b"x")}), 409)
            self.assertEqual([post("recording", host), post("hint", host, json={}), post("skip", host)], [409] * 3)

        all_refused()
        self.assertEqual(post("start", friend), 403)
        with self.http.websocket_connect(f"/ws/{code}") as phone:
            self.assertIsNone(phone.receive_json()["room"]["starts_in"])
            self.assertEqual(post("start", host), 200)
            self.assertAlmostEqual(phone.receive_json()["room"]["starts_in"], 3, delta=0.5)
        all_refused()  # still counting down
        began = room.starts_at
        self.assertEqual(post("start", host), 200)
        self.assertEqual(room.starts_at, began)  # a second tap doesn't begin it again
        room.starts_at = 0.0
        self.assertEqual(self.http.get(f"/api/rooms/{code}").json()["room"]["starts_in"], 0)
        self.assertEqual(post("sing-text", host, json={"translit_text": "rowdy baby"}), 200)

    def test_the_next_player_can_start_if_the_host_leaves(self) -> None:
        code, host = self.create(waiting=True)
        friend = self.join(code)
        self.http.post(f"/api/rooms/{code}/leave", headers=host)
        self.assertEqual(self.http.post(f"/api/rooms/{code}/start", headers=friend).status_code, 200)

    def test_solo_has_nobody_to_wait_for(self) -> None:
        code, _ = self.create(waiting=True, mode="solo")
        self.assertEqual(self.http.get(f"/api/rooms/{code}").json()["room"]["starts_in"], 0)

    def test_unknown_level_is_refused(self) -> None:
        res = self.http.post("/api/rooms", json={"host_name": "A", "mode": "solo", "level": "brutal"})
        self.assertEqual(res.status_code, 422)

    def test_nobody_can_join_a_solo_game(self) -> None:
        code, _ = self.create(mode="solo")
        self.assertEqual(self.http.post(f"/api/rooms/{code}/join", json={"player_name": "B"}).status_code, 409)

    def test_the_page_answers_link_previews(self) -> None:
        self.assertNotEqual(self.http.head("/").status_code, 405)
        self.assertEqual(self.http.head("/api/nothing").status_code, 404)

    def test_browsers_check_for_a_new_page_after_an_update(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            site = Path(folder).resolve()
            (site / "index.html").write_text("<p>game</p>")
            (site / "icon.png").write_bytes(b"x")
            with mock.patch.object(main, "FRONTEND_DIST", site):
                for path in ("/", "/index.html", "/any/link"):
                    self.assertEqual(self.http.get(path).headers.get("cache-control"), "no-cache", path)
                self.assertNotIn("cache-control", self.http.get("/icon.png").headers)

    def test_files_outside_the_site_are_not_served(self) -> None:
        for path in ("..%2f..%2fREADME.md", "..%2f..%2fbackend%2frequirements.txt", "%2fetc%2fpasswd"):
            res = self.http.get(f"/{path}")
            self.assertNotIn("How Every Turn Works", res.text)
            self.assertNotIn("uvicorn[standard]", res.text)
            self.assertNotIn("root:", res.text)

    def test_the_letter_in_play_decides_what_saaras_listens_for(self) -> None:
        code, headers = self.create()
        main.manager.get_room(code).target_sound = "K"
        heard = mock.AsyncMock(return_value={"transcript": "", "language_code": "hi-IN"})
        with mock.patch.object(main.sarvam, "transcribe_audio", heard):
            self.http.post(f"/api/rooms/{code}/sing-audio", files={"audio": ("a.webm", b"x")}, headers=headers)
        self.assertEqual(heard.call_args.kwargs["keyterms"], main.manager.bank.titles_for("K"))

    def sing(self, code, headers, transcript, seconds="4", kind="audio/webm;codecs=opus", audio=b"la la"):
        heard = mock.AsyncMock(return_value={"transcript": transcript, "language_code": "hi-IN"})
        with mock.patch.object(main.sarvam, "transcribe_audio", heard), mock.patch.object(
            main.hub, "broadcast", mock.AsyncMock()
        ) as sent:
            res = self.http.post(
                f"/api/rooms/{code}/sing-audio", files={"audio": ("a", audio, kind)}, data={"seconds": seconds},
                headers=headers,
            ).json()
        turns = [c.args[1] for c in sent.await_args_list if c.args[1]["type"] == "turn_result"]
        return res, turns[-1]

    def join(self, code):
        return {"X-Player-Token": self.http.post(f"/api/rooms/{code}/join", json={"player_name": "B"}).json()["token"]}

    def test_friends_hear_the_singing_and_the_next_player_gets_time_to_listen(self) -> None:
        code, headers = self.create()
        friend = self.join(code)
        res, turn = self.sing(code, headers, "rowdy baby", seconds="12")
        self.assertTrue(res["accepted"])
        self.assertNotIn("replay", res)  # the singer's own upload isn't sent back to them
        self.assertEqual(turn["replay"], {"audio_base64": "bGEgbGE=", "type": "audio/webm", "seconds": 12.0})
        self.assertAlmostEqual(turn["room"]["seconds_left"], 60 + 12, delta=1)
        # A line that is buzzed out is heard too.
        res, turn = self.sing(code, friend, "zindagi")
        self.assertEqual(res["gate_failed"], "sound_match")
        self.assertEqual(turn["replay"]["seconds"], 4)
        self.assertLessEqual(turn["room"]["seconds_left"], 72)

    def test_when_there_is_no_replay(self) -> None:
        for mode in ("solo", "group"):  # solo, and a room nobody has joined yet
            code, headers = self.create(mode=mode)
            self.assertIsNone(self.sing(code, headers, "rowdy baby")[1]["replay"])
        for bad in ({"transcript": ""}, {"seconds": "0"}, {"seconds": "nan"}, {"seconds": "inf"}, {"kind": "text/html"}):
            code, headers = self.create()
            self.join(code)
            self.assertIsNone(self.sing(code, headers, **{"transcript": "rowdy baby", **bad})[1]["replay"], bad)
        code, headers = self.create()
        self.join(code)
        self.assertEqual(self.sing(code, headers, "rowdy baby", seconds="9999")[1]["replay"]["seconds"], 30)

    def test_sending_song_after_song_is_stopped_before_it_costs_anything(self) -> None:
        code, host = self.create()
        friend = self.join(code)
        room = main.manager.get_room(code)
        room.target_sound, room.turn_deadline = "Z", time.time() + 30
        url = f"/api/rooms/{code}/sing-audio"
        clip = {"audio": ("a.webm", b"x")}
        heard = mock.AsyncMock(return_value={"transcript": "rowdy baby", "language_code": "hi-IN"})
        with mock.patch.object(main.sarvam, "transcribe_audio", heard):
            for _ in range(6):  # out of turn, so none of the friend's tries are used
                self.assertEqual(self.http.post(url, files=clip, headers=friend).status_code, 200)
            for _ in range(4):
                self.assertEqual(self.http.post(url, files=clip, headers=host).json()["gate_failed"], "sound_match")
            self.http.post(f"/api/rooms/{code}/recording", headers=host)
            self.assertIsNotNone(room.seconds_kept)
            res = self.http.post(url, files=clip, headers=host)
        self.assertEqual((res.status_code, heard.await_count), (429, 4))
        self.assertIn("Too fast", res.json()["detail"])
        self.assertIsNone(room.seconds_kept)  # the clock runs again
        self.assertFalse(room.busy)
        typed = self.http.post(f"/api/rooms/{code}/sing-text", json={"translit_text": "zindagi"}, headers=host)
        self.assertEqual(typed.status_code, 429)  # typing shares the same tries
        self.http.post(f"/api/rooms/{code}/skip", headers=host)  # passing the mic still works
        self.assertTrue(self.sing(code, friend, "zindagi")[0]["accepted"])

    def test_network_and_daily_limits_reach_the_routes(self) -> None:
        body = {"translit_text": "rowdy baby"}
        with mock.patch.object(main, "visitor_ip", return_value="8.8.8.8"):
            with mock.patch.object(main, "network_rooms", RateLimiter(1, 60)):
                code, headers = self.create()
                self.assertEqual(self.http.post("/api/rooms", json={"host_name": "A"}).status_code, 429)
            with mock.patch.object(main, "network_songs", RateLimiter(1, 60)):
                main.network_songs.check("8.8.8.8")
                self.assertEqual(self.http.post(f"/api/rooms/{code}/sing-text", json=body, headers=headers).status_code, 429)
        with mock.patch.object(main, "songs_today", DailyCap(1)):
            main.songs_today.check()
            res = self.http.post(f"/api/rooms/{code}/sing-text", json=body, headers=headers)
        self.assertEqual(res.status_code, 429)
        self.assertIn("tomorrow", res.json()["detail"])

    def test_two_uploads_at_once_are_checked_once(self) -> None:
        code, headers = self.create()
        room = main.manager.get_room(code)
        player = room.players[0]
        heard = mock.AsyncMock(return_value={"transcript": "", "language_code": "hi-IN"})

        async def slow_read(_):
            await asyncio.sleep(0.01)  # as a big file does
            return b"x"

        async def both():
            clips = [mock.Mock(read=slow_read, content_type="audio/webm", filename="a") for _ in range(2)]
            request = mock.Mock(headers={}, client=None)
            return await asyncio.gather(
                *(main.sing_audio(code, request, "unknown", 1.0, clip, player.token) for clip in clips)
            )

        with mock.patch.object(main.sarvam, "transcribe_audio", heard):
            run(both())
        self.assertEqual(heard.await_count, 1)

    def test_reactions_reach_the_room(self) -> None:
        code, headers = self.create()
        url = f"/api/rooms/{code}/react"
        with mock.patch.object(main.hub, "broadcast", mock.AsyncMock()) as sent:
            self.assertEqual(self.http.post(url, json={"emoji": "🔥"}).status_code, 403)
            self.assertEqual(self.http.post(url, json={"emoji": "rude words"}, headers=headers).status_code, 422)
            for _ in range(2):  # the second comes too soon to count
                self.assertEqual(self.http.post(url, json={"emoji": "🔥"}, headers=headers).status_code, 200)
        sent.assert_awaited_once_with(code, {"type": "reaction", "emoji": "🔥", "name": "A"})

    def test_guessing_over_the_api(self) -> None:
        code, headers = self.create()
        friend = self.join(code)
        main.manager.get_room(code).target_sound = "R"
        url = f"/api/rooms/{code}/guess"
        self.assertEqual(self.http.post(url, json={"song": "rowdy baby"}).status_code, 403)
        with self.http.websocket_connect(f"/ws/{code}") as phone:
            phone.receive_json()
            self.assertEqual(self.http.post(url, json={"song": "rowdy baby"}, headers=friend).json()["guess"], "Rowdy Baby")
            self.assertEqual(len(phone.receive_json()["room"]["guessed"]), 1)
        # A refreshed page gets its own guess back, and nobody else's
        self.assertEqual(self.http.get(f"/api/rooms/{code}", headers=friend).json()["guess"], "Rowdy Baby")
        self.assertIsNone(self.http.get(f"/api/rooms/{code}", headers=headers).json()["guess"])
        self.assertTrue(self.sing(code, headers, "rowdy baby")[1]["guesses"][0]["right"])

    def test_failed_transcription_is_a_friendly_message(self) -> None:
        code, headers = self.create()
        main.manager.get_room(code).turn_deadline = time.time() + 30
        self.http.post(f"/api/rooms/{code}/recording", headers=headers)
        with mock.patch.object(main.sarvam, "transcribe_audio", side_effect=httpx.ConnectError("down")):
            res = self.http.post(f"/api/rooms/{code}/sing-audio", files={"audio": ("a.webm", b"x")}, headers=headers)
        self.assertEqual(res.status_code, 200)
        self.assertIn("Try again", res.json()["message"])
        self.assertFalse(main.manager.get_room(code).busy)
        self.assertFalse(res.json()["room"]["singing"])


if __name__ == "__main__":
    unittest.main()
