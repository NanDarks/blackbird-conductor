"""مجری‌های اصل P1 — خودکفایی و دروازهٔ هوشواره.

این‌ها قاعده نمی‌سازند؛ فقط قانونِ داده‌شده را روی وضعیت واقعی اجرا می‌کنند.
"""

from __future__ import annotations

from typing import Any, Mapping

from .contracts import CheckResult, DecisionContext
from .economy import (
    FACT_ECONOMY,
    FACT_MODEL_REQUESTS,
    EconomyState,
    ModelRequest,
    cost_violations,
    model_violations,
)


class CostPolicyCheck:
    """GOV-COST-001 — تا خودکفایی، فقط سرویس رایگان."""

    rule_id = "GOV-COST-001"

    def __call__(self, ctx: DecisionContext, params: Mapping[str, Any]) -> CheckResult:
        state = ctx.facts.get(FACT_ECONOMY)
        if state is None:
            return CheckResult(
                rule_id=self.rule_id,
                ok=False,
                reason_code="SELF_COST",
                detail="وضعیت اقتصادی اعلام نشده؛ هزینهٔ ناشناخته مجاز نیست",
            )
        if not isinstance(state, EconomyState):
            return CheckResult(
                rule_id=self.rule_id,
                ok=False,
                reason_code="SELF_COST",
                detail="وضعیت اقتصادی از نوع EconomyState نیست",
            )

        violations = cost_violations(
            state,
            free_tier_only=bool(params["free_tier_only"]),
            allow_when_self_funded=bool(params["allow_when_self_funded"]),
        )
        return CheckResult(
            rule_id=self.rule_id,
            ok=not violations,
            reason_code="SELF_COST",
            detail="; ".join(violations),
            observed={"self_funded": state.self_funded, "monthly_cost_usd": state.monthly_cost_usd},
        )


class ModelPolicyCheck:
    """GOV-AI-001 — هوشواره فقط با دلیل موجه و مسیر جایگزین."""

    rule_id = "GOV-AI-001"

    def __call__(self, ctx: DecisionContext, params: Mapping[str, Any]) -> CheckResult:
        raw = ctx.facts.get(FACT_MODEL_REQUESTS, ())
        if raw is None:
            return CheckResult(
                rule_id=self.rule_id,
                ok=False,
                reason_code="SELF_AI",
                detail="درخواست هوشواره اعلام نشده (None)؛ ابهام = مجاز نیست",
            )
        if not isinstance(raw, (list, tuple)):
            return CheckResult(
                rule_id=self.rule_id,
                ok=False,
                reason_code="SELF_AI",
                detail="فهرست درخواست‌های هوشواره باید list یا tuple باشد",
            )

        requests: list[ModelRequest] = []
        for item in raw:
            if isinstance(item, ModelRequest):
                requests.append(item)
            elif isinstance(item, Mapping):
                requests.append(
                    ModelRequest(
                        model=str(item.get("model", "?")),
                        purpose=str(item.get("purpose", "?")),
                        reason=str(item.get("reason", "")),
                        expected_value_multiplier=float(item.get("expected_value_multiplier", 1.0)),
                        deterministic_fallback=str(item.get("deterministic_fallback", "")),
                    )
                )
            else:
                return CheckResult(
                    rule_id=self.rule_id,
                    ok=False,
                    reason_code="SELF_AI",
                    detail=f"درخواست نامعتبر: {item!r}",
                )

        violations = model_violations(
            requests,
            allowed_reasons=tuple(str(r) for r in params["allowed_reasons"]),
            min_value_multiplier=float(params["min_value_multiplier"]),
            require_fallback=bool(params["require_fallback"]),
        )
        return CheckResult(
            rule_id=self.rule_id,
            ok=not violations,
            reason_code="SELF_AI",
            detail="; ".join(violations),
            observed={"requests": len(requests), "violations": len(violations)},
        )
