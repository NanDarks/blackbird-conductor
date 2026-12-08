"""مجری‌های اصل P2 — توپولوژی سه‌طبقه، اقتدار دلفین، مهار خطا."""

from __future__ import annotations

from typing import Any, Mapping

from .contracts import CheckResult, DecisionContext
from .life import (
    FACT_CORE_REPORTS,
    FACT_LIFE,
    FACT_TOPOLOGY,
    CoreReport,
    LifeState,
    Topology,
)


class TopologyCheck:
    """GOV-TOPO-001 — دقیقاً دو هم‌سطح و یک مافوق."""

    rule_id = "GOV-TOPO-001"

    def __call__(self, ctx: DecisionContext, params: Mapping[str, Any]) -> CheckResult:
        topology = ctx.facts.get(FACT_TOPOLOGY)
        if topology is None:
            return CheckResult(
                rule_id=self.rule_id,
                ok=False,
                reason_code="LIFE_TOPO",
                detail="توپولوژی اعلام نشده؛ ساختار ناشناخته = مجاز نیست",
            )
        if not isinstance(topology, Topology):
            return CheckResult(
                rule_id=self.rule_id,
                ok=False,
                reason_code="LIFE_TOPO",
                detail="توپولوژی از نوع Topology نیست",
            )
        problems = topology.problems()
        return CheckResult(
            rule_id=self.rule_id,
            ok=not problems,
            reason_code="LIFE_TOPO",
            detail="; ".join(problems),
            observed={"peers": len(topology.peers), "superior": topology.superior.id},
        )


class DolphinAuthorityCheck:
    """GOV-DOLPHIN-001 — هستهٔ خوابیده حق اقدام ندارد."""

    rule_id = "GOV-DOLPHIN-001"

    def __call__(self, ctx: DecisionContext, params: Mapping[str, Any]) -> CheckResult:
        state = ctx.facts.get(FACT_LIFE)
        if state is None:
            return CheckResult(
                rule_id=self.rule_id,
                ok=False,
                reason_code="LIFE_UNKNOWN",
                detail="وضعیت حیات اعلام نشده؛ ناشناخته = مجاز نیست",
            )
        if not isinstance(state, LifeState):
            return CheckResult(
                rule_id=self.rule_id,
                ok=False,
                reason_code="LIFE_UNKNOWN",
                detail="وضعیت حیات از نوع LifeState نیست",
            )
        return CheckResult(
            rule_id=self.rule_id,
            ok=state is LifeState.ALIVE,
            reason_code="LIFE_HIBERNATED",
            detail="" if state is LifeState.ALIVE else "دلفین سیستم را خوابانده است",
            observed={"life": state.value},
        )


class IsolationCheck:
    """GOV-ISO-001 — خطای یک هسته باید مهار شود، نه پخش."""

    rule_id = "GOV-ISO-001"

    def __call__(self, ctx: DecisionContext, params: Mapping[str, Any]) -> CheckResult:
        reports = ctx.facts.get(FACT_CORE_REPORTS)
        if reports is None:
            return CheckResult(
                rule_id=self.rule_id,
                ok=False,
                reason_code="LIFE_UNREPORTED",
                detail="گزارش هسته‌ها اعلام نشده؛ وضعیت ناشناخته = مجاز نیست",
            )
        if not isinstance(reports, (list, tuple)):
            return CheckResult(
                rule_id=self.rule_id,
                ok=False,
                reason_code="LIFE_UNREPORTED",
                detail="گزارش هسته‌ها باید list یا tuple باشد",
            )

        leaks: list[str] = []
        for report in reports:
            if not isinstance(report, CoreReport):
                return CheckResult(
                    rule_id=self.rule_id,
                    ok=False,
                    reason_code="LIFE_UNREPORTED",
                    detail=f"گزارش نامعتبر: {report!r}",
                )
            if not report.ok and not report.contained:
                leaks.append(report.core_id)

        return CheckResult(
            rule_id=self.rule_id,
            ok=not leaks,
            reason_code="LIFE_LEAK",
            detail="خطای مهارنشده: " + ", ".join(leaks) if leaks else "",
            observed={"reports": len(reports), "leaks": len(leaks)},
        )
