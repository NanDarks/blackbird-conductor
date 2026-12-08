"""قراردادهای داده — زبان مشترک همهٔ ماژول‌ها.

هیچ ماژول اجازه ندارد دیکشنری خودساخته رد و بدل کند.
هر عبور از مرز، یک dataclass از این فایل است.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping


class Side(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class Phase(str, Enum):
    """مرحله‌ای که یک قاعده در آن اجرا می‌شود."""
    DATA = "data"
    RISK = "risk"
    GOVERNANCE = "governance"
    SIZING = "sizing"
    EXECUTION = "execution"


class Action(str, Enum):
    TRADE = "TRADE"
    NO_TRADE = "NO_TRADE"
    HALT = "HALT"


class Severity(str, Enum):
    """نتیجهٔ شکست یک قاعده: هشدار / رد معامله / توقف کامل."""
    WARN = "warn"
    REJECT = "reject"
    HALT = "halt"


SEVERITY_RANK = {Severity.WARN: 0, Severity.REJECT: 1, Severity.HALT: 2}


class ReasonCode(str, Enum):
    """کدهای ثابت دلیل. متن آزاد ممنوع است؛ هر رویداد باید کد داشته باشد."""
    GOV_NO_RULES = "GOV_NO_RULES"
    GOV_RULE_ERROR = "GOV_RULE_ERROR"
    GOV_MISSING_PARAM = "GOV_MISSING_PARAM"
    GOV_RULE_DRAFT = "GOV_RULE_DRAFT"
    GOV_RULE_DISPUTED = "GOV_RULE_DISPUTED"
    GOV_NO_QUORUM = "GOV_NO_QUORUM"
    GOV_VETO = "GOV_VETO"
    SELF_COST = "SELF_COST"
    SELF_AI = "SELF_AI"
    LIFE_TOPO = "LIFE_TOPO"
    LIFE_UNKNOWN = "LIFE_UNKNOWN"
    LIFE_HIBERNATED = "LIFE_HIBERNATED"
    LIFE_UNREPORTED = "LIFE_UNREPORTED"
    LIFE_LEAK = "LIFE_LEAK"
    ANGRY_NOT_READY = "ANGRY_NOT_READY"
    EXEC_NOT_APPROVED = "EXEC_NOT_APPROVED"
    EXEC_DUPLICATE = "EXEC_DUPLICATE"


def canonical_json(value: Any) -> str:
    """JSON پایدار و قابل هش: کلیدها مرتب، بدون فاصلهٔ اضافه."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class MarketSnapshot:
    """یک عکس لحظه‌ای از بازار. بدون منبع و زمان، داده نیست."""
    symbol: str
    source: str
    price: float | None = None
    observed_at_ms: int | None = None
    extra: Mapping[str, Any] = field(default_factory=dict)

    @property
    def complete(self) -> bool:
        return self.price is not None and self.observed_at_ms is not None and bool(self.source)

    def age_ms(self, now_ms: int) -> int | None:
        if self.observed_at_ms is None:
            return None
        return now_ms - self.observed_at_ms

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "source": self.source,
            "price": self.price,
            "observed_at_ms": self.observed_at_ms,
            "extra": dict(self.extra),
        }


@dataclass(frozen=True)
class Proposal:
    """پیشنهاد استراتژی. فقط پیشنهاد است؛ حق سایز، وتو یا سفارش ندارد."""
    symbol: str
    side: Side
    entry: float
    stop: float
    target: float
    confidence: float
    rationale: str
    strategy_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "side": self.side.value,
            "entry": self.entry,
            "stop": self.stop,
            "target": self.target,
            "confidence": self.confidence,
            "rationale": self.rationale,
            "strategy_id": self.strategy_id,
        }


@dataclass(frozen=True)
class Vote:
    """رأی یک عضو شورا. مستقل است؛ تکرار نام = رأی نامعتبر."""
    member: str
    approve: bool
    confidence: float
    rationale: str
    veto: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "member": self.member,
            "approve": self.approve,
            "confidence": self.confidence,
            "rationale": self.rationale,
            "veto": self.veto,
        }


@dataclass(frozen=True)
class DecisionContext:
    """همهٔ چیزی که یک قاعده برای قضاوت می‌بیند — و نه بیشتر."""
    cycle_id: str
    now_ms: int
    snapshot: MarketSnapshot
    facts: Mapping[str, Any] = field(default_factory=dict)
    proposal: Proposal | None = None
    votes: tuple[Vote, ...] = ()

    def payload(self) -> dict[str, Any]:
        return {
            "now_ms": self.now_ms,
            "snapshot": self.snapshot.to_dict(),
            "facts": dict(self.facts),
            "proposal": self.proposal.to_dict() if self.proposal else None,
            "votes": [v.to_dict() for v in self.votes],
        }

    def digest(self) -> str:
        """اثر انگشت ورودی‌ها: برای replay و اتصال سفارش به تصمیم."""
        return sha256_hex(canonical_json(self.payload()))


@dataclass(frozen=True)
class CheckResult:
    """نتیجهٔ اجرای یک قاعده."""
    rule_id: str
    ok: bool
    reason_code: str = ""
    detail: str = ""
    severity: Severity = Severity.REJECT
    observed: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Verdict:
    """نتیجهٔ جمعی قواعد. تصمیم، حاصل بیشینهٔ شدت شکست‌هاست."""
    results: tuple[CheckResult, ...]

    @property
    def failed(self) -> tuple[CheckResult, ...]:
        return tuple(r for r in self.results if not r.ok)

    @property
    def blocking(self) -> tuple[CheckResult, ...]:
        return tuple(r for r in self.failed if r.severity is not Severity.WARN)

    @property
    def rule_ids(self) -> tuple[str, ...]:
        return tuple(r.rule_id for r in self.results)

    @property
    def reason_codes(self) -> tuple[str, ...]:
        seen: list[str] = []
        for r in self.blocking:
            if r.reason_code and r.reason_code not in seen:
                seen.append(r.reason_code)
        return tuple(seen)

    @property
    def action(self) -> Action:
        if not self.blocking:
            return Action.TRADE
        worst = max(self.blocking, key=lambda r: SEVERITY_RANK[r.severity])
        return Action.HALT if worst.severity is Severity.HALT else Action.NO_TRADE


@dataclass(frozen=True)
class Decision:
    """تصمیم نهایی یک چرخه. بدون این ساختار، هیچ سفارشی ساخته نمی‌شود."""
    cycle_id: str
    action: Action
    reason_codes: tuple[str, ...]
    rule_ids: tuple[str, ...]
    digest: str
    journal_ref: str = ""

    @property
    def allowed(self) -> bool:
        return self.action is Action.TRADE
