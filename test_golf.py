"""
test_golf.py  —  Unit tests for the golf game.

Run with:  python -m pytest test_golf.py -v
       or: python -m unittest test_golf -v
"""

import json
import os
import random
import unittest

from golf import (
    Club, Course, Game, Hole, Player, ScoreManager, make_default_course,
)


# ── TestClub ──────────────────────────────────────────────────────────────────

class TestClub(unittest.TestCase):

    def setUp(self):
        self.driver = Club("Driver", 180, 260, 0.60)
        self.putter = Club("Putter",   1,  20, 0.97)

    def test_hit_returns_positive_int(self):
        for power in range(1, 11):
            result = self.driver.hit(power)
            self.assertIsInstance(result, int)
            self.assertGreater(result, 0)

    def test_hit_result_within_reasonable_bounds(self):
        # With accuracy 0.60, noise ≤ 8 m; result should never exceed max+10
        for _ in range(50):
            dist = self.driver.hit(10)
            self.assertLessEqual(dist, self.driver.max_dist + 10)

    def test_hit_higher_power_gives_higher_distance(self):
        # With the same random seed, base distance is the only variable
        random.seed(7)
        low = self.driver.hit(1)
        random.seed(7)
        high = self.driver.hit(10)
        self.assertGreater(high, low)

    def test_hit_invalid_power_raises(self):
        with self.assertRaises(ValueError):
            self.driver.hit(0)
        with self.assertRaises(ValueError):
            self.driver.hit(11)

    def test_putter_always_positive(self):
        for _ in range(20):
            self.assertGreater(self.putter.hit(5), 0)

    def test_str_contains_name_and_range(self):
        s = str(self.driver)
        self.assertIn("Driver", s)
        self.assertIn("180", s)
        self.assertIn("260", s)


# ── TestHole ──────────────────────────────────────────────────────────────────

class TestHole(unittest.TestCase):

    def test_has_obstacles_true(self):
        h = Hole(1, 4, 320, ["bunker"])
        self.assertTrue(h.has_obstacles())

    def test_has_obstacles_false(self):
        h = Hole(2, 3, 150, [])
        self.assertFalse(h.has_obstacles())

    def test_default_no_obstacles(self):
        h = Hole(3, 5, 480)
        self.assertEqual(h.obstacles, [])
        self.assertFalse(h.has_obstacles())

    def test_str_contains_key_info(self):
        h = Hole(4, 4, 380, ["bunker"])
        s = str(h)
        self.assertIn("4", s)    # hole number
        self.assertIn("380", s)  # distance
        self.assertIn("bunker", s)


# ── TestCourse ────────────────────────────────────────────────────────────────

class TestCourse(unittest.TestCase):

    def setUp(self):
        self.course = make_default_course()

    def test_total_par(self):
        # pars: 4+3+5+4+3+4+5+3+4 = 35
        self.assertEqual(self.course.total_par, 35)

    def test_num_holes(self):
        self.assertEqual(len(self.course), 9)

    def test_indexing_first_hole(self):
        self.assertEqual(self.course[0].number, 1)

    def test_indexing_last_hole(self):
        self.assertEqual(self.course[8].number, 9)

    def test_iteration(self):
        numbers = [h.number for h in self.course]
        self.assertEqual(numbers, list(range(1, 10)))


# ── TestPlayer ────────────────────────────────────────────────────────────────

class TestPlayer(unittest.TestCase):

    def setUp(self):
        self.player = Player("Alice")
        self.course = make_default_course()

    def test_record_and_total(self):
        self.player.record_hole(4)
        self.player.record_hole(3)
        self.assertEqual(self.player.total_strokes, 7)
        self.assertEqual(self.player.holes_played(), 2)

    def test_record_invalid_strokes(self):
        with self.assertRaises(ValueError):
            self.player.record_hole(0)
        with self.assertRaises(ValueError):
            self.player.record_hole(-1)

    def test_score_vs_par_even(self):
        # Hole 1 par=4, Hole 2 par=3 → played par = 7
        self.player.record_hole(4)
        self.player.record_hole(3)
        self.assertEqual(self.player.score_vs_par(self.course), 0)

    def test_score_vs_par_over(self):
        self.player.record_hole(5)   # +1 on par-4
        self.player.record_hole(4)   # +1 on par-3
        self.assertEqual(self.player.score_vs_par(self.course), 2)

    def test_hole_label_eagle(self):
        self.player.record_hole(2)   # Hole 1 par 4 → Eagle (-2)
        self.assertIn("Eagle", self.player.hole_label(0, self.course))

    def test_hole_label_birdie(self):
        self.player.record_hole(3)   # Hole 1 par 4 → Birdie (-1)
        self.assertIn("Birdie", self.player.hole_label(0, self.course))

    def test_hole_label_par(self):
        self.player.record_hole(4)   # Hole 1 par 4 → Par (0)
        self.assertEqual(self.player.hole_label(0, self.course), "Par")

    def test_hole_label_bogey(self):
        self.player.record_hole(5)   # Hole 1 par 4 → Bogey (+1)
        self.assertIn("Bogey", self.player.hole_label(0, self.course))

    def test_hole_label_double_bogey(self):
        self.player.record_hole(6)   # Hole 1 par 4 → Double Bogey (+2)
        self.assertIn("Double Bogey", self.player.hole_label(0, self.course))

    def test_hole_label_not_played(self):
        result = self.player.hole_label(0, self.course)
        self.assertEqual(result, "Not played")

    def test_reset_clears_scores(self):
        self.player.record_hole(4)
        self.player.record_hole(3)
        self.player.reset()
        self.assertEqual(self.player.total_strokes, 0)
        self.assertEqual(len(self.player.scores), 0)

    def test_str_contains_name(self):
        self.assertIn("Alice", str(self.player))


