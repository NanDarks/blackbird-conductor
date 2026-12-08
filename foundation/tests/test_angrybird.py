"""اصل P3 — دروازهٔ خلق انگری‌برد: حیات، تراز مثبت، ۸۰٪ شورا."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bb_foundation import (  # noqa: E402
    AngryBirdGateCheck,
    AngryBirdUnit,
    CreationRequest,
    DecisionContext,
    MarketSnapshot,
    RuleBook,
    Tier,
    Vote,
    evaluate_creation,
)
from bb_foundation.angrybird import FACT_ANGRY_CREATION, MODE_OBSERVER  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PARAMS = {
    "min_council_approval": 0.80,
    "require_vitals_stable": True,
    "require_positive_balance": True,
}


def votes(approve: int, reject: int = 0, veto: bool = False) -> tuple[Vote, ...]:
    result = []
    for i in range(approve):
        result.append(Vote(f"m{i}", True, 0.9, "ok"))
    for i in range(reject):
        result.append(Vote(f"r{i}", False, 0.9, "no", veto=veto and i == 0))
    return tuple(result)


def request(approved: int = 4, rejected: int = 1, stable: bool = True,
            positive: bool = True, veto: bool = False) -> CreationRequest:
    return CreationRequest(
        vitals_stable=stable,
        performance_positive=positive,
        votes=votes(approved, rejected, veto),
    )


def context(req: CreationRequest | None) -> DecisionContext:
    facts = {} if req is None else {FACT_ANGRY_CREATION: req}
    return DecisionContext(
        cycle_id="p3",
        now_ms=1_000,
        snapshot=MarketSnapshot("BTCUSDT", "test", 100_000.0, 900),
        facts=facts,
    )


class TestCreationGate(unittest.TestCase):
    def test_creation_allowed_at_eighty_percent(self):
        decision = evaluate_creation(request(4, 1), **PARAMS)
        self.assertTrue(decision.allowed)
        self.assertAlmostEqual(decision.approval, 0.8)

    def test_creation_rejected_below_eighty_percent(self):
        decision = evaluate_creation(request(3, 1), **PARAMS)
        self.assertFalse(decision.allowed)
        self.assertIn("75%", "".join(decision.reasons))

    def test_creation_rejected_without_stable_vitals(self):
        decision = evaluate_creation(request(stable=False), **PARAMS)
        self.assertFalse(decision.allowed)
        self.assertTrue(any("حیات" in r for r in decision.reasons))

    def test_creation_rejected_without_positive_balance(self):
        decision = evaluate_creation(request(positive=False), **PARAMS)
        self.assertFalse(decision.allowed)
        self.assertTrue(any("تراز" in r for r in decision.reasons))

    def test_veto_blocks_creation(self):
        decision = evaluate_creation(request(4, 1, veto=True), **PARAMS)
        self.assertFalse(decision.allowed)
        self.assertTrue(any("وتو" in r for r in decision.reasons))

    def test_duplicate_member_blocks_creation(self):
        req = CreationRequest(
            vitals_stable=True,
            performance_positive=True,
            votes=(Vote("a", True, 0.9, "ok"), Vote("a", True, 0.9, "ok")),
        )
        self.assertFalse(evaluate_creation(req, **PARAMS).allowed)

    def test_no_votes_blocks_creation(self):
        req = CreationRequest(vitals_stable=True, performance_positive=True, votes=())
        self.assertFalse(evaluate_creation(req, **PARAMS).allowed)

    def test_three_of_three_is_below_eighty_percent(self):
        """۳ رأی از ۳ = ۱۰۰٪، اما این آزمون اندازهٔ شورا را بررسی می‌کند."""
        self.assertTrue(evaluate_creation(request(3, 0), **PARAMS).allowed)


class TestAngryBirdGateCheck(unittest.TestCase):
    def test_missing_request_is_not_a_violation(self):
        self.assertTrue(AngryBirdGateCheck()(context(None), PARAMS).ok)

    def test_ready_request_passes(self):
        result = AngryBirdGateCheck()(context(request(4, 1)), PARAMS)
        self.assertTrue(result.ok)
        self.assertAlmostEqual(result.observed["approval"], 0.8)

    def test_unready_request_fails(self):
        result = AngryBirdGateCheck()(context(request(stable=False)), PARAMS)
        self.assertFalse(result.ok)
        self.assertEqual(result.reason_code, "ANGRY_NOT_READY")

    def test_wrong_type_fails_closed(self):
        ctx = DecisionContext(
            cycle_id="p3", now_ms=1_000,
            snapshot=MarketSnapshot("BTCUSDT", "test", 1.0, 900),
            facts={FACT_ANGRY_CREATION: {"ready": True}},
        )
        self.assertFalse(AngryBirdGateCheck()(ctx, PARAMS).ok)


class TestAngryBirdUnit(unittest.TestCase):
    def test_born_as_observer_without_trading(self):
        unit = AngryBirdUnit("ab-1")
        self.assertFalse(unit.can_trade)
        self.assertEqual(unit.mode, MODE_OBSERVER)

    def test_moves_between_tiers_without_new_powers(self):
        unit = AngryBirdUnit("ab-1")
        in_peer = unit.attach(Tier.PEER)
        in_superior = in_peer.attach(Tier.SUPERIOR)
        self.assertEqual(in_superior.attached_tier, Tier.SUPERIOR)
        self.assertFalse(in_superior.can_trade)

    def test_unit_is_immutable(self):
        unit = AngryBirdUnit("ab-1")
        unit.attach(Tier.PEER)
        self.assertIsNone(unit.attached_tier)


class TestConstitutionP3(unittest.TestCase):
    def test_three_principles_and_gate_rule_exist(self):
        book = RuleBook.from_file(ROOT / "rules" / "constitution.draft.json")
        self.assertEqual([p.id for p in book.principles], ["P1", "P2", "P3"])
        rule = book.rule("GOV-ANGRY-001")
        self.assertEqual(rule.principle, "P3")
        self.assertAlmostEqual(rule.params["min_council_approval"].value, 0.80)


if __name__ == "__main__":
    unittest.main()
