"""قراردادهای پایه — اگر این‌ها قرمز شوند، هیچ ماژولی حق ادغام ندارد."""

from __future__ import annotations

import ast
import sys
import unittest
from dataclasses import dataclass, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bb_foundation import (  # noqa: E402
    Action,
    CheckResult,
    ConstitutionError,
    CouncilCheck,
    DecisionContext,
    ExecutionRefused,
    GuardedGateway,
    HashChainJournal,
    Kernel,
    MarketSnapshot,
    Pipeline,
    Proposal,
    ReasonCode,
    RuleBook,
    Severity,
    Side,
    Vote,
)
from bb_foundation.contracts import Verdict  # noqa: E402
from bb_foundation.execution import Order  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- fixtures
def make_rule(
    rule_id: str = "TST-001",
    *,
    phase: str = "risk",
    status: str = "ratified",
    on_fail: str = "reject",
    reason: str = "TST_FAIL",
    params: dict | None = None,
    principle: str | None = "P1",
) -> dict:
    return {
        "id": rule_id,
        "phase": phase,
        "statement": "قاعدهٔ آزمون",
        "reason_code": reason,
        "on_fail": on_fail,
        "enforcement": "kernel",
        "status": status,
        "principle": principle,
        "params": params or {},
        "tests": ["test_placeholder"],
        "owner": "test",
    }


def quorum_rule(status: str = "ratified") -> dict:
    return {
        "id": "GOV-QUORUM",
        "phase": "governance",
        "statement": "حد نصاب شورا",
        "reason_code": "GOV_NO_QUORUM",
        "on_fail": "halt",
        "enforcement": "council",
        "status": status,
        "principle": "P1",
        "params": {
            "min_approve": {"value": 2, "min": 1, "max": 3},
            "require_zero_vetoes": {"value": True},
        },
        "tests": ["test_council_quorum"],
        "owner": "governance",
    }


def book(rules: list[dict], *, status: str = "ratified", principles=("P1",)) -> RuleBook:
    return RuleBook(
        {
            "version": "test-1",
            "status": status,
            "principles": [{"id": p, "title": p} for p in principles],
            "rules": rules,
        }
    )


@dataclass
class Always:
    rule_id: str
    ok: bool = True
    reason: str = "TST_FAIL"
    raises: BaseException | None = None

    def __call__(self, ctx: DecisionContext, params) -> CheckResult:
        if self.raises is not None:
            raise self.raises
        return CheckResult(rule_id=self.rule_id, ok=self.ok, reason_code=self.reason)


class NeedsParam:
    rule_id = "TST-PARAM"

    def __call__(self, ctx: DecisionContext, params) -> CheckResult:
        limit = params["threshold"]
        return CheckResult(rule_id=self.rule_id, ok=True, observed={"limit": limit})


class MaxTrades:
    rule_id = "TST-MAX"

    def __call__(self, ctx: DecisionContext, params) -> CheckResult:
        limit = params["max_trades_day"]
        trades = ctx.facts.get("trades_today", 0)
        return CheckResult(
            rule_id=self.rule_id,
            ok=trades < limit,
            reason_code="TST_MAX_TRADES",
            observed={"trades_today": trades, "limit": limit},
        )


def ctx(*, facts: dict | None = None, proposal: Proposal | None = None,
        votes: tuple[Vote, ...] = (), now_ms: int = 1_000) -> DecisionContext:
    snapshot = MarketSnapshot(
        symbol="BTCUSDT", source="test", price=100_000.0, observed_at_ms=now_ms - 1000
    )
    return DecisionContext(
        cycle_id="c1", now_ms=now_ms, snapshot=snapshot,
        facts=facts or {}, proposal=proposal, votes=votes,
    )


def proposal() -> Proposal:
    return Proposal(
        symbol="BTCUSDT", side=Side.BUY, entry=100_000.0, stop=99_000.0,
        target=102_000.0, confidence=0.8, rationale="test",
    )


class FakeBroker:
    def __init__(self) -> None:
        self.orders: list[Order] = []

    def place(self, order: Order) -> str:
        self.orders.append(order)
        return f"broker-{len(self.orders)}"


