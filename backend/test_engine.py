"""Unit tests for deterministic cross-lingual sound matching & duplicate checks."""
from __future__ import annotations

import asyncio
import unittest

from backend.dedup import find_duplicate_song
from backend.game import GameManager
from backend.phonetics import get_first_sound, get_last_sound, sounds_match
from backend.sarvam_client import SarvamClient


class TestPhonetics(unittest.TestCase):
    def test_punjabi_to_bengali_n_match(self) -> None:
        # Person A sings Punjabi ending in "na" -> sound N
        last_sound, last_word = get_last_sound("tenu yaad rakhna")
        self.assertEqual(last_word, "rakhna")
        self.assertEqual(last_sound, "N")

        # Person B sings Bengali starting with "nodi" -> sound N (CORRECT)
        first_sound_ok, _ = get_first_sound("nodi bhora dheu")
        self.assertEqual(first_sound_ok, "N")
        self.assertTrue(sounds_match(last_sound, first_sound_ok))

        # Person B sings Bengali starting with "tumi" -> sound T (WRONG)
        first_sound_bad, _ = get_first_sound("tumi jake bhalobasho")
        self.assertEqual(first_sound_bad, "T")
        self.assertFalse(sounds_match(last_sound, first_sound_bad))

    def test_held_vowels_stripped(self) -> None:
        sound, _ = get_last_sound("dil de diyaaaa naaaa")
        self.assertEqual(sound, "N")

    def test_digraphs_and_aliases(self) -> None:
        self.assertEqual(get_first_sound("khuda jaane")[0], "KH")
        self.assertEqual(get_last_sound("dekha ek khwaab")[0], "B")
        self.assertTrue(sounds_match("V", "W"))
        self.assertTrue(sounds_match("SH", "S"))
        self.assertTrue(sounds_match("PH", "F"))


class TestDedup(unittest.TestCase):
    def test_catches_exact_and_fuzzy_repeats(self) -> None:
        played = [
            {
                "player_name": "Aman",
                "translit_text": "nodi bhora dheu",
                "song_title": "Nodi Bhora Dheu",
            }
        ]
        is_dup, _, _ = find_duplicate_song("nodi bhora dheu", played)
        self.assertTrue(is_dup)

        is_dup_fuzzy, _, _ = find_duplicate_song("nodi bhore dheu", played)
        self.assertTrue(is_dup_fuzzy)

        is_dup_title, _, _ = find_duplicate_song("some other line", played, candidate_title="Nodi Bhora Dheu")
        self.assertTrue(is_dup_title)

        is_new, _, _ = find_duplicate_song("tumi jake bhalobasho", played)
        self.assertFalse(is_new)

    def test_merged_single_word_title_match(self) -> None:
        from backend.songbank import SongBank
        bank = SongBank()
        matched = bank.identify("Mundeva.")
        self.assertIsNotNone(matched)
        self.assertEqual(matched.title, "Munbe Vaa")


class TestGameLoop(unittest.TestCase):
    def test_full_cross_lingual_round(self) -> None:
        sarvam = SarvamClient()
        sarvam.mock_mode = True
        gm = GameManager(sarvam)

        room, p1 = gm.create_room("Harpreet", "pa-IN")
        _, p2 = gm.join_room(room.code, "Rina", "bn-IN")

        # Turn 1: Harpreet sings Punjabi ending in "na" -> sets target N
        r1 = asyncio.run(gm.process_turn(room, p1, "mundian to bach ke rakhna", "pa-IN"))
        self.assertTrue(r1["accepted"])
        self.assertEqual(room.target_sound, "N")
        self.assertEqual(room.current_player.id, p2.id)

        # Turn 2 (wrong): Rina tries Bengali starting with "tumi" -> T != N
        r2_bad = asyncio.run(gm.process_turn(room, p2, "tumi jake bhalobasho", "bn-IN"))
        self.assertFalse(r2_bad["accepted"])
        self.assertEqual(r2_bad["gate_failed"], "sound_match")

        # Turn 2 (right): Rina sings Bengali starting with "nodi" -> N == N, ends in "naan" -> N
        r2_ok = asyncio.run(gm.process_turn(room, p2, "nodi bhora naan", "bn-IN"))
        self.assertTrue(r2_ok["accepted"])

        # Turn 3 (duplicate): Harpreet repeats "nodi bhora naan" (matches N, blocked as duplicate!)
        r3_dup = asyncio.run(gm.process_turn(room, p1, "nodi bhora naan", "bn-IN"))
        self.assertFalse(r3_dup["accepted"])
        self.assertEqual(r3_dup["gate_failed"], "duplicate")


if __name__ == "__main__":
    unittest.main()
