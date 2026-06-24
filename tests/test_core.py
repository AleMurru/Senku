import unittest

from core.senku_core.intent import route_turn
from core.senku_core.normalizer import normalize_text
from core.senku_core.tools import build_spotify_url, build_youtube_url, resolve_app


class NormalizerTests(unittest.TestCase):
    def test_stt_cleanup_for_chrome(self):
        normalized = normalize_text("a pre crommo")
        self.assertEqual(normalized.text, "apri chrome")
        self.assertIn("a pre->apri", normalized.corrections)
        self.assertIn("crommo->chrome", normalized.corrections)

    def test_youtube_and_year_cleanup(self):
        normalized = normalize_text("Vai su you tube e cerca NBA Finals duemilaventisei")
        self.assertEqual(normalized.text, "vai su youtube e cerca nba finals 2026")


class ToolTests(unittest.TestCase):
    def test_resolve_app_alias(self):
        resolved = resolve_app("apri crome")
        self.assertIsNotNone(resolved)
        key, spec = resolved
        self.assertEqual(key, "chrome")
        self.assertEqual(spec["target"], "chrome.exe")

    def test_build_urls(self):
        self.assertEqual(
            build_youtube_url("NBA Finals 2026"),
            "https://www.youtube.com/results?search_query=NBA+Finals+2026",
        )
        self.assertEqual(
            build_spotify_url("Daft Punk"),
            "https://open.spotify.com/search/Daft+Punk",
        )


class IntentTests(unittest.TestCase):
    def test_youtube_search_dry_run(self):
        decision = route_turn("vai su youtube e cerca NBA Finals 2026")
        self.assertEqual(decision.route, "tool")
        self.assertIsNotNone(decision.tool_call)
        self.assertEqual(decision.tool_call.tool, "youtube_search")
        self.assertEqual(decision.tool_call.args["query"], "nba finals 2026")
        self.assertIsNotNone(decision.tool_result)
        self.assertTrue(decision.tool_result.success)
        self.assertIn("youtube", decision.tool_result.data["url"])

    def test_open_app_from_noisy_stt(self):
        decision = route_turn("a pre crommo")
        self.assertEqual(decision.route, "tool")
        self.assertEqual(decision.tool_call.tool, "open_app")
        self.assertEqual(decision.tool_call.args["app"], "chrome")

    def test_unknown_needs_llm(self):
        decision = route_turn("secondo te che cosa dovrei studiare oggi")
        self.assertEqual(decision.route, "llm")
        self.assertTrue(decision.needs_llm)


if __name__ == "__main__":
    unittest.main()
