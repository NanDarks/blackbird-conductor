"""انگری‌برد — هستهٔ کوچک و چابک، اما فقط بعد از اجازهٔ شورا.

P3:
- ساخت انگری‌برد تا تثبیت علائم حیات و تراز عملکردی مثبت، ممنوع است.
- حداقل ۸۰٪ تأیید شورای عالی لازم است؛ وتو یا رأی تکراری، درخواست را باطل می‌کند.
- انگری‌برد بین دو طبقه حرکت می‌کند (به هر طبقه می‌تواند وصل شود) اما هنوز حق معامله ندارد.
- «دیدن نوع دیگر» یک توانایی است، نه مجوز؛ مجوز ورود در فازهای بعدی و با شوراست.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Sequence

from .contracts import Vote
from .life import Tier

FACT_ANGRY_CREATION = "angrybird_creation"

MODE_OBSERVER = "observer"


@dataclass(frozen=True)
class CreationRequest:
    """درخواست ساخت انگری‌برد. شرایط، اعلام‌شده و قابل‌سنجش‌اند."""
    vitals_stable: bool
    performance_positive: bool
    votes: tuple[Vote, ...] = ()


@dataclass(frozen=True)
class CreationDecision:
    allowed: bool
    approval: float
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class AngryBirdUnit:
    """هستهٔ چابک. در حالت ناظر متولد می‌شود و حق معامله ندارد."""
    id: str
    attached_tier: Tier | None = None
    can_trade: bool = False
    mode: str = MODE_OBSERVER

    def attach(self, tier: Tier) -> "AngryBirdUnit":
        """حرکت بین دو طبقه: فقط جای اتصال عوض می‌شود، نه اختیارات."""
        return replace(self, attached_tier=tier)


def evaluate_creation(
    request: CreationRequest,
    *,
    min_council_approval: float,
    require_vitals_stable: bool,
    require_positive_balance: bool,
) -> CreationDecision:
    reasons: list[str] = []

    if require_vitals_stable and not request.vitals_stable:
        reasons.append("علائم حیات تثبیت نشده")
    if require_positive_balance and not request.performance_positive:
        reasons.append("تراز عملکردی مثبت نیست")

    votes: Sequence[Vote] = request.votes
    members = [v.member for v in votes]
    if not votes:
        reasons.append("رأی شورای عالی ثبت نشده")
        approval = 0.0
    else:
        if len(members) != len(set(members)):
            reasons.append("رأی تکراری از یک عضو")
        if any(v.veto for v in votes):
            reasons.append("وتوی عضو شورا")
        approvals = len([v for v in votes if v.approve and not v.veto])
        approval = approvals / len(votes)
        if approval < min_council_approval:
            reasons.append(
                f"تأیید {approval:.0%} کمتر از حد {min_council_approval:.0%}"
            )

    return CreationDecision(allowed=not reasons, approval=approval, reasons=tuple(reasons))
