# تقسیم کار — W0 تا W7

اصل: هر workstream یک **مالک**، یک **ورودی/خروجی**، و یک **معیار پذیرش** دارد.
مالک فقط داخل مرز خودش تغییر می‌دهد. ادغام با رهبر است.

---

## W0 — رهبری و ادغام (Conductor)

**مأموریت:** تثبیت نسخهٔ رسمی، نگه‌داشتن registry، مرزها، و ادغام.

**خروجی:**
- `rules/registry.yaml` تصویب‌شده
- `open_decisions.md` بدون تصمیم معلق
- نسخهٔ رسمی اعلام‌شده + آرشیو بقیه
- گزارش ادغام هر هفته

**معیار پذیرش:** هیچ تغییری بدون rule_id و بدون تست ادغام نمی‌شود.

**وابستگی:** هیچ. اول از همه.

---

## W1 — کامپایلر قانون (Constitution Compiler)

**مأموریت:** تبدیل قانون متن به registry اجرایی و اعتبارسنج boot.

**خروجی:**
- `rules/registry.yaml` کامل
- `tools/check_constitution.py`: config مؤثر را با registry می‌سنجد
- تولید ثابت‌ها/دیتاکلاس از registry (یا لود مستقیم)
- تست‌های `test_constitution_*.py`

**معیار پذیرش:**
- config با `daily_loss_limit=0.02` در حالی که registry 0.04 است → برنامه بالا نیاید.
- هر عدد سیاستی در کد، از registry بیاید.
- `grep` اعداد جادویی در ماژول‌های ریسک → صفر.

**وابستگی:** W0 (تصویب مقادیر).

---

## W2 — هستهٔ واحد ریسک (Risk Kernel)

**مأموریت:** یک `RiskKernel.evaluate(context) -> Verdict` برای همهٔ مسیرها.

**خروجی:**
- `blackbird/risk/kernel.py` (یا معادل در نسخهٔ رسمی)
- حذف/آداپتور `risk_limits`، `killswitch`، `Account` limits، `core_gamma.guard`، `council._risk_officer` به‌سمت kernel
- `reason_codes` استاندارد: `RISK_DAILY_LOSS`, `RISK_DRAWDOWN`, `RISK_MAX_TRADES`, `RISK_STALE`, `RISK_CONFIDENCE`, `RISK_NOTIONAL`, `RISK_EXPOSURE`, `RISK_COOLDOWN`, `RISK_WITNESS`
- تست‌های `test_risk_kernel_*`

**معیار پذیرش:**
- `lifecycle` و `cores` روی ۲۰ سناریوی طلایی، verdict یکسان بدهند.
- هیچ‌کدام از دو مسیر، check ریسک محلی نداشته باشند.
- وتوی ریسک در هر دو مسیر غیرقابل‌دور زدن باشد.

**وابستگی:** W1.

---

## W3 — هارنس تطبیق (Conformance Harness)

**مأموریت:** آزمون سراسری قانون، نه آزمون محلی کد.

**خروجی:**
- `scenarios/golden.yaml` (۲۰+ سناریو)
- `tools/conformance.py` که همهٔ ران‌تایم‌ها را روی سناریوها اجرا و diff می‌کند
- Rule coverage matrix
- Mutation tests: اگر یک قاعده را عمداً بشکنی، تست باید قرمز شود
- Chaos scenarios: stale, API down, restart, partial fill, duplicate order, clock skew

**معیار پذیرش:**
- دو ران‌تایم = یک خروجی.
- هر قاعدهٔ registry حداقل یک تست مثبت/منفی.
- CI بدون conformance سبز نمی‌شود.

**وابستگی:** W2.

---

## W4 — یکپارچه‌سازی ران‌تایم (Runtime Consolidation)

**مأموریت:** پایان دادن به دو مغز موازی.

**خروجی:**
- تصمیم D-001: ران‌تایم رسمی
- ران‌تایم دوم: آداپتور نازک یا آرشیو
- حذف importهای دوگانه از `server.py`
- یک `entrypoint` رسمی برای paper/live

**معیار پذیرش:**
- فقط یک مسیر اجرای تصمیم.
- `server` وضعیت را از همان مسیر می‌خواند.
- تست e2e فقط روی مسیر رسمی.

**وابستگی:** W0 + W2.

---

## W5 — آزمایشگاه AngryBird (بخش هیجان‌انگیز)

**مأموریت:** تبدیل روایت به سناریوی آزمون‌پذیر، فقط Paper.

**خروجی:**
- `scenarios/angrybird.md` تصویب‌شده
- `Prediction` schema + `PredictionLedger` (append-only)
- `AngryBirdLab`: تولید پیش‌بینی از داده، بدون سفارش
- ارزیاب: Brier score، calibration، دقت خارج از نمونه، streak
- تست‌های ۱۰ سناریوی `angrybird.md`

**معیار پذیرش:**
- هیچ پیش‌بینی بدون ثبت قبل از نتیجه.
- «۷۵٪» با نمونهٔ کافی و خارج از نمونه سنجیده می‌شود، نه با جمع امتیاز.
- «دو باخت متوالی» و «دو تأییدکننده» در کد و تست.
- هیچ اثر مستقیم روی سفارش؛ فقط مشاور read-only شورا.

**وابستگی:** W2 + W3. عمداً بعد از هستهٔ ریسک.

---

## W6 — رصد و دفتر تصمیم (Observability & Journal)

**مأموریت:** هر تصمیم قابل بازپخش و قابل حسابرسی.

**خروجی:**
- Event schema واحد: `cycle_id`, `rule_ids`, `inputs_hash`, `decision`, `reason_codes`
- Replay tool: همان ورودی → همان خروجی
- Hash chain + redaction
- داشبورد read-only از state

**معیار پذیرش:**
- هر تصمیم ردشده هم ثبت می‌شود.
- Replay دو بار = خروجی یکسان.
- هیچ secret در لاگ نیست.

**وابستگی:** W2 (reason codes).

---

## W7 — رابط و تجربه (Cockpit)

**مأموریت:** نمایش وضعیت، نه منطق.

**خروجی:**
- صفحهٔ وضعیت: آخرین داده، تصمیم، veto، دلیل، سلامت
- حذف منطق تجاری از UI
- تست‌های UI به‌جای «وجود فایل»، «قرارداد داده» را بسنجند

**معیار پذیرش:**
- UI هیچ عدد ریسکی را محاسبه نمی‌کند.
- تست‌های شکستهٔ `galaxy.js` یا تثبیت می‌شوند یا حذف با تصمیم رسمی.

**وابستگی:** W0 (تصمیم UI) + W6.

---

## ترتیب اجرا

```
هفته ۱:  W0 → W1
هفته ۲:  W2 → W3 (موازی با W4)
هفته ۳:  W4 → W5 (سناریو + ledger)
هفته ۴:  W6 → W7 + اولین گزارش یکپارچگی
```

## دروازه‌های ادغام

| دروازه | شرط |
|---|---|
| G0 | نسخهٔ رسمی اعلام شد؛ بقیه آرشیو |
| G1 | registry کامل + boot validator |
| G2 | Risk Kernel واحد + دو ران‌تایم یکسان |
| G3 | golden scenarios + rule coverage سبز |
| G4 | AngryBird فقط Paper + ledger + تست |
| G5 | فقط پس از G0–G4: بحث Live |
