"""اصل P2 — دو هستهٔ هم‌سطح، یک دلفین مافوق، مرزهای خطای مستقل."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bb_foundation import (  # noqa: E402
    CheckResult,
    ConstitutionError,
    CoreReport,
    CoreSpec,
    DecisionContext,
    Dolphin,
    DolphinAuthorityCheck,
    HashChainJournal,
    IsolationCheck,
    Kernel,
    LifeState,
    MarketSnapshot,
    RuleBook,
    Supervisor,
    Tier,
    Topology,
    TopologyCheck,
    Vitals,
)
from bb_foundation.life import FACT_CORE_REPORTS, FACT_LIFE, FACT_TOPOLOGY  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def topology() -> Topology:
    return Topology(
        peers=(CoreSpec("alpha", Tier.PEER), CoreSpec("beta", Tier.PEER)),
        superior=CoreSpec("dolphin", Tier.SUPERIOR),
    )


def context(facts=None) -> DecisionContext:
    return DecisionContext(
        cycle_id="p2",
        now_ms=1_000,
        snapshot=MarketSnapshot("BTCUSDT", "test", 100_000.0, 900),
        facts=facts or {},
    )


class FakePeer:
    def __init__(self, core_id: str, fail: bool = False) -> None:
        self.core_id = core_id
        self.fail = fail
        self.calls = 0

    def step(self, ctx) -> None:
        self.calls += 1
        if self.fail:
            raise RuntimeError(f"{self.core_id} broke")


class TestTopology(unittest.TestCase):
    def test_two_peers_one_superior_is_valid(self):
        self.assertEqual(topology().problems(), ())
        self.assertTrue(topology().valid)

    def test_wrong_peer_count_rejected(self):
        one = Topology((CoreSpec("alpha", Tier.PEER),), CoreSpec("dolphin", Tier.SUPERIOR))
        three = Topology(
            (CoreSpec("a", Tier.PEER), CoreSpec("b", Tier.PEER), CoreSpec("c", Tier.PEER)),
            CoreSpec("dolphin", Tier.SUPERIOR),
        )
        self.assertTrue(one.problems())
        self.assertTrue(three.problems())

    def test_superior_must_be_superior(self):
        bad = Topology(
            (CoreSpec("alpha", Tier.PEER), CoreSpec("beta", Tier.PEER)),
            CoreSpec("dolphin", Tier.PEER),
        )
        self.assertTrue(bad.problems())

    def test_duplicate_ids_rejected(self):
        bad = Topology(
            (CoreSpec("alpha", Tier.PEER), CoreSpec("alpha", Tier.PEER)),
            CoreSpec("dolphin", Tier.SUPERIOR),
        )
        self.assertTrue(bad.problems())


class TestDolphin(unittest.TestCase):
    def test_starts_alive(self):
        self.assertEqual(Dolphin().state, LifeState.ALIVE)

    def test_hibernate_blocks_cycles(self):
        dolphin = Dolphin()
        report = dolphin.hibernate("drawdown", {"equity": 1})
        self.assertEqual(report.state, LifeState.HIBERNATED)
        self.assertFalse(dolphin.allow_cycle())

    def test_wake_restores_cycles(self):
        dolphin = Dolphin()
        dolphin.hibernate("drawdown")
        dolphin.wake("operator")
        self.assertTrue(dolphin.allow_cycle())

    def test_life_events_are_journaled(self):
        journal = HashChainJournal()
        dolphin = Dolphin(journal)
        dolphin.hibernate("drawdown")
        dolphin.wake("operator")
        self.assertEqual(len(journal.records), 2)
        self.assertTrue(journal.verify())

    def test_dolphin_cannot_place_orders(self):
        dolphin = Dolphin()
        for forbidden in ("submit", "place_order", "trade", "order"):
            self.assertFalse(hasattr(dolphin, forbidden), forbidden)


class TestSupervisor(unittest.TestCase):
    def test_peer_failure_is_contained(self):
        peers = [FakePeer("alpha", fail=True), FakePeer("beta")]
        supervisor = Supervisor(topology(), Dolphin(), peers)
        report = supervisor.step(context(), Vitals(10_000.0, 10_000.0))
        self.assertFalse(report.reports[0].ok)
        self.assertTrue(report.reports[0].contained)
        self.assertTrue(report.reports[1].ok)
        self.assertEqual(peers[1].calls, 1)

    def test_hibernated_system_runs_no_peer(self):
        dolphin = Dolphin()
        dolphin.hibernate("manual")
        peers = [FakePeer("alpha"), FakePeer("beta")]
        report = Supervisor(topology(), dolphin, peers).step(context(), Vitals(1.0, 1.0))
        self.assertTrue(report.skipped)
        self.assertEqual([p.calls for p in peers], [0, 0])

    def test_wrong_peers_block_boot(self):
        with self.assertRaises(ConstitutionError):
            Supervisor(topology(), Dolphin(), [FakePeer("alpha")])

    def test_invalid_topology_blocks_boot(self):
        bad = Topology((CoreSpec("alpha", Tier.PEER),), CoreSpec("dolphin", Tier.SUPERIOR))
        with self.assertRaises(ConstitutionError):
            Supervisor(bad, Dolphin(), [FakePeer("alpha")])


class TestLifeChecks(unittest.TestCase):
    def test_valid_topology_passes(self):
        self.assertTrue(TopologyCheck()(context({FACT_TOPOLOGY: topology()}), {}).ok)

    def test_missing_topology_fails_closed(self):
        result = TopologyCheck()(context(), {})
        self.assertFalse(result.ok)
        self.assertEqual(result.reason_code, "LIFE_TOPO")

    def test_alive_state_passes(self):
        self.assertTrue(DolphinAuthorityCheck()(context({FACT_LIFE: LifeState.ALIVE}), {}).ok)

    def test_hibernated_system_denies_action(self):
        result = DolphinAuthorityCheck()(context({FACT_LIFE: LifeState.HIBERNATED}), {})
        self.assertFalse(result.ok)
        self.assertEqual(result.reason_code, "LIFE_HIBERNATED")

    def test_missing_life_fails_closed(self):
        self.assertFalse(DolphinAuthorityCheck()(context(), {}).ok)

    def test_contained_failure_passes(self):
        reports = (CoreReport("alpha", False, True, "boom"), CoreReport("beta", True))
        self.assertTrue(IsolationCheck()(context({FACT_CORE_REPORTS: reports}), {}).ok)

    def test_uncontained_failure_rejected(self):
        reports = (CoreReport("alpha", False, False, "boom"),)
        result = IsolationCheck()(context({FACT_CORE_REPORTS: reports}), {})
        self.assertFalse(result.ok)
        self.assertEqual(result.reason_code, "LIFE_LEAK")

    def test_missing_reports_fail_closed(self):
        self.assertFalse(IsolationCheck()(context(), {}).ok)


class TestConstitutionP2(unittest.TestCase):
    def test_two_principles_are_linked(self):
        book = RuleBook.from_file(ROOT / "rules" / "constitution.draft.json")
        self.assertEqual([p.id for p in book.principles], ["P1", "P2", "P3"])
        for rule in book.rules:
            if rule.principle:
                self.assertIn(rule.principle, {p.id for p in book.principles})

    def test_journal_records_hibernation(self):
        journal = HashChainJournal()
        dolphin = Dolphin(journal)
        dolphin.hibernate("test", {"why": "unit"})
        self.assertEqual(journal.records[0].payload["action"], "hibernate")


if __name__ == "__main__":
    unittest.main()
