"""python -m unittest test_logic      (runs on a laptop, no hardware)

AI Disclaimer: written with help from AI (Claude Code).
"""
import unittest

from PIL import Image

import logic


class PresenceTest(unittest.TestCase):
    def test_a_glimpse_does_not_count(self):
        p = logic.Presence()
        self.assertFalse(p.update(True, 0.0))
        self.assertFalse(p.update(False, 0.5))
        self.assertFalse(p.update(True, 1.2))

    def test_sitting_then_leaving(self):
        p = logic.Presence()
        p.update(True, 0.0)
        self.assertTrue(p.update(True, 1.0))
        self.assertEqual(p.sitting_since, 1.0)
        self.assertTrue(p.update(False, 2.0))      # leaned out of frame
        self.assertTrue(p.update(True, 2.5))
        self.assertTrue(p.update(False, 5.4))
        self.assertFalse(p.update(False, 5.5))
        self.assertIsNone(p.sitting_since)
        p.update(True, 12.0)
        self.assertTrue(p.update(True, 13.0))
        self.assertEqual(p.sitting_since, 13.0)


class BigScreenTest(unittest.TestCase):
    def test_on_only_while_sitting(self):
        s = logic.BigScreen()
        self.assertEqual(s.update(False, 0), "off")
        self.assertEqual(s.update(True, 1), "window")
        self.assertEqual(s.update(False, 2), "off")

    def test_photo_waits_until_i_sit_then_goes_away(self):
        s = logic.BigScreen()
        s.receive("photo")
        self.assertEqual(s.update(False, 0), "off")
        self.assertEqual(s.update(True, 100), "photo")
        self.assertEqual(s.update(True, 109.9), "photo")
        self.assertEqual(s.update(True, 110), "window")

    def test_a_second_photo_gets_its_own_ten_seconds(self):
        s = logic.BigScreen()
        s.receive("one")
        s.update(True, 0)
        s.receive("two")
        self.assertEqual(s.update(True, 9), "photo")
        self.assertEqual(s.update(True, 18), "photo")
        self.assertEqual(s.update(True, 19), "window")


class PhotoTest(unittest.TestCase):
    def test_round_trip(self):
        for size in ((640, 480), (480, 640), (1920, 1080), (241, 135), (50, 50)):
            data = logic.to_jpeg(Image.new("RGB", size, (200, 10, 10)))
            self.assertLess(len(data), 100_000)
            self.assertEqual(logic.from_jpeg(data).size, logic.SCREEN)

    def test_garbage_is_ignored(self):
        self.assertIsNone(logic.from_jpeg(b"not a photo"))
        good = logic.to_jpeg(Image.new("RGB", (640, 480)))
        self.assertIsNone(logic.from_jpeg(good[: len(good) // 2]))


class PulseTest(unittest.TestCase):
    def test_breathes(self):
        self.assertEqual(logic.pulse_level(0), 0)
        self.assertEqual(logic.pulse_level(logic.PULSE_SECONDS / 2), 255)
        levels = [logic.pulse_level(t / 100) for t in range(1000)]
        self.assertTrue(all(0 <= v <= 255 for v in levels))


if __name__ == "__main__":
    unittest.main()
