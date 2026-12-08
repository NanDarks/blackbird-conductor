"""اصل P1 — خودگردانی و خودکفایی.

این فایل، متنِ نظری است؛ قانون اجرایی‌اش در `rules/constitution.draft.json` است.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bb_foundation import (  # noqa: E402
    ConstitutionError,
    DecisionContext,
    MarketSnapshot,
    Pipeline,
    RuleBook,
    Severity,
)
from bb_foundation.economy import (  # noqa: E402
    FACT_ECONOMY,
    FACT_MODEL_REQUESTS,
    EconomyState,
    ModelRequest,
    Service,
    cost_violations,
    model_violations,
)
from bb_foundation.economy_checks import CostPolicyCheck, ModelPolicyCheck  # noqa: E402
from bb_foundation.angrybird_checks import AngryBirdGateCheck  # noqa: E402
from bb_foundation.life_checks import (  # noqa: E402
    DolphinAuthorityCheck,
    IsolationCheck,
    TopologyCheck,
)
from bb_foundation.kernel import Kernel  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

COST_PARAMS = {"free_tier_only": True, "allow_when_self_funded": True}
AI_PARAMS = {
    "allowed_reasons": ("harm_avoidance", "profit_multiplier"),
    "min_value_multiplier": 2.0,
    "require_fallback": True,
}


def context(facts: dict | None = None) -> DecisionContext:
    return DecisionContext(
        cycle_id="p1",
        now_ms=1_000,
        snapshot=MarketSnapshot("BTCUSDT", "test", 100_000.0, 900),
        facts=facts or {},
    )


class TestCostRule(unittest.TestCase):
    def test_paid_service_blocked_before_self_funding(self):
        state = EconomyState(0.0, (Service("premium-api", 20.0, free_tier=False),))
        violations = cost_violations(state, free_tier_only=True, allow_when_self_funded=True)
        self.assertEqual(len(violations), 1)
        self.assertIn("premium-api", violations[0])

    def test_paid_service_allowed_after_self_funding(self):
        state = EconomyState(500.0, (Service("premium-api", 20.0, free_tier=False),))
        self.assertTrue(state.self_funded)
        self.assertEqual(cost_violations(state, free_tier_only=True, allow_when_self_funded=True), ())

    def test_free_services_always_pass(self):
        state = EconomyState(0.0, (Service("public-data", 0.0, free_tier=True),))
        self.assertEqual(cost_violations(state, free_tier_only=True, allow_when_self_funded=True), ())

    def test_missing_economy_state_fails_closed(self):
        result = CostPolicyCheck()(context(), COST_PARAMS)
        self.assertFalse(result.ok)
        self.assertEqual(result.reason_code, "SELF_COST")

    def test_wrong_type_fails_closed(self):
        result = CostPolicyCheck()(context({FACT_ECONOMY: {"revenue": 100}}), COST_PARAMS)
        self.assertFalse(result.ok)

    def test_check_reports_self_funded_observation(self):
        state = EconomyState(100.0, (Service("x", 10.0),))
        result = CostPolicyCheck()(context({FACT_ECONOMY: state}), COST_PARAMS)
        self.assertTrue(result.ok)
        self.assertTrue(result.observed["self_funded"])


class TestModelRule(unittest.TestCase):
    def test_model_without_reason_rejected(self):
        request = ModelRequest("gpt", "signal", "because", 5.0, "rules")
        violations = model_violations(
            [request], allowed_reasons=AI_PARAMS["allowed_reasons"],
            min_value_multiplier=2.0, require_fallback=True,
        )
        self.assertEqual(len(violations), 1)

    def test_model_profit_below_double_rejected(self):
        request = ModelRequest("gpt", "signal", "profit_multiplier", 1.5, "rules")
        violations = model_violations(
            [request], allowed_reasons=AI_PARAMS["allowed_reasons"],
            min_value_multiplier=2.0, require_fallback=True,
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("1.5", violations[0])

    def test_model_without_fallback_rejected(self):
        request = ModelRequest("gpt", "signal", "profit_multiplier", 3.0, "")
        violations = model_violations(
            [request], allowed_reasons=AI_PARAMS["allowed_reasons"],
            min_value_multiplier=2.0, require_fallback=True,
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("جایگزین", violations[0])

    def test_model_harm_avoidance_allowed(self):
        request = ModelRequest("gpt", "incident", "harm_avoidance", 1.0, "rules")
        self.assertEqual(
            model_violations([request], allowed_reasons=AI_PARAMS["allowed_reasons"],
                             min_value_multiplier=2.0, require_fallback=True),
            (),
        )

    def test_double_profit_with_fallback_allowed(self):
        request = ModelRequest("gpt", "signal", "profit_multiplier", 2.0, "rules")
        self.assertEqual(
            model_violations([request], allowed_reasons=AI_PARAMS["allowed_reasons"],
                             min_value_multiplier=2.0, require_fallback=True),
            (),
        )

    def test_no_model_requests_passes(self):
        result = ModelPolicyCheck()(context(), AI_PARAMS)
        self.assertTrue(result.ok)

    def test_dict_request_is_accepted(self):
        facts = {FACT_MODEL_REQUESTS: [
            {"model": "gpt", "purpose": "signal", "reason": "profit_multiplier",
             "expected_value_multiplier": 3.0, "deterministic_fallback": "rules"},
        ]}
        self.assertTrue(ModelPolicyCheck()(context(facts), AI_PARAMS).ok)

    def test_none_requests_fails_closed(self):
        result = ModelPolicyCheck()(context({FACT_MODEL_REQUESTS: None}), AI_PARAMS)
        self.assertFalse(result.ok)


class TestChecksInKernel(unittest.TestCase):
    def test_rule_and_check_coverage(self):
        book = RuleBook.from_file(ROOT / "rules" / "constitution.draft.json")
        Kernel(book, [CostPolicyCheck(), ModelPolicyCheck(), TopologyCheck(),
                       DolphinAuthorityCheck(), IsolationCheck(), AngryBirdGateCheck(),
                       _Council()])
        self.assertEqual(len(book.principles), 3)

    def test_draft_constitution_cannot_trade(self):
        book = RuleBook.from_file(ROOT / "rules" / "constitution.draft.json")
        pipe = Pipeline(
            book,
            [CostPolicyCheck(), ModelPolicyCheck(), TopologyCheck(),
             DolphinAuthorityCheck(), IsolationCheck(), AngryBirdGateCheck()],
        )
        result = pipe.run(
            context({FACT_ECONOMY: EconomyState(0.0)})
        )
        self.assertNotEqual(result.action.value, "TRADE")

    def test_missing_principle_is_rejected_when_ratified(self):
        raw = {
            "version": "x",
            "status": "ratified",
            "principles": [{"id": "P1", "title": "t"}],
            "rules": [{
                "id": "TST-001", "phase": "risk", "statement": "s",
                "reason_code": "TST", "on_fail": "halt", "enforcement": "k",
                "status": "ratified", "principle": None,
            }],
        }
        with self.assertRaises(ConstitutionError):
            RuleBook(raw)


class _Council:
    """مجری حد نصاب قانون، برای آزمون پوشش."""

    rule_id = "GOV-QUORUM"

    def __call__(self, ctx, params):
        from bb_foundation import CheckResult
        return CheckResult(self.rule_id, True, observed={"stub": True})


if __name__ == "__main__":
    unittest.main()
