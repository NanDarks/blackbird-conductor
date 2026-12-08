"""شورا: چند رأی مستقل، یک آستانه، و وتوی غیرقابل‌دور زدن.

شورا خودش قاعده نمی‌سازد؛ آستانه را از قانون می‌خواند.
"""

from __future__ import annotations

from typing import Any, Mapping

from .contracts import CheckResult, DecisionContext, ReasonCode
from .errors import MissingParam, MissingRule
from .rulebook import RuleBook

QUORUM_RULE_ID = "GOV-QUORUM"


class CouncilCheck:
    """مجری قاعدهٔ حد نصاب. اگر پیشنهادی نباشد، رأی لازم نیست."""

    rule_id = QUORUM_RULE_ID

    def __call__(self, ctx: DecisionContext, params: Mapping[str, Any]) -> CheckResult:
        if ctx.proposal is None:
            return CheckResult(rule_id=self.rule_id, ok=True, detail="پیشنهادی برای رأی‌گیری نیست")

        min_approve = params["min_approve"]
        require_zero_vetoes = params["require_zero_vetoes"]

        members = [v.member for v in ctx.votes]
        duplicates = sorted({m for m in members if members.count(m) > 1})
        if duplicates:
            return CheckResult(
                rule_id=self.rule_id,
                ok=False,
                reason_code=ReasonCode.GOV_NO_QUORUM.value,
                detail="رأی تکراری از یک عضو: " + ", ".join(duplicates),
            )

        vetoes = [v for v in ctx.votes if v.veto]
        if require_zero_vetoes and vetoes:
            return CheckResult(
                rule_id=self.rule_id,
                ok=False,
                reason_code=ReasonCode.GOV_VETO.value,
                detail="وتو از: " + ", ".join(v.member for v in vetoes),
            )

        approvals = [v for v in ctx.votes if v.approve and not v.veto]
        if len(approvals) < min_approve:
            return CheckResult(
                rule_id=self.rule_id,
                ok=False,
                reason_code=ReasonCode.GOV_NO_QUORUM.value,
                detail=f"تأیید {len(approvals)} از حد نصاب {min_approve} کمتر است",
            )

        return CheckResult(
            rule_id=self.rule_id,
            ok=True,
            detail=f"{len(approvals)} تأیید، {len(vetoes)} وتو",
            observed={"approvals": len(approvals), "vetoes": len(vetoes)},
        )


class Council:
    """لایهٔ نازک روی قانون: رأی‌ها را می‌گیرد، حد نصاب را از قانون می‌خواند."""

    def __init__(self, book: RuleBook) -> None:
        self._book = book
        self._check = CouncilCheck()

    def required_votes(self) -> int:
        value = self._book.param(QUORUM_RULE_ID, "min_approve")
        return int(value)

    def decide(self, ctx: DecisionContext) -> CheckResult:
        try:
            params = self._book.params(QUORUM_RULE_ID)
        except MissingRule as exc:
            return CheckResult(
                rule_id=QUORUM_RULE_ID,
                ok=False,
                reason_code=ReasonCode.GOV_NO_QUORUM.value,
                detail=f"قاعدهٔ حد نصاب وجود ندارد: {exc}",
            )
        try:
            return self._check(ctx, params)
        except MissingParam as exc:
            return CheckResult(
                rule_id=QUORUM_RULE_ID,
                ok=False,
                reason_code=ReasonCode.GOV_MISSING_PARAM.value,
                detail=str(exc),
            )
