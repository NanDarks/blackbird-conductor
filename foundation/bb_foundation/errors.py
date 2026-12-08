"""خطاهای پایه. هر خطا یک پیام قابل‌فهم برای انسان و یک کد برای ماشین دارد."""

from __future__ import annotations


class BlackBirdError(Exception):
    """ریشهٔ همهٔ خطاهای دامنه."""


class ConstitutionError(BlackBirdError):
    """قانون ناسازگار یا ناقص است — برنامه اجازهٔ بالا آمدن ندارد."""


class MissingRule(ConstitutionError):
    """قاعده‌ای که کد به آن نیاز دارد، در قانون نیست."""


class MissingParam(MissingRule):
    """پارامتر لازم یک قاعده تعریف نشده است."""


class ExecutionRefused(BlackBirdError):
    """سفارش بدون تصمیم مجاز، یا تکراری، اجرا نمی‌شود."""
