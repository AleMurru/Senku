import unittest

from core.senku_core.intent import route_turn
from core.senku_core.intent_agent import IntentPlan, parse_intent_plan
from core.senku_core.normalizer import normalize_text
from core.senku_core.policy import assess_tool_call
from core.senku_core.tools import ToolCall, ToolSpec, build_spotify_url, build_youtube_url, execute_tool, resolve_app


class NormalizerTests(unittest.TestCase):
    def test_stt_cleanup_for_chrome(self):
        normalized = normalize_text("a pre crommo")
        self.assertEqual(normalized.text, "apri chrome")
        self.assertIn("a pre->apri", normalized.corrections)
        self.assertIn("crommo->chrome", normalized.corrections)

    def test_youtube_and_year_cleanup(self):
        normalized = normalize_text("Vai su you tube e cerca NBA Finals duemilaventisei")
        self.assertEqual(normalized.text, "vai su youtube e cerca nba finals 2026")


class PolicyTests(unittest.TestCase):
    def test_dry_run_allowed_even_if_confirmation_required(self):
        call = ToolCall(tool="dangerous", args={}, risk="high", requires_confirmation=True)
        registry = {"dangerous": ToolSpec(name="dangerous", description="test", risk="high", requires_confirmation=True)}
        decision = assess_tool_call(call, registry, dry_run=True, confirmed=False)
        self.assertTrue(decision.allowed)
        self.assertTrue(decision.requires_confirmation)

    def test_execution_denied_without_confirmation_for_high_risk(self):
        call = ToolCall(tool="dangerous", args={}, risk="high", requires_confirmation=True)
        registry = {"dangerous": ToolSpec(name="dangerous", description="test", risk="high", requires_confirmation=True)}
        decision = assess_tool_call(call, registry, dry_run=False, confirmed=False)
        self.assertFalse(decision.allowed)
        self.assertIn("conferma", decision.reason.lower())


class ToolTests(unittest.TestCase):
    def test_resolve_app_alias(self):
        resolved = resolve_app("apri crome")
        self.assertIsNotNone(resolved)
        key, spec = resolved
        self.assertEqual(key, "chrome")
        self.assertEqual(spec["target"], "chrome.exe")

    def test_execute_tool_includes_policy_metadata(self):
        result = execute_tool(ToolCall(tool="youtube_search", args={"query": "NBA"}), dry_run=True)
        self.assertTrue(result.success)
        self.assertIn("policy", result.data)
        self.assertTrue(result.data["policy"]["allowed"])

    def test_build_urls(self):
        self.assertEqual(
            build_youtube_url("NBA Finals 2026"),
            "https://www.youtube.com/results?search_query=NBA+Finals+2026",
        )
        self.assertEqual(
            build_spotify_url("Daft Punk"),
            "https://open.spotify.com/search/Daft+Punk",
        )


class FakeIntentAgent:
    def __init__(self, plan):
        self.plan = plan

    def decide(self, *, raw_text: str, normalized_text: str):
        return self.plan


class IntentAgentTests(unittest.TestCase):
    def test_parse_json_with_markdown_fence(self):
        plan = parse_intent_plan(
            '```json\n{"type":"tool_call","tool":"youtube_search","args":{"query":"NBA"},"speak":"Apro YouTube.","confidence":0.8}\n```'
        )
        self.assertEqual(plan.type, "tool_call")
        self.assertEqual(plan.tool, "youtube_search")
        self.assertEqual(plan.args["query"], "NBA")
        self.assertEqual(plan.confidence, 0.8)

    def test_reject_unknown_tool(self):
        with self.assertRaises(Exception):
            parse_intent_plan('{"type":"tool_call","tool":"shell","args":{"cmd":"rm -rf ."},"confidence":1}')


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

    def test_llm_fallback_with_fake_agent(self):
        fake = FakeIntentAgent(IntentPlan(type="tool_call", tool="youtube_search", args={"query": "nba highlights"}, speak="Apro YouTube.", confidence=0.77))
        decision = route_turn("metti highlights nba su youtube", use_llm=True, intent_agent=fake)
        self.assertEqual(decision.route, "tool")
        self.assertEqual(decision.tool_call.tool, "youtube_search")
        self.assertEqual(decision.tool_call.args["query"], "nba highlights")
        self.assertEqual(decision.confidence, 0.77)


if __name__ == "__main__":
    unittest.main()
