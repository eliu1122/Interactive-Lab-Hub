import unittest
from unittest.mock import patch

from link import Link


class MusicLinkTest(unittest.TestCase):
    def setUp(self):
        with patch("link.mqtt.Client"):
            self.link = Link(dict(house="hc2343", username="test", password="test", secret="test"))
        self.link._connected = True

    def test_offline_peer_allows_local_toggle_without_broadcast(self):
        with patch.object(self.link, "_publish_music") as publish:
            self.assertTrue(self.link.set_music(100))
            self.assertEqual(self.link.music_start, 100)
            self.assertTrue(self.link.set_music(0))
            self.assertEqual(self.link.music_start, 0)
            publish.assert_not_called()

    def test_peer_closure_cancels_local_track_even_after_reopening(self):
        self.link.set_music(100)
        self.assertEqual(self.link.music_start, 100)
        from link import ROOT
        from types import SimpleNamespace
        topic = f"{ROOT}/{self.link.friend}/curtain"
        for data in (b"closed 0", b"open 200"):
            msg = SimpleNamespace(topic=topic, payload=self.link._seal(topic, data))
            self.link._on_message(None, None, msg)
            self.assertEqual(self.link.music_start, 0)
            if data.startswith(b"closed"):
                self.assertFalse(self.link.set_music(150))
