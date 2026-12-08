"""اصل P1 در عمل — سه سؤال، سه پاسخ.

  python3 examples/demo_economy.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bb_foundation import DecisionContext, MarketSnapshot  # noqa: E402
from bb_foundation.economy import (  # noqa: E402
    FACT_ECONOMY,
    FACT_MODEL_REQUESTS,
    EconomyState,
    ModelRequest,
    Service,
)
from bb_foundation.economy_checks import CostPolicyCheck, ModelPolicyCheck  # noqa: E402

COST = {"free_tier_only": True, "allow_when_self_funded": True}
AI = {"allowed_reasons": ("harm_avoidance", "profit_multiplier"),
      "min_value_multiplier": 2.0, "require_fallback": True}


def ctx(facts):
    return DecisionContext(
        cycle_id="demo", now_ms=1_000,
        snapshot=MarketSnapshot("BTCUSDT", "demo", 100_000.0, 999),
        facts=facts,
    )


def show(title, result):
    mark = "✅ مجاز" if result.ok else "⛔ مسدود"
    detail = result.detail or "بدون تخلف"
    print(f"{title}: {mark} — {detail}")


def main() -> None:
    broke = EconomyState(0.0, (Service("premium-api", 20.0, free_tier=False),))
    funded = EconomyState(500.0, (Service("premium-api", 20.0, free_tier=False),))
    free = EconomyState(0.0, (Service("public-data", 0.0, free_tier=True),))

    print("۱) هزینه‌ها")
    show("   سرویس پولی، درآمد صفر", CostPolicyCheck()(ctx({FACT_ECONOMY: broke}), COST))
    show("   سرویس رایگان، درآمد صفر", CostPolicyCheck()(ctx({FACT_ECONOMY: free}), COST))
    show("   سرویس پولی، درآمد ۵۰۰$", CostPolicyCheck()(ctx({FACT_ECONOMY: funded}), COST))

    print("۲) هوشواره‌ها")
    cases = [
        ("بدون دلیل", ModelRequest("gpt", "signal", "چون حالش خوب بود", 5.0, "rules")),
        ("سود ۱.۵ برابر", ModelRequest("gpt", "signal", "profit_multiplier", 1.5, "rules")),
        ("سود ۲ برابر بدون جایگزین", ModelRequest("gpt", "signal", "profit_multiplier", 2.0, "")),
        ("جلوگیری از آسیب + جایگزین", ModelRequest("gpt", "incident", "harm_avoidance", 1.0, "rules")),
        ("سود ۲ برابر + جایگزین", ModelRequest("gpt", "signal", "profit_multiplier", 2.0, "rules")),
    ]
    for title, request in cases:
        show(f"   {title}", ModelPolicyCheck()(ctx({FACT_MODEL_REQUESTS: [request]}), AI))

    print("۳) اقتصاد اعلام‌نشده")
    show("   بدون EconomyState", CostPolicyCheck()(ctx({}), COST))


if __name__ == "__main__":
    main()
