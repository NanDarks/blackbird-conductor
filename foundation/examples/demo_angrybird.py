"""P3 — دروازهٔ خلق انگری‌برد، در پنج حالت.

  python3 examples/demo_angrybird.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bb_foundation import (  # noqa: E402
    AngryBirdGateCheck,
    AngryBirdUnit,
    CreationRequest,
    DecisionContext,
    MarketSnapshot,
    Tier,
    Vote,
)
from bb_foundation.angrybird import FACT_ANGRY_CREATION  # noqa: E402

PARAMS = {
    "min_council_approval": 0.80,
    "require_vitals_stable": True,
    "require_positive_balance": True,
}


def votes(approve: int, reject: int = 0, veto: bool = False) -> tuple[Vote, ...]:
    result = [Vote(f"a{i}", True, 0.9, "ok") for i in range(approve)]
    result += [Vote(f"r{i}", False, 0.9, "no", veto=veto and i == 0) for i in range(reject)]
    return tuple(result)


def show(title: str, request: CreationRequest) -> None:
    ctx = DecisionContext(
        cycle_id="p3", now_ms=1_000,
        snapshot=MarketSnapshot("BTCUSDT", "demo", 100_000.0, 999),
        facts={FACT_ANGRY_CREATION: request},
    )
    result = AngryBirdGateCheck()(ctx, PARAMS)
    mark = "✅ مجاز" if result.ok else "⛔ مسدود"
    print(f"{title}: {mark} — {result.detail or 'شرایط کامل'}")


def main() -> None:
    show("حیات پایدار + تراز مثبت + ۴/۵ رأی", CreationRequest(True, True, votes(4, 1)))
    show("حیات پایدار + تراز مثبت + ۳/۴ رأی", CreationRequest(True, True, votes(3, 1)))
    show("حیات ناپایدار + ۵/۵ رأی", CreationRequest(False, True, votes(5)))
    show("تراز منفی + ۵/۵ رأی", CreationRequest(True, False, votes(5)))
    show("وتو در کنار ۴/۵ رأی", CreationRequest(True, True, votes(4, 1, veto=True)))

    unit = AngryBirdUnit("ab-1").attach(Tier.PEER).attach(Tier.SUPERIOR)
    print(f"انگری‌برد پس از خلق: طبقه={unit.attached_tier.value}، حق معامله={unit.can_trade}")


if __name__ == "__main__":
    main()