# ── TestScoreManager ──────────────────────────────────────────────────────────

class TestScoreManager(unittest.TestCase):
    """Uses a temporary file that is deleted after every test."""

    TEST_FILE = "test_scores_tmp.json"

    def setUp(self):
        self.sm = ScoreManager(self.TEST_FILE)
        self.course = make_default_course()
        self.player = Player("Bob")
        for hole in self.course:
            self.player.record_hole(hole.par)   # play exactly at par

    def tearDown(self):
        if os.path.exists(self.TEST_FILE):
            os.remove(self.TEST_FILE)

    def test_load_missing_file_returns_empty(self):
        self.assertEqual(self.sm.load_all(), [])

    def test_save_creates_file(self):
        self.sm.save_score(self.player, self.course)
        self.assertTrue(os.path.exists(self.TEST_FILE))

    def test_save_and_load_roundtrip(self):
        self.sm.save_score(self.player, self.course)
        records = self.sm.load_all()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["player"], "Bob")
        self.assertEqual(records[0]["vs_par"], 0)

    def test_multiple_saves_accumulate(self):
        self.sm.save_score(self.player, self.course)
        p2 = Player("Carol")
        for hole in self.course:
            p2.record_hole(hole.par + 1)   # one bogey per hole
        self.sm.save_score(p2, self.course)
        self.assertEqual(len(self.sm.load_all()), 2)

    def test_best_scores_sorted_by_vs_par(self):
        # Bob is even par; Carol is +9
        self.sm.save_score(self.player, self.course)
        carol = Player("Carol")
        for hole in self.course:
            carol.record_hole(hole.par + 1)
        self.sm.save_score(carol, self.course)
        best = self.sm.get_best_scores(self.course.name)
        self.assertEqual(best[0]["player"], "Bob")
        self.assertEqual(best[1]["player"], "Carol")

    def test_get_best_scores_filters_by_course(self):
        self.sm.save_score(self.player, self.course)
        # Save a score for a different course
        other_course = Course("Other Club", self.course.holes[:3])
        p2 = Player("Dave")
        for h in other_course:
            p2.record_hole(h.par)
        self.sm.save_score(p2, other_course)
        best = self.sm.get_best_scores(self.course.name)
        self.assertEqual(len(best), 1)
        self.assertEqual(best[0]["player"], "Bob")

    def test_corrupted_file_returns_empty(self):
        with open(self.TEST_FILE, "w") as f:
            f.write("not valid json }{")
        self.assertEqual(self.sm.load_all(), [])

    def test_show_leaderboard_no_crash(self):
        self.sm.save_score(self.player, self.course)
        # Should print without raising any exception
        try:
            self.sm.show_leaderboard(self.course.name)
        except Exception as e:
            self.fail(f"show_leaderboard raised {e}")


# ── TestGameHelpers ───────────────────────────────────────────────────────────

class TestGameHelpers(unittest.TestCase):
    """Tests for pure helper methods on Game that don't need user input."""

    def setUp(self):
        self.course = make_default_course()
        self.player = Player("Test")
        self.game   = Game(self.player, self.course)

    def test_result_label_eagle(self):
        label = Game._result_label(2, 4)   # par 4, 2 strokes → Eagle
        self.assertIn("EAGLE", label)

    def test_result_label_birdie(self):
        label = Game._result_label(3, 4)
        self.assertIn("Birdie", label)

    def test_result_label_par(self):
        label = Game._result_label(4, 4)
        self.assertIn("Par", label)

    def test_result_label_bogey(self):
        label = Game._result_label(5, 4)
        self.assertIn("Bogey", label)

    def test_result_label_triple_bogey_plus(self):
        label = Game._result_label(9, 4)   # +5
        self.assertIn("+5", label)

    def test_result_label_albatross(self):
        label = Game._result_label(2, 5)   # par 5, 2 strokes → Albatross
        self.assertIn("ALBATROSS", label)


if __name__ == "__main__":
    unittest.main(verbosity=2)