# ---------------------------------------------------------------- قانون
class TestRuleBook(unittest.TestCase):
    def test_valid_book_loads(self):
        b = book([make_rule()])
        self.assertEqual(len(b.rules), 1)
        self.assertEqual(b.status, "ratified")

    def test_example_file_is_valid(self):
        b = RuleBook.from_file(ROOT / "rules" / "constitution.example.json")
        self.assertGreaterEqual(len(b.rules), 1)
        self.assertEqual(b.status, "draft")

    def test_duplicate_id_rejected(self):
        with self.assertRaises(ConstitutionError):
            book([make_rule(), make_rule()])

    def test_fail_open_rejected(self):
        raw = make_rule()
        raw["fail_mode"] = "open"
        with self.assertRaises(ConstitutionError):
            book([raw])

    def test_param_out_of_range_rejected(self):
        raw = make_rule(params={"x": {"value": 5, "min": 0, "max": 1}})
        with self.assertRaises(ConstitutionError):
            book([raw])

    def test_ratified_rule_needs_principle(self):
        with self.assertRaises(ConstitutionError):
            book([make_rule(principle=None)])

    def test_ratified_rule_inside_draft_book_rejected(self):
        with self.assertRaises(ConstitutionError):
            book([make_rule(status="ratified")], status="draft", principles=())

    def test_draft_rule_without_principle_allowed_in_draft_book(self):
        b = book([make_rule(status="draft", principle=None)], status="draft", principles=())
        self.assertEqual(b.status, "draft")

    def test_missing_param_raises(self):
        b = book([make_rule()])
        with self.assertRaises(Exception):
            b.param("TST-001", "nope")


# ---------------------------------------------------------------- هسته
class TestKernelBoot(unittest.TestCase):
    def test_rule_without_check_blocks_boot(self):
        with self.assertRaises(ConstitutionError) as cm:
            Kernel(book([make_rule()]), [])
        self.assertIn("TST-001", str(cm.exception))

    def test_check_without_rule_blocks_boot(self):
        with self.assertRaises(ConstitutionError):
            Kernel(book([make_rule()]), [Always("TST-001"), Always("TST-999")])

    def test_duplicate_check_rejected(self):
        with self.assertRaises(ConstitutionError):
            Kernel(book([make_rule()]), [Always("TST-001"), Always("TST-001")])


class TestKernelRuntime(unittest.TestCase):
    def test_empty_rulebook_halts(self):
        b = RuleBook({"version": "x", "status": "draft", "principles": [],
                      "rules": [make_rule(status="deprecated", principle=None)]})
        kernel = Kernel(b, [])
        verdict = kernel.evaluate(ctx())
        self.assertEqual(verdict.action, Action.HALT)
        self.assertIn(ReasonCode.GOV_NO_RULES.value, verdict.reason_codes)

    def test_check_exception_halts(self):
        kernel = Kernel(book([make_rule()]), [Always("TST-001", raises=RuntimeError("boom"))])
        verdict = kernel.evaluate(ctx())
        self.assertEqual(verdict.action, Action.HALT)
        self.assertIn(ReasonCode.GOV_RULE_ERROR.value, verdict.reason_codes)

    def test_missing_param_halts(self):
        raw = make_rule("TST-PARAM")
        kernel = Kernel(book([raw]), [NeedsParam()])
        verdict = kernel.evaluate(ctx())
        self.assertEqual(verdict.action, Action.HALT)
        self.assertIn(ReasonCode.GOV_MISSING_PARAM.value, verdict.reason_codes)

    def test_draft_rule_blocks_trade(self):
        raw = make_rule(status="draft", principle=None)
        b = book([raw], status="draft", principles=())
        verdict = Kernel(b, [Always("TST-001")]).evaluate(ctx())
        self.assertEqual(verdict.action, Action.NO_TRADE)
        self.assertIn(ReasonCode.GOV_RULE_DRAFT.value, verdict.reason_codes)

    def test_disputed_rule_halts(self):
        verdict = Kernel(book([make_rule(status="disputed")]),
                         [Always("TST-001")]).evaluate(ctx())
        self.assertEqual(verdict.action, Action.HALT)
        self.assertIn(ReasonCode.GOV_RULE_DISPUTED.value, verdict.reason_codes)

    def test_warn_does_not_block(self):
        verdict = Kernel(book([make_rule(on_fail="warn")]),
                         [Always("TST-001", ok=False)]).evaluate(ctx())
        self.assertEqual(verdict.action, Action.TRADE)
        self.assertEqual(verdict.reason_codes, ())
        self.assertEqual(len(verdict.failed), 1)

    def test_halt_beats_reject(self):
        b = book([make_rule("TST-1", on_fail="reject"),
                  make_rule("TST-2", on_fail="halt")])
        kernel = Kernel(b, [Always("TST-1", ok=False), Always("TST-2", ok=False)])
        self.assertEqual(kernel.evaluate(ctx()).action, Action.HALT)

    def test_all_ok_allows(self):
        self.assertEqual(Kernel(book([make_rule()]),
                                [Always("TST-001")]).evaluate(ctx()).action, Action.TRADE)

    def test_value_comes_from_law_not_code(self):
        """همان کد، دو قانون، دو نتیجه — اثبات اینکه عدد در کد نیست."""
        strict = book([make_rule("TST-MAX", params={"max_trades_day": {"value": 2}})])
        lenient = book([make_rule("TST-MAX", params={"max_trades_day": {"value": 3}})])
        context = ctx(facts={"trades_today": 2})
        self.assertEqual(Kernel(strict, [MaxTrades()]).evaluate(context).action, Action.NO_TRADE)
        self.assertEqual(Kernel(lenient, [MaxTrades()]).evaluate(context).action, Action.TRADE)


