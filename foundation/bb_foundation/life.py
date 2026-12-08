"""حیات سیستم — سه‌طبقه: دو هستهٔ هم‌سطح و یک دلفین مافوق.

P2:
- دو هستهٔ هم‌سطح (Peer) که هر کدام مستقل کار می‌کنند.
- یک هستهٔ مافوق (Dolphin) که فقط نگهبان علائم حیات است و می‌تواند بخواباند.
- خطای یک هم‌سطح، هم‌سطح دیگر را متوقف نمی‌کند.
- هستهٔ خوابیده اجازهٔ هیچ اقدامی ندارد؛ بیدارکردن فقط با ثبت دلیل.

عدد و آستانهٔ خواب در این فایل نیست؛ این‌ها مکانیزم‌اند، نه سیاست.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol, Sequence

from .contracts import DecisionContext
from .errors import ConstitutionError
from .journal import HashChainJournal

FACT_TOPOLOGY = "topology"
FACT_LIFE = "life"
FACT_CORE_REPORTS = "core_reports"

PEER_COUNT = 2


class Tier(str, Enum):
    PEER = "peer"
    SUPERIOR = "superior"


class LifeState(str, Enum):
    ALIVE = "alive"
    HIBERNATED = "hibernated"


@dataclass(frozen=True)
class CoreSpec:
    id: str
    tier: Tier


@dataclass(frozen=True)
class Topology:
    """ساختار رسمی: دقیقاً دو هم‌سطح و یک مافوق."""
    peers: tuple[CoreSpec, ...]
    superior: CoreSpec

    def problems(self) -> tuple[str, ...]:
        issues: list[str] = []
        if len(self.peers) != PEER_COUNT:
            issues.append(f"تعداد هسته‌های هم‌سطح باید {PEER_COUNT} باشد، نه {len(self.peers)}")
        for peer in self.peers:
            if peer.tier is not Tier.PEER:
                issues.append(f"{peer.id}: هم‌سطح باید tier=peer داشته باشد")
        if self.superior.tier is not Tier.SUPERIOR:
            issues.append(f"{self.superior.id}: هستهٔ مافوق باید tier=superior داشته باشد")
        ids = [p.id for p in self.peers] + [self.superior.id]
        if len(ids) != len(set(ids)):
            issues.append("شناسهٔ هسته تکراری است")
        return tuple(issues)

    @property
    def valid(self) -> bool:
        return not self.problems()

    @property
    def peer_ids(self) -> tuple[str, ...]:
        return tuple(p.id for p in self.peers)


@dataclass(frozen=True)
class Vitals:
    """علائم حیات خام. تفسیرش با دلفین و قانون است، نه با این ساختار."""
    equity: float
    peak_equity: float
    heartbeat_age_ms: int | None = None
    open_positions: int = 0
    errors_last_hour: int = 0


@dataclass(frozen=True)
class HealthReport:
    state: LifeState
    vitals: Vitals
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class CoreReport:
    """گزارش یک هسته. خطای مهارشده، سیستم را زمین نمی‌زند."""
    core_id: str
    ok: bool
    contained: bool = True
    detail: str = ""


@dataclass(frozen=True)
class SupervisorReport:
    topology: Topology
    reports: tuple[CoreReport, ...]
    health: HealthReport
    skipped: bool = False

    @property
    def all_contained(self) -> bool:
        return all(r.ok or r.contained for r in self.reports)

    @property
    def alive_peers(self) -> tuple[str, ...]:
        return tuple(r.core_id for r in self.reports if r.ok)


class PeerCore(Protocol):
    """یک هستهٔ هم‌سطح. فقط step دارد؛ حق خواباندن دیگری را ندارد."""
    core_id: str

    def step(self, ctx: DecisionContext) -> None: ...


class Dolphin:
    """نگهبان حیات. تنها ارگانی که حق خواباندن دارد؛ هیچ‌وقت سفارش نمی‌سازد."""

    def __init__(self, journal: HashChainJournal | None = None) -> None:
        self._state = LifeState.ALIVE
        self._journal = journal or HashChainJournal()

    @property
    def state(self) -> LifeState:
        return self._state

    @property
    def journal(self) -> HashChainJournal:
        return self._journal

    def allow_cycle(self) -> bool:
        return self._state is LifeState.ALIVE

    def assess(self, vitals: Vitals) -> HealthReport:
        notes: tuple[str, ...] = ()
        if self._state is LifeState.HIBERNATED:
            notes = ("سیستم در خواب زمستانی است",)
        return HealthReport(state=self._state, vitals=vitals, notes=notes)

    def hibernate(self, reason: str, evidence: dict | None = None) -> HealthReport:
        if self._state is LifeState.HIBERNATED:
            return HealthReport(state=self._state, vitals=Vitals(0.0, 0.0))
        self._state = LifeState.HIBERNATED
        self._journal.append(
            {
                "kind": "life",
                "action": "hibernate",
                "reason": reason,
                "evidence": dict(evidence or {}),
            }
        )
        return HealthReport(state=self._state, vitals=Vitals(0.0, 0.0))

    def wake(self, reason: str) -> HealthReport:
        if self._state is LifeState.ALIVE:
            return HealthReport(state=self._state, vitals=Vitals(0.0, 0.0))
        self._state = LifeState.ALIVE
        self._journal.append(
            {"kind": "life", "action": "wake", "reason": reason, "evidence": {}}
        )
        return HealthReport(state=self._state, vitals=Vitals(0.0, 0.0))


class Supervisor:
    """اجرای دو هم‌سطح با مرزهای خطای مستقل، زیر نظر دلفین."""

    def __init__(
        self,
        topology: Topology,
        dolphin: Dolphin,
        peers: Sequence[PeerCore],
    ) -> None:
        if not topology.valid:
            raise ConstitutionError("توپولوژی نامعتبر: " + "; ".join(topology.problems()))
        ids = tuple(getattr(p, "core_id", "") for p in peers)
        if ids != topology.peer_ids:
            raise ConstitutionError(
                f"هسته‌های تحویل‌شده با قانون نمی‌خوانند: {ids} != {topology.peer_ids}"
            )
        self._topology = topology
        self._dolphin = dolphin
        self._peers = tuple(peers)

    @property
    def topology(self) -> Topology:
        return self._topology

    def step(self, ctx: DecisionContext, vitals: Vitals) -> SupervisorReport:
        if not self._dolphin.allow_cycle():
            return SupervisorReport(
                topology=self._topology,
                reports=(),
                health=self._dolphin.assess(vitals),
                skipped=True,
            )

        reports: list[CoreReport] = []
        for peer in self._peers:
            try:
                peer.step(ctx)
            except Exception as exc:  # noqa: BLE001 — خطا مهار می‌شود، نه پخش
                reports.append(
                    CoreReport(
                        core_id=peer.core_id,
                        ok=False,
                        contained=True,
                        detail=f"{type(exc).__name__}: {exc}",
                    )
                )
            else:
                reports.append(CoreReport(core_id=peer.core_id, ok=True))

        return SupervisorReport(
            topology=self._topology,
            reports=tuple(reports),
            health=self._dolphin.assess(vitals),
        )
