"""خط لولهٔ واحد تصمیم.

هر مسیر اجرا (lifecycle، cores، backtest) فقط باید از این‌جا عبور کند:
داده → قواعد → تصمیم → دفتر.

هیچ ماژولی اجازه ندارد این خط را دور بزند؛ سفارش فقط از دروازهٔ اجرا رد می‌شود.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Sequence

from .contracts import Action, Decision, DecisionContext, Phase, Verdict
from .council import QUORUM_RULE_ID, CouncilCheck
from .errors import ConstitutionError, MissingRule
from .journal import HashChainJournal
from .kernel import Check, Kernel
from .rulebook import RuleBook


@dataclass(frozen=True)
class CycleResult:
    decision: Decision
    verdict: Verdict


class Pipeline:
    """یک قانون، یک هسته، یک دفتر — برای همهٔ ران‌تایم‌ها."""

    def __init__(
        self,
        book: RuleBook,
        checks: Sequence[Check],
        journal: HashChainJournal | None = None,
        require_council: bool = True,
    ) -> None:
        if require_council:
            try:
                book.rule(QUORUM_RULE_ID)
            except MissingRule as exc:
                raise ConstitutionError(
                    f"قانون بدون قاعدهٔ حد نصاب ({QUORUM_RULE_ID}) اجازهٔ تصمیم ندارد"
                ) from exc
            checks = [*checks, CouncilCheck()]
        self._book = book
        self._kernel = Kernel(book, checks)
        self._journal = journal or HashChainJournal()

    @property
    def book(self) -> RuleBook:
        return self._book

    @property
    def journal(self) -> HashChainJournal:
        return self._journal

    def evaluate(self, ctx: DecisionContext, phases: tuple[Phase, ...] | None = None) -> CycleResult:
        verdict = self._kernel.evaluate(ctx, phases)
        decision = Decision(
            cycle_id=ctx.cycle_id,
            action=verdict.action,
            reason_codes=verdict.reason_codes,
            rule_ids=verdict.rule_ids,
            digest=ctx.digest(),
        )
        record = self._journal.append(
            {
                "kind": "decision",
                "cycle_id": decision.cycle_id,
                "action": decision.action.value,
                "reason_codes": list(decision.reason_codes),
                "rule_ids": list(decision.rule_ids),
                "digest": decision.digest,
                "version": self._book.version,
                "results": [asdict(r) for r in verdict.results],
            }
        )
        return CycleResult(
            decision=Decision(
                cycle_id=decision.cycle_id,
                action=decision.action,
                reason_codes=decision.reason_codes,
                rule_ids=decision.rule_ids,
                digest=decision.digest,
                journal_ref=str(record.seq),
            ),
            verdict=verdict,
        )

    def run(self, ctx: DecisionContext, phases: tuple[Phase, ...] | None = None) -> Decision:
        return self.evaluate(ctx, phases).decision


__all__ = ["Action", "CycleResult", "Pipeline"]