# ---------------------------------------------------------------- شورا
class TestCouncil(unittest.TestCase):
    rule = quorum_rule()
    params = {"min_approve": 2, "require_zero_vetoes": True}

    def decide(self, votes):
        return CouncilCheck()(ctx(proposal=proposal(), votes=votes), self.params)

    def test_no_proposal_needs_no_vote(self):
        self.assertTrue(CouncilCheck()(ctx(), self.params).ok)

    def test_two_approvals_pass(self):
        votes = (Vote("a", True, 0.8, "ok"), Vote("b", True, 0.7, "ok"))
        self.assertTrue(self.decide(votes).ok)

    def test_one_approval_fails_quorum(self):
        result = self.decide((Vote("a", True, 0.8, "ok"),))
        self.assertFalse(result.ok)
        self.assertEqual(result.reason_code, ReasonCode.GOV_NO_QUORUM.value)

    def test_single_veto_overrides_two_approvals(self):
        votes = (Vote("a", True, 0.9, "ok"), Vote("b", True, 0.9, "ok"),
                 Vote("c", False, 0.9, "no", veto=True))
        result = self.decide(votes)
        self.assertFalse(result.ok)
        self.assertEqual(result.reason_code, ReasonCode.GOV_VETO.value)

    def test_duplicate_member_invalidates_vote(self):
        votes = (Vote("a", True, 0.9, "ok"), Vote("a", True, 0.9, "ok"))
        result = self.decide(votes)
        self.assertFalse(result.ok)
        self.assertIn("تکراری", result.detail)


# ---------------------------------------------------------------- خط لوله
class TestPipeline(unittest.TestCase):
    def test_pipeline_requires_quorum_rule(self):
        with self.assertRaises(ConstitutionError):
            Pipeline(book([make_rule()]), [Always("TST-001")])

    def test_every_decision_is_journaled_even_reject(self):
        b = book([quorum_rule(), make_rule()])
        pipe = Pipeline(b, [Always("TST-001", ok=False)], require_council=True)
        votes = (Vote("a", True, 0.8, "ok"), Vote("b", True, 0.8, "ok"))
        result = pipe.evaluate(ctx(proposal=proposal(), votes=votes))
        self.assertEqual(result.decision.action, Action.NO_TRADE)
        self.assertEqual(len(pipe.journal.decisions()), 1)
        self.assertEqual(pipe.journal.decisions()[0]["digest"], result.decision.digest)
        self.assertTrue(pipe.journal.verify())

    def test_allowed_decision_gets_journal_ref(self):
        pipe = Pipeline(book([quorum_rule(), make_rule()]), [Always("TST-001")])
        votes = (Vote("a", True, 0.8, "ok"), Vote("b", True, 0.8, "ok"))
        result = pipe.run(ctx(proposal=proposal(), votes=votes))
        self.assertTrue(result.allowed)
        self.assertNotEqual(result.journal_ref, "")


class TestJournal(unittest.TestCase):
    def test_chain_verifies(self):
        j = HashChainJournal()
        j.append({"kind": "decision", "digest": "a"})
        j.append({"kind": "decision", "digest": "b"})
        self.assertTrue(j.verify())

    def test_tamper_detected(self):
        j = HashChainJournal()
        j.append({"kind": "decision", "digest": "a"})
        records = list(j.records)
        records[0] = replace(records[0], payload={"kind": "decision", "digest": "hacked"})
        j._records[:] = records
        self.assertFalse(j.verify())


