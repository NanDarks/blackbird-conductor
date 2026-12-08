"""دفتر تصمیم: append-only و زنجیرهٔ هش.

گذشته بازنویسی نمی‌شود؛ اگر بشود، `verify()` قرمز می‌شود.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping

from .contracts import canonical_json, sha256_hex

GENESIS = "0" * 64


@dataclass(frozen=True)
class Record:
    seq: int
    prev_hash: str
    payload: Mapping[str, Any]
    record_hash: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "prev_hash": self.prev_hash,
            "payload": dict(self.payload),
            "record_hash": self.record_hash,
        }


class HashChainJournal:
    """دفتر در حافظه با امکان آینه‌کردن روی هر sink (فایل، دیتابیس)."""

    def __init__(self, sink: Callable[[Record], None] | None = None) -> None:
        self._records: list[Record] = []
        self._sink = sink

    @property
    def records(self) -> tuple[Record, ...]:
        return tuple(self._records)

    @property
    def head(self) -> str:
        return self._records[-1].record_hash if self._records else GENESIS

    def append(self, payload: Mapping[str, Any]) -> Record:
        seq = len(self._records) + 1
        body = {"seq": seq, "prev": self.head, "payload": dict(payload)}
        record = Record(
            seq=seq,
            prev_hash=self.head,
            payload=dict(payload),
            record_hash=sha256_hex(canonical_json(body)),
        )
        self._records.append(record)
        if self._sink is not None:
            self._sink(record)
        return record

    def verify(self) -> bool:
        prev = GENESIS
        for index, record in enumerate(self._records, start=1):
            if record.seq != index or record.prev_hash != prev:
                return False
            body = {"seq": record.seq, "prev": record.prev_hash, "payload": dict(record.payload)}
            if sha256_hex(canonical_json(body)) != record.record_hash:
                return False
            prev = record.record_hash
        return True

    def decisions(self) -> tuple[Mapping[str, Any], ...]:
        return tuple(r.payload for r in self._records if r.payload.get("kind") == "decision")

    def replay_digests(self) -> tuple[str, ...]:
        return tuple(str(r.payload.get("digest", "")) for r in self.decisions())
