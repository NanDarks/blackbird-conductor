"""هستهٔ اجرای قانون.

هسته خودش هیچ سیاستی نمی‌داند. فقط:
1. قواعد فعال را از قانون می‌گیرد،
2. برای هر قاعده مجری (Check) دارد،
3. نتیجه‌ها را جمع می‌زند.

اگر مجری یک قاعده غایب باشد، هسته بالا نمی‌آید (fail-closed در زمان boot).
"""

from __future__ import annotations

from typing import Any, Callable, Mapping, Protocol, Sequence

from .contracts import (
    CheckResult,
    DecisionContext,
    Phase,
    ReasonCode,
    Severity,
    Verdict,
)
from .errors import ConstitutionError
from .rulebook import Rule, RuleBook

CheckFn = Callable[[DecisionContext, Mapping[str, Any]], CheckResult]


class Check(Protocol):
    """مجری یک قاعده. شناسهٔ آن باید دقیقاً با شناسهٔ قاعده یکی باشد."""
    rule_id: str

    def __call__(self, ctx: DecisionContext, params: Mapping[str, Any]) -> CheckResult: ...


class Kernel:
    """تک‌نقطهٔ اجرای قواعد برای همهٔ مسیرها (lifecycle، cores، backtest)."""

    def __init__(self, book: RuleBook, checks: Sequence[Check]) -> None:
        self._book = book
        self._checks: dict[str, Check] = {}
        for check in checks:
            rule_id = getattr(check, "rule_id", None)
            if not isinstance(rule_id, str) or not rule_id:
                raise ConstitutionError("مجری بدون rule_id ثبت نمی‌شود")
            if rule_id in self._checks:
                raise ConstitutionError(f"دو مجری برای یک قاعده: {rule_id}")
            self._checks[rule_id] = check

        active = {r.id for r in book.rules if r.active}
        missing = sorted(active - set(self._checks))
        orphan = sorted(set(self._checks) - active)
        if missing:
            raise ConstitutionError("قاعدهٔ بدون مجری: " + ", ".join(missing))
        if orphan:
            raise ConstitutionError("مجری بدون قاعده در قانون: " + ", ".join(orphan))

    @property
    def book(self) -> RuleBook:
        return self._book

    def evaluate(
        self,
        ctx: DecisionContext,
        phases: tuple[Phase, ...] | None = None,
    ) -> Verdict:
        results: list[CheckResult] = []
        for rule in self._book.rules:
            if not rule.active:
                continue
            if phases is not None and rule.phase not in phases:
                continue
            results.append(self._apply(rule, ctx))

        if not results:
            results.append(
                CheckResult(
                    rule_id="GOV-NONE",
                    ok=False,
                    reason_code=ReasonCode.GOV_NO_RULES.value,
                    detail="هیچ قاعده‌ای برای اجرا پیدا نشد",
                    severity=Severity.HALT,
                )
            )
        return Verdict(tuple(results))

    def _apply(self, rule: Rule, ctx: DecisionContext) -> CheckResult:
        if rule.status == "disputed":
            return CheckResult(
                rule_id=rule.id,
                ok=False,
                reason_code=ReasonCode.GOV_RULE_DISPUTED.value,
                detail="قاعده در وضعیت اختلاف است؛ تا تصویب، اقدامی مجاز نیست",
                severity=Severity.HALT,
                observed={"status": rule.status},
            )

        try:
            result = self._checks[rule.id](ctx, rule.param_values())
        except KeyError as exc:
            return CheckResult(
                rule_id=rule.id,
                ok=False,
                reason_code=ReasonCode.GOV_MISSING_PARAM.value,
                detail=f"پارامتر غایب: {exc}",
                severity=Severity.HALT,
            )
        except Exception as exc:  # noqa: BLE001 — هر خطای مجری = وتو
            return CheckResult(
                rule_id=rule.id,
                ok=False,
                reason_code=ReasonCode.GOV_RULE_ERROR.value,
                detail=f"{type(exc).__name__}: {exc}",
                severity=Severity.HALT,
            )

        if not isinstance(result, CheckResult):
            return CheckResult(
                rule_id=rule.id,
                ok=False,
                reason_code=ReasonCode.GOV_RULE_ERROR.value,
                detail="مجری نتیجهٔ معتبر برنگرداند",
                severity=Severity.HALT,
            )

        if result.rule_id != rule.id:
            return CheckResult(
                rule_id=rule.id,
                ok=False,
                reason_code=ReasonCode.GOV_RULE_ERROR.value,
                detail=f"مجری برای {result.rule_id} نتیجه داد، نه {rule.id}",
                severity=Severity.HALT,
            )

        observed = dict(result.observed)
        observed.setdefault("status", rule.status)

        if result.ok and rule.status == "draft":
            return CheckResult(
                rule_id=rule.id,
                ok=False,
                reason_code=ReasonCode.GOV_RULE_DRAFT.value,
                detail="قاعده هنوز ratified نشده؛ رفتار بر پایهٔ پیش‌نویس مجاز نیست",
                severity=Severity.REJECT,
                observed=observed,
            )

        return CheckResult(
            rule_id=result.rule_id,
            ok=result.ok,
            reason_code=result.reason_code,
            detail=result.detail,
            severity=rule.on_fail,
            observed=observed,
        )
