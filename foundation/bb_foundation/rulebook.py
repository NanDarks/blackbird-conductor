"""قانون به‌صورت داده.

این فایل تنها جایی است که «عدد سیاستی» می‌تواند زندگی کند.
اگر قانون ناقص باشد، `ConstitutionError` بالا می‌آید و برنامه اجازهٔ شروع ندارد.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from .contracts import Phase, Severity
from .errors import ConstitutionError, MissingParam, MissingRule

RULE_ID_RE = re.compile(r"^[A-Z][A-Z0-9]*(-[A-Z0-9]+)+$")
REASON_RE = re.compile(r"^[A-Z][A-Z0-9_]+$")
PRINCIPLE_ID_RE = re.compile(r"^P[0-9]+$")
RULE_STATUSES = {"draft", "ratified", "disputed", "deprecated"}
BOOK_STATUSES = {"draft", "ratified"}
FAIL_MODES = {"closed"}  # fail-open در این سیستم مجاز نیست؛ GOV-002


@dataclass(frozen=True)
class Param:
    """یک پارامتر سیاستی با بازهٔ مجاز. مقدار بیرون بازه = قانون نامعتبر."""
    value: Any
    min_value: float | None = None
    max_value: float | None = None

    def check(self, rule_id: str, name: str) -> None:
        if isinstance(self.value, bool):
            return
        if not isinstance(self.value, (int, float)):
            return
        if self.min_value is not None and self.value < self.min_value:
            raise ConstitutionError(f"{rule_id}.{name}={self.value} کمتر از کف {self.min_value}")
        if self.max_value is not None and self.value > self.max_value:
            raise ConstitutionError(f"{rule_id}.{name}={self.value} بیشتر از سقف {self.max_value}")


@dataclass(frozen=True)
class Rule:
    """یک قاعدهٔ اجرایی. متن، مقدار، شدت شکست و مالکش را با هم دارد."""
    id: str
    phase: Phase
    statement: str
    reason_code: str
    on_fail: Severity
    enforcement: str
    status: str
    fail_mode: str = "closed"
    principle: str | None = None
    params: Mapping[str, Param] = field(default_factory=dict)
    tests: tuple[str, ...] = ()
    owner: str = ""

    @property
    def active(self) -> bool:
        return self.status != "deprecated"

    def param_values(self) -> dict[str, Any]:
        return {name: p.value for name, p in self.params.items()}


@dataclass(frozen=True)
class Principle:
    """اصل پایه. والد یک یا چند قاعده؛ بعد از رسیدن ۹ اصل پر می‌شود."""
    id: str
    title: str
    statement: str = ""


class RuleBook:
    """کل قانون: اصول + قواعد. تنها منبع حقیقت برای کد."""

    def __init__(self, doc: Mapping[str, Any]) -> None:
        if not isinstance(doc, Mapping):
            raise ConstitutionError("قانون باید یک mapping باشد")
        self.version: str = str(doc.get("version", ""))
        self.status: str = str(doc.get("status", "draft"))
        self.source: str = str(doc.get("source_of_truth", ""))
        self.principles: tuple[Principle, ...] = tuple(
            Principle(id=str(p["id"]), title=str(p.get("title", "")), statement=str(p.get("statement", "")))
            for p in doc.get("principles", [])
        )
        self.rules: tuple[Rule, ...] = tuple(self._parse_rule(raw) for raw in doc.get("rules", []))
        self.problems: tuple[str, ...] = tuple(self._validate())
        if self.problems:
            raise ConstitutionError("قانون نامعتبر است:\n- " + "\n- ".join(self.problems))

    # ---------- ساخت ----------
    @classmethod
    def from_file(cls, path: str | Path) -> "RuleBook":
        p = Path(path)
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise ConstitutionError(f"فایل قانون پیدا نشد: {p}") from exc
        except json.JSONDecodeError as exc:
            raise ConstitutionError(f"JSON نامعتبر در {p}: {exc}") from exc
        return cls(raw)

    @staticmethod
    def _parse_rule(raw: Mapping[str, Any]) -> Rule:
        try:
            params = {
                str(name): Param(
                    value=spec["value"],
                    min_value=spec.get("min"),
                    max_value=spec.get("max"),
                )
                for name, spec in dict(raw.get("params", {})).items()
            }
            return Rule(
                id=str(raw["id"]),
                phase=Phase(str(raw["phase"])),
                statement=str(raw.get("statement", "")),
                reason_code=str(raw.get("reason_code", "")),
                on_fail=Severity(str(raw.get("on_fail", "halt"))),
                enforcement=str(raw.get("enforcement", "")),
                status=str(raw.get("status", "draft")),
                fail_mode=str(raw.get("fail_mode", "closed")),
                principle=(str(raw["principle"]) if raw.get("principle") else None),
                params=params,
                tests=tuple(str(t) for t in raw.get("tests", ())),
                owner=str(raw.get("owner", "")),
            )
        except (KeyError, ValueError) as exc:
            raise ConstitutionError(f"قاعدهٔ ناقص یا بدشکل: {raw.get('id', '?')} ({exc})") from exc

    # ---------- اعتبارسنجی ----------
    def _validate(self) -> list[str]:
        problems: list[str] = []
        if not self.version:
            problems.append("version تعریف نشده")
        if self.status not in BOOK_STATUSES:
            problems.append(f"status قانون باید یکی از {sorted(BOOK_STATUSES)} باشد، نه {self.status!r}")
        if not self.rules:
            problems.append("قانون هیچ قاعده‌ای ندارد")

        principle_ids = {p.id for p in self.principles}
        if len(principle_ids) != len(self.principles):
            problems.append("شناسهٔ اصل تکراری است")
        if self.status == "ratified" and not self.principles:
            problems.append("قانون ratified بدون اصل پایه معتبر نیست")
        for p in self.principles:
            if not PRINCIPLE_ID_RE.match(p.id):
                problems.append(f"شناسهٔ اصل نامعتبر: {p.id}")

        seen: set[str] = set()
        for rule in self.rules:
            if not RULE_ID_RE.match(rule.id):
                problems.append(f"شناسهٔ قاعده نامعتبر: {rule.id}")
            if rule.id in seen:
                problems.append(f"شناسهٔ قاعده تکراری: {rule.id}")
            seen.add(rule.id)

            if rule.status not in RULE_STATUSES:
                problems.append(f"{rule.id}: status نامعتبر {rule.status!r}")
            if rule.fail_mode not in FAIL_MODES:
                problems.append(f"{rule.id}: fail_mode {rule.fail_mode!r} مجاز نیست (fail-closed اجباری است)")
            if not rule.reason_code or not REASON_RE.match(rule.reason_code):
                problems.append(f"{rule.id}: reason_code نامعتبر {rule.reason_code!r}")
            if rule.principle is not None and rule.principle not in principle_ids:
                problems.append(f"{rule.id}: اصل {rule.principle} وجود ندارد")
            if rule.principle is None and self.status == "ratified" and rule.status != "deprecated":
                problems.append(f"{rule.id}: قاعدهٔ ratified بدون اصل پایه مجاز نیست")
            if rule.status == "ratified" and self.status == "draft":
                problems.append(f"{rule.id}: قاعدهٔ ratified در قانون draft تناقض است")
            if not rule.enforcement:
                problems.append(f"{rule.id}: enforcement تعریف نشده")
            for name, param in rule.params.items():
                try:
                    param.check(rule.id, name)
                except ConstitutionError as exc:
                    problems.append(str(exc))
        return problems

    # ---------- دسترسی ----------
    def rule(self, rule_id: str) -> Rule:
        for r in self.rules:
            if r.id == rule_id:
                return r
        raise MissingRule(f"قاعدهٔ {rule_id} در قانون {self.version} نیست")

    def params(self, rule_id: str) -> dict[str, Any]:
        return self.rule(rule_id).param_values()

    def param(self, rule_id: str, name: str) -> Any:
        rule = self.rule(rule_id)
        if name not in rule.params:
            raise MissingParam(f"پارامتر {name} برای {rule_id} تعریف نشده")
        return rule.params[name].value

    def rules_for(self, *phases: Phase) -> tuple[Rule, ...]:
        wanted = set(phases)
        return tuple(r for r in self.rules if r.phase in wanted and r.active)

    def coverage(self, phases: tuple[Phase, ...] | None = None) -> dict[str, int]:
        counts: dict[str, int] = {}
        for rule in self.rules:
            if phases and rule.phase not in phases:
                continue
            counts[rule.phase.value] = counts.get(rule.phase.value, 0) + 1
        return counts
