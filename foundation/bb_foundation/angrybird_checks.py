"""مجری اصل P3 — دروازهٔ ساخت انگری‌برد."""

from __future__ import annotations

from typing import Any, Mapping

from .angrybird import FACT_ANGRY_CREATION, CreationRequest, evaluate_creation
from .contracts import CheckResult, DecisionContext


class AngryBirdGateCheck:
    """GOV-ANGRY-001 — بدون حیات تثبیت‌شده و ۸۰٪ تأیید، ساخت ممنوع."""

    rule_id = "GOV-ANGRY-001"

    def __call__(self, ctx: DecisionContext, params: Mapping[str, Any]) -> CheckResult:
        request = ctx.facts.get(FACT_ANGRY_CREATION)
        if request is None:
            # درخواستی برای ساخت نیست؛ این قاعده چیزی برای وتو ندارد.
            return CheckResult(
                rule_id=self.rule_id,
                ok=True,
                detail="درخواست ساخت انگری‌برد مطرح نیست",
                observed={"requested": False},
            )
        if not isinstance(request, CreationRequest):
            return CheckResult(
                rule_id=self.rule_id,
                ok=False,
                reason_code="ANGRY_NOT_READY",
                detail="درخواست ساخت از نوع CreationRequest نیست",
            )

        decision = evaluate_creation(
            request,
            min_council_approval=float(params["min_council_approval"]),
            require_vitals_stable=bool(params["require_vitals_stable"]),
            require_positive_balance=bool(params["require_positive_balance"]),
        )
        return CheckResult(
            rule_id=self.rule_id,
            ok=decision.allowed,
            reason_code="ANGRY_NOT_READY",
            detail="; ".join(decision.reasons),
            observed={"approval": decision.approval, "requested": True},
        )
