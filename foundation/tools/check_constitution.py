#!/usr/bin/env python3
"""اعتبارسنجی قانون — قبل از بالا آمدن هر ران‌تایم اجرا می‌شود.

  python3 tools/check_constitution.py rules/constitution.example.json

خروجی صفر = قانون از نظر ساختاری سالم است.
خروجی یک = برنامه اجازهٔ بالا آمدن ندارد (fail-closed).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bb_foundation import ConstitutionError, Phase, RuleBook  # noqa: E402


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("استفاده: check_constitution.py <path-to-constitution.json>")
        return 2

    try:
        book = RuleBook.from_file(argv[1])
    except ConstitutionError as exc:
        print("❌ قانون نامعتبر است:")
        print(str(exc))
        return 1

    print(f"✅ قانون سالم است — نسخه {book.version}، وضعیت {book.status}")
    print(f"   اصل‌های پایه: {len(book.principles)}")
    print(f"   قاعده‌ها: {len(book.rules)}")
    for phase in Phase:
        count = len(book.rules_for(phase))
        if count:
            print(f"   - {phase.value}: {count}")

    no_tests = [r.id for r in book.rules if r.active and not r.tests]
    no_owner = [r.id for r in book.rules if r.active and not r.owner]
    if no_tests:
        print("⚠️  قاعدهٔ بدون تست: " + ", ".join(no_tests))
    if no_owner:
        print("⚠️  قاعدهٔ بدون مالک: " + ", ".join(no_owner))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
