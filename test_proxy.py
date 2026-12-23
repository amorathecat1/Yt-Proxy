"""Offline regression checks. No credentials, Docker or media downloads needed."""

import unittest
from unittest.mock import patch

import visual
import ytproxy as proxy


class Playback(unittest.TestCase):
    def setUp(self):
        self.tracks = [
            dict(
                width=width,
                height=height,
                fps=fps,
                protocol="m3u8_native",
                url="https://example.googlevideo.com/video",
                vcodec="avc1.640020",
                acodec="none",
                format_id=str(height),
            )
            for width, height, fps in [
                (1920, 1080, 60),
                (1280, 720, 60),
                (854, 480, 30),
                (640, 360, 30),
            ]
        ]
        self.tracks.append(
            dict(
                url="https://example.googlevideo.com/audio",
                protocol="m3u8_native",
                vcodec="none",
                acodec="mp4a.40.2",
                format_id="234",
            )
        )

    def test_limits(self):
        for choice, (height, rate) in proxy.CAPS.items():
            with self.subTest(choice=choice):
                videos, audio = proxy.candidates(self.tracks, choice)
                self.assertEqual(videos[0]["height"], height)
                self.assertLessEqual(videos[0]["fps"], rate)
                self.assertEqual(audio[0]["format_id"], "234")

    def test_compatible_fallback(self):
        videos, _ = proxy.candidates(self.tracks[1:], "1080p60")
        self.assertEqual(videos[0]["height"], 720)

    def test_native_page(self):
        with patch.object(
            proxy, "lookup_formats", return_value=(self.tracks, True)
        ), patch.object(proxy, "track", return_value={}), patch.object(
            proxy, "stop_stream"
        ), patch.dict(
            proxy.sessions, clear=True
        ):
            body, error, _ = proxy.direct_page("abcdefghijk", "1080p60", False, [])
            self.assertIsNone(error)
            self.assertIn("Native HLS", body)
            self.assertIn("Server total", body)
            self.assertIn("q=720p60", body)
            self.assertIn("videoWidth", body)

    def test_manual_refresh(self):
        with patch.object(visual, "data", return_value={}), patch.object(
            visual, "refresh_status", return_value={}
        ):
            for route in ("/", "/library", "/subs"):
                page = visual.shelf(route, {})
                self.assertEqual(page.count('id="refresh"'), 1)
                self.assertNotIn("/tests", page)


if __name__ == "__main__":
    unittest.main()
