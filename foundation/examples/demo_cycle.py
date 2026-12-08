"""نمایش یک چرخهٔ کامل — بدون هیچ عدد سیاستی در کد.

  python3 examples/demo_cycle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bb_foundation import (  # noqa: E402
    Action,
    CheckResult,
    DecisionContext,
    GuardedGateway,
    MarketSnapshot,
    Pipeline,
    Proposal,
    RuleBook,
    Side,
    Vote,
)

BOOK = {
    "version": "demo-1",
    "status": "ratified",
    "principles": [{"id": "P1", "title": "نمونه"}],
    "rules": [
        {
            "id": "DEMO-STALE",
            "phase": "data",
            "statement": "قیمت کهنه معتبر نیست.",
            "reason_code": "DATA_STALE",
            "on_fail": "halt",
            "enforcement": "kernel",
            "status": "ratified",
            "principle": "P1",
            "params": {"stale_ms": {"value": 20_000, "min": 1_000, "max": 300_000}},
            "tests": ["demo"],
            "owner": "data",
        },
        {
            "id": "DEMO-MAX",
            "phase": "risk",
            "statement": "سقف معاملات روز.",
            "reason_code": "RISK_MAX_TRADES",
            "on_fail": "reject",
            "enforcement": "kernel",
            "status": "ratified",
            "principle": "P1",
            "params": {"max_trades_day": {"value": 30, "min": 1, "max": 100}},
            "tests": ["demo"],
            "owner": "risk",
        },
        {
            "id": "GOV-QUORUM",
            "phase": "governance",
            "statement": "حد نصاب شورا.",
            "reason_code": "GOV_NO_QUORUM",
            "on_fail": "halt",
            "enforcement": "council",
            "status": "ratified",
            "principle": "P1",
            "params": {
                "min_approve": {"value": 2, "min": 1, "max": 3},
                "require_zero_vetoes": {"value": True},
            },
            "tests": ["demo"],
            "owner": "governance",
        },
    ],
}


class StaleCheck:
    rule_id = "DEMO-STALE"

    def __call__(self, ctx, params):
        age = ctx.snapshot.age_ms(ctx.now_ms)
        limit = params["stale_ms"]
        return CheckResult(
            rule_id=self.rule_id,
            ok=age is not None and age <= limit,
            reason_code="DATA_STALE",
            observed={"age_ms": age, "limit": limit},
        )


class MaxTradesCheck:
    rule_id = "DEMO-MAX"

    def __call__(self, ctx, params):
        trades = ctx.facts.get("trades_today", 0)
        limit = params["max_trades_day"]
        return CheckResult(
            rule_id=self.rule_id,
            ok=trades < limit,
            reason_code="RISK_MAX_TRADES",
            observed={"trades_today": trades, "limit": limit},
        )


class Broker:
    def place(self, order):
        return "demo-fill"


def show(title: str, decision) -> None:
    reasons = ", ".join(decision.reason_codes) or "-"
    print(f"{title}: {decision.action.value}  |  دلیل: {reasons}")


def main() -> None:
    book = RuleBook(BOOK)
    pipe = Pipeline(book, [StaleCheck(), MaxTradesCheck()])
    votes = (Vote("a", True, 0.8, "ok"), Vote("b", True, 0.7, "ok"))
    proposal = Proposal("BTCUSDT", Side.BUY, 100_000.0, 99_000.0, 102_000.0, 0.8, "demo")

    fresh = DecisionContext(
        cycle_id="c-1", now_ms=1_000_000,
        snapshot=MarketSnapshot("BTCUSDT", "demo", 100_000.0, 999_000),
        facts={"trades_today": 5}, proposal=proposal, votes=votes,
    )
    stale = DecisionContext(
        cycle_id="c-2", now_ms=1_000_000,
        snapshot=MarketSnapshot("BTCUSDT", "demo", 100_000.0, 900_000),
        facts={"trades_today": 5}, proposal=proposal, votes=votes,
    )

    first = pipe.run(fresh)
    show("۱) داده تازه", first)

    second = pipe.run(stale)
    show("۲) داده ۱۰۰ ثانیه کهنه", second)

    gateway = GuardedGateway(Broker(), pipe.journal)
    from bb_foundation import Order  # دیرتر، تا مثال کوتاه بماند

    try:
        gateway.submit(second, Order("c-2", second.digest, "BTCUSDT", Side.BUY, 0.1, 100_000.0))
    except Exception as exc:
        print(f"۳) تلاش برای اجرای تصمیم ردشده: مسدود شد — {exc}")

    print(f"۴) دفتر تصمیم: {len(pipe.journal.records)} رکورد، زنجیره سالم: {pipe.journal.verify()}")
    print(f"۵) تصمیم مجاز اول: {first.action.value} (برای اجرا نیاز به سایز و سفارش دارد)")


if __name__ == "__main__":
    main()