class TestExecutionGate(unittest.TestCase):
    def setUp(self):
        self.pipe = Pipeline(book([quorum_rule(), make_rule()]), [Always("TST-001")])
        votes = (Vote("a", True, 0.8, "ok"), Vote("b", True, 0.8, "ok"))
        self.decision = self.pipe.run(ctx(proposal=proposal(), votes=votes))
        self.broker = FakeBroker()
        self.gateway = GuardedGateway(self.broker)

    def order(self, **overrides) -> Order:
        base = dict(cycle_id=self.decision.cycle_id, decision_digest=self.decision.digest,
                    symbol="BTCUSDT", side=Side.BUY, quantity=1.0, price=100_000.0)
        base.update(overrides)
        return Order(**base)

    def test_approved_order_passes(self):
        self.assertEqual(self.gateway.submit(self.decision, self.order()), "broker-1")
        self.assertEqual(len(self.broker.orders), 1)

    def test_unapproved_decision_refused(self):
        rejected = replace(self.decision, action=Action.NO_TRADE)
        with self.assertRaises(ExecutionRefused):
            self.gateway.submit(rejected, self.order())

    def test_duplicate_cycle_refused(self):
        self.gateway.submit(self.decision, self.order())
        with self.assertRaises(ExecutionRefused):
            self.gateway.submit(self.decision, self.order())

    def test_cycle_mismatch_refused(self):
        with self.assertRaises(ExecutionRefused):
            self.gateway.submit(self.decision, self.order(cycle_id="other"))

    def test_digest_mismatch_refused(self):
        with self.assertRaises(ExecutionRefused):
            self.gateway.submit(self.decision, self.order(decision_digest="deadbeef"))

    def test_zero_quantity_refused(self):
        with self.assertRaises(ExecutionRefused):
            self.gateway.submit(self.decision, self.order(quantity=0.0))


# ---------------------------------------------------------------- شواهد
class TestReplay(unittest.TestCase):
    def test_same_inputs_same_digest(self):
        self.assertEqual(ctx().digest(), ctx().digest())

    def test_different_inputs_different_digest(self):
        self.assertNotEqual(ctx(now_ms=1000).digest(), ctx(now_ms=2000).digest())

    def test_two_runs_two_identical_decisions(self):
        pipe = Pipeline(book([quorum_rule(), make_rule()]), [Always("TST-001")])
        votes = (Vote("a", True, 0.8, "ok"), Vote("b", True, 0.8, "ok"))
        first = pipe.run(ctx(proposal=proposal(), votes=votes))
        second = pipe.run(ctx(proposal=proposal(), votes=votes))
        self.assertEqual(first.digest, second.digest)
        self.assertNotEqual(first.journal_ref, second.journal_ref)


class TestSnapshotContract(unittest.TestCase):
    def test_missing_price_is_incomplete(self):
        snap = MarketSnapshot(symbol="BTCUSDT", source="test", price=None, observed_at_ms=1)
        self.assertFalse(snap.complete)

    def test_missing_timestamp_is_incomplete(self):
        snap = MarketSnapshot(symbol="BTCUSDT", source="test", price=1.0, observed_at_ms=None)
        self.assertFalse(snap.complete)

    def test_age(self):
        snap = MarketSnapshot(symbol="BTCUSDT", source="test", price=1.0, observed_at_ms=900)
        self.assertEqual(snap.age_ms(1000), 100)


class TestVerdict(unittest.TestCase):
    def test_warn_only_allows(self):
        verdict = Verdict((CheckResult("x", False, "W", severity=Severity.WARN),))
        self.assertEqual(verdict.action, Action.TRADE)

    def test_reject_only_no_trade(self):
        verdict = Verdict((CheckResult("x", False, "R", severity=Severity.REJECT),))
        self.assertEqual(verdict.action, Action.NO_TRADE)


class NoMagicNumbers(unittest.TestCase):
    POLICY_FILES = ("kernel.py", "council.py", "pipeline.py", "execution.py")
    ALLOWED = {0, 1}

    def test_policy_layer_has_no_numeric_constants(self):
        offenders: list[str] = []
        for name in self.POLICY_FILES:
            tree = ast.parse((ROOT / "bb_foundation" / name).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                    if isinstance(node.value, bool):
                        continue
                    if node.value not in self.ALLOWED:
                        offenders.append(f"{name}:{node.lineno}={node.value!r}")
        self.assertEqual(offenders, [], f"عدد سیاستی در کد پیدا شد: {offenders}")


if __name__ == "__main__":
    unittest.main()
