"""اقتصاد سیستم — خودکفایی، هزینه، و دروازهٔ هوشواره‌ها.

اصل P1:
- تا وقتی سیستم هزینهٔ خودش را از درآمد خودش نمی‌دهد، فقط سرویس رایگان.
- هوشواره (مدل) فقط وقتی وارد می‌شود که نبودش آسیب بزند یا سودش دست‌کم دو برابر باشد.
- هر فراخوانی هوشواره باید مسیر قاعده‌محور جایگزین داشته باشد (وابستگی ممنوع).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

FACT_ECONOMY = "economy"
FACT_MODEL_REQUESTS = "model_requests"

HARM_AVOIDANCE = "harm_avoidance"
PROFIT_MULTIPLIER = "profit_multiplier"
ALLOWED_REASONS = (HARM_AVOIDANCE, PROFIT_MULTIPLIER)


@dataclass(frozen=True)
class Service:
    """یک سرویس بیرونی. بدون هزینهٔ صریح، سرویس وجود ندارد."""
    name: str
    monthly_cost_usd: float = 0.0
    free_tier: bool = True
    purpose: str = ""

    @property
    def paid(self) -> bool:
        return self.monthly_cost_usd > 0


@dataclass(frozen=True)
class EconomyState:
    """عکس اقتصادی سیستم در لحظهٔ تصمیم."""
    monthly_revenue_usd: float = 0.0
    services: tuple[Service, ...] = ()

    @property
    def monthly_cost_usd(self) -> float:
        return sum(s.monthly_cost_usd for s in self.services)

    @property
    def self_funded(self) -> bool:
        return self.monthly_revenue_usd >= self.monthly_cost_usd

    @property
    def paid_services(self) -> tuple[Service, ...]:
        return tuple(s for s in self.services if s.paid)


@dataclass(frozen=True)
class ModelRequest:
    """درخواست فراخوانی هوشواره. بدون دلیل و جایگزین، درخواست نیست."""
    model: str
    purpose: str
    reason: str
    expected_value_multiplier: float = 1.0
    deterministic_fallback: str = ""


def cost_violations(
    state: EconomyState,
    *,
    free_tier_only: bool,
    allow_when_self_funded: bool,
) -> tuple[str, ...]:
    """سرویس پولی در حالت غیرخودکفا = تخلف."""
    paid = state.paid_services
    if not paid:
        return ()
    if not free_tier_only:
        return ()
    if allow_when_self_funded and state.self_funded:
        return ()
    return tuple(
        f"{s.name} ({s.monthly_cost_usd:g}$/ماه) — درآمد {state.monthly_revenue_usd:g}$"
        for s in paid
    )


def model_violations(
    requests: Sequence[ModelRequest],
    *,
    allowed_reasons: Sequence[str],
    min_value_multiplier: float,
    require_fallback: bool,
) -> tuple[str, ...]:
    violations: list[str] = []
    for request in requests:
        label = f"{request.model}/{request.purpose}"
        if request.reason not in allowed_reasons:
            violations.append(f"{label}: دلیل نامعتبر {request.reason!r}")
        elif request.reason == PROFIT_MULTIPLIER and request.expected_value_multiplier < min_value_multiplier:
            violations.append(
                f"{label}: سود {request.expected_value_multiplier:g}x کمتر از حد {min_value_multiplier:g}x"
            )
        if require_fallback and not request.deterministic_fallback:
            violations.append(f"{label}: مسیر قاعده‌محور جایگزین ندارد")
    return tuple(violations)
