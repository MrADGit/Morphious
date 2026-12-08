import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from placement import DEFAULTS, read, rect  # noqa: E402

AREAS = {1: (0, 0, 1920, 1040), 2: (1920, 0, 3840, 1040)}


class PlacementTest(unittest.TestCase):
    def test_full_and_halves_of_screen_2(self):
        self.assertEqual(rect(AREAS, 2, "full"), (1920, 0, 1920, 1040, True))
        self.assertEqual(rect(AREAS, 2, "left"), (1920, 0, 960, 1040, False))
        self.assertEqual(rect(AREAS, 2, "right"), (2880, 0, 960, 1040, False))

    def test_missing_screen_leaves_window_alone(self):
        self.assertIsNone(rect(AREAS, 3, "full"))
        self.assertIsNone(rect(AREAS, 0, "full"))

    def test_missing_settings_use_defaults(self):
        self.assertEqual(read(Path("does-not-exist.json")), DEFAULTS)


if __name__ == "__main__":
    unittest.main()
