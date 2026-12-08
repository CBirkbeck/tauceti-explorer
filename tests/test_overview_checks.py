import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from overview_checks import light  # noqa: E402


class Light(unittest.TestCase):
    """The browser suite's test that the overview stays light (tests/validate_browser.py, check_overview)."""
    # The desktop overview of the atlas built from the Progress page of 2026-12-08: 1,439 roadmaps, 1,432 of them in view,
    # each drawn as a point, and 19 names (the categories' and Mathlib's).
    VISIBLE = {"galaxies": 48, "constellations": 1432, "resolved": 0, "stars": 0, "planets": 0, "artefacts": 0, "labels": 19}
    DRAWN = {"points": 1432, "groups": 1432, "labels": 19, "deep": 0}

    def test_an_overview_of_any_size_is_light_when_it_draws_a_point_per_roadmap_and_its_names(self):
        self.assertTrue(light(self.VISIBLE, 1451, self.DRAWN))
        # The budget it replaces held 600 groups, fewer than the roadmaps in view: every run from 2026-11-07 failed it.
        self.assertGreater(1451, 600)
        small = {**self.VISIBLE, "constellations": 212}
        self.assertTrue(light(small, 230, {**self.DRAWN, "points": 212, "groups": 212, "labels": 18}))

    def test_it_is_not_light_once_anything_below_a_roadmap_is_drawn(self):
        cases = {
            "a roadmap resolved into its layers": ({**self.VISIBLE, "resolved": 1}, 1451, self.DRAWN),
            "layers drawn": ({**self.VISIBLE, "stars": 9376}, 1451 + 9376, self.DRAWN),
            "planets drawn": ({**self.VISIBLE, "planets": 3}, 1454, self.DRAWN),
            "a roadmap drawn as more than a point": (self.VISIBLE, 1452, {**self.DRAWN, "groups": 1433}),
            "a group the account leaves out": (self.VISIBLE, 1452, self.DRAWN),
            "a layer's name shown": (self.VISIBLE, 1452, {**self.DRAWN, "labels": 20, "deep": 1}),
            "roadmaps out of view drawn": (self.VISIBLE, 1458, {**self.DRAWN, "points": 1439, "groups": 1439}),
        }
        for case, (visible, rendered, drawn) in cases.items():
            with self.subTest(case):
                self.assertFalse(light(visible, rendered, drawn))


if __name__ == "__main__":
    unittest.main()
