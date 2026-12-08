import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from wake import NEAR_WAKE_RE, WAKE, say_as, written_as  # noqa: E402


class WakeTest(unittest.TestCase):
    def test_spellings_wake_it(self):
        for name in ("Morphious", "Morpheus", "Morphius", "Morfeus", "Morfious", "Morpheous", "more fious",
                     "Morphus"):
            with self.subTest(name=name):
                m = WAKE.search(f"Hey {name}, open Notepad.")
                self.assertIsNotNone(m)
                self.assertEqual(f"Hey {name}, open Notepad."[m.end():], "open Notepad.")

    def test_other_speech_does_not(self):
        for text in ("Hey Claude, open Notepad", "hey more of this", "hey Morgan", "the film had Morpheus in it",
                     "hey Murphy", "hey, morning"):
            with self.subTest(text=text):
                self.assertIsNone(WAKE.search(text))

    def test_misheard_hey(self):
        self.assertIsNotNone(NEAR_WAKE_RE.match("Tick Morpheus."))

    def test_heard_name_is_written_as_morphious(self):
        self.assertEqual(written_as("Hey Morpheus, open Notepad"), "Hey Morphious, open Notepad")
        self.assertEqual(written_as("hey more fious stop"), "hey Morphious stop")
        self.assertEqual(written_as("it morphs into a car"), "it morphs into a car")

    def test_nickname_wakes_it(self):
        for text in ("Hey Morph, open Notepad", "hey morf what time is it", "Hey, Morph.", "Hey Mor."):
            self.assertIsNotNone(WAKE.search(text), text)
        self.assertEqual(WAKE.sub("", "Hey Morph, open Notepad"), "open Notepad")
        self.assertEqual(written_as("Hey Morph, stop"), "Hey Morph, stop")
        self.assertIsNone(WAKE.search("hey more of this"))

    def test_name_is_said_as_morpheus(self):
        self.assertEqual(say_as("I am Morphious."), "I am Morpheus.")


if __name__ == "__main__":
    unittest.main()
