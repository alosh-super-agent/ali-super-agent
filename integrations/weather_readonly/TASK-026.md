# TASK-026 — OpenWeather قراءة فقط (Read-only)

## المهمة (Task)

تكامل OpenWeather قراءة فقط، بنفس نمط تكاملات Google قراءة فقط
(TASK-003 حتى TASK-025) لكن عبر REST مباشرة (مثل عميل Groq المجاني
في TASK-021): الطقس الحالي وتوقعات 5 أيام فقط، بدون كتابة وبدون دفع
وبدون ربط حساب حقيقي.

## التصميم (Design)

- الحزمة: `integrations/weather_readonly/`
- العميل: `WeatherReadOnly` في `client.py`، بنقل `urllib` افتراضي
  قابل للحقن (النقل الوهمي في الاختبارات يسجّل كل طلب).
- البوابة الواحدة: `_call(endpoint, params, method="GET")` — ترفض
  أي طريقة غير GET وأي نقطة خارج المجموعة المسموحة، وتطلب مفتاح
  API قبل إرسال أي طلب.
- النقطتان المسموح بهما فقط:
  - `GET /data/2.5/weather` — الطقس الحالي
  - `GET /data/2.5/forecast` — توقعات 5 أيام (كل 3 ساعات)
- المفتاح: من `OPENWEATHER_API_KEY` أو وسيط `api_key=` وقت التشغيل
  فقط، يُرسل كمعامل `appid` (طريقة مصادقة OpenWeather). لا يُحفَظ
  ولا يُسجَّل في أي ملف. مفتاح مجاني يكفي؛ لا دفع إطلاقاً.
- استخراج الملخصات (`extract_summary` و
  `extract_forecast_summaries`) تحليل محلي للردود، بلا استدعاء إضافي.

## معايير القبول (Acceptance criteria)

- [x] الجلسة الكاملة لا ترسل إلا GET إلى `/weather` و `/forecast`
- [x] أي نقطة أخرى (`/onecall`، `/air_pollution`، `/stations`،
      التوقعات الساعية/اليومية...) مرفوضة بـ `ReadOnlyViolationError`
      قبل أي شبكة
- [x] أي طريقة غير GET مرفوضة بـ `ReadOnlyViolationError` قبل أي شبكة
- [x] غياب المفتاح يرفض الطلب بـ `WeatherConfigError` قبل أي شبكة
- [x] خطأ HTTP أو رد غير JSON يرفع `WeatherApiError`
- [x] 15 اختباراً ناجحاً محلياً، بدون شبكة وبدون مفتاح حقيقي
- [x] لا أسرار في أي ملف، لا ربط بحساب حقيقي
- [x] مكتبة قياسية فقط (`urllib`)، بلا اعتماديات خارجية

## الحدود (Limits)

- الطقس الحالي والتوقعات فقط؛ لا جودة هواء، لا One Call، لا محطات،
  لا تنبيهات، لا خرائط.
- مفتاح OpenWeather المجاني له حدود معدل طلبات؛ التكامل لا يدير
  الحصص ولا يعيد المحاولة تلقائياً.
- لا ربط بحساب حقيقي بعد — يحتاج مفتاح وقت التشغيل، ويقرر لاحقاً
  بموافقة علي.

## الدليل (Evidence)

- الفرع المقترح: `orion/TASK-026-weather-readonly` (من `main` عند
  `d3384a5a`) — لم يُرفع، العمل محلي فقط حسب قرار علي (الرفع دفعة
  واحدة في النهاية).
- الملفات: `integrations/weather_readonly/` — `client.py` و
  `__init__.py` و `README.md` و `TASK-026.md` و
  `test_weather_readonly.py`، في
  `~/workspace/repo-work/TASK-026-snapshot/`.
- الاختبارات: 15/15 ناجحة محلياً
  (`python3 -m unittest discover -s integrations/weather_readonly -v`).

## الخطوة الجاية (Next step)

مراجعة Muse 1، ثم الدمج دفعة واحدة في النهاية حسب قرار علي.
