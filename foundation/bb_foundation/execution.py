"""دروازهٔ اجرا: تنها راه رسیدن به کارگزار.

قاعدهٔ سخت: سفارش بدون `Decision` مجازِ همان چرخه، حتی به کارگزار نمایشی هم نمی‌رسد.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .contracts import Action, Decision, Side
from .errors import ExecutionRefused
from .journal import HashChainJournal


@dataclass(frozen=True)
class Order:
    cycle_id: str
    decision_digest: str
    symbol: str
    side: Side
    quantity: float
    price: float
    kind: str = "limit"

    def fingerprint(self) -> str:
        return f"{self.cycle_id}:{self.side.value}:{self.symbol}:{self.quantity}:{self.price}:{self.kind}"


class Broker(Protocol):
    def place(self, order: Order) -> str: ...


class GuardedGateway:
    """پوشش اجباری روی هر کارگزار (paper یا live)."""

    def __init__(self, broker: Broker, journal: HashChainJournal | None = None) -> None:
        self._broker = broker
        self._journal = journal or HashChainJournal()
        self._executed: set[str] = set()
        self._fingerprints: set[str] = set()

    @property
    def executed_cycles(self) -> tuple[str, ...]:
        return tuple(sorted(self._executed))

    def submit(self, decision: Decision, order: Order) -> str:
        if decision.action is not Action.TRADE or not decision.allowed:
            raise ExecutionRefused(
                f"چرخهٔ {decision.cycle_id}: تصمیم {decision.action.value} مجاز به سفارش نیست"
            )
        if order.cycle_id != decision.cycle_id:
            raise ExecutionRefused("سفارش به چرخهٔ دیگری تعلق دارد")
        if order.decision_digest != decision.digest:
            raise ExecutionRefused("اثر انگشت سفارش با تصمیم تأییدشده نمی‌خواند")
        if order.quantity <= 0:
            raise ExecutionRefused("حجم سفارش باید مثبت باشد")
        if order.cycle_id in self._executed:
            raise ExecutionRefused(f"چرخهٔ {decision.cycle_id} قبلاً اجرا شده")
        fingerprint = order.fingerprint()
        if fingerprint in self._fingerprints:
            raise ExecutionRefused("سفارش تکراری")

        self._executed.add(order.cycle_id)
        self._fingerprints.add(fingerprint)
        broker_ref = self._broker.place(order)
        self._journal.append(
            {
                "kind": "execution",
                "cycle_id": order.cycle_id,
                "digest": decision.digest,
                "symbol": order.symbol,
                "side": order.side.value,
                "quantity": order.quantity,
                "price": order.price,
                "broker_ref": broker_ref,
            }
        )
        return broker_ref
