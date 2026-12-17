# OpenWeather — قراءة فقط (Read-only)

تكامل الطقس في المشروع، بنفس نمط تكاملات Google قراءة فقط، لكن عبر
REST مباشرة (مثل عميل Groq المجاني). يعرض الطقس الحالي وتوقعات 5 أيام
فقط — لا ينشئ، لا يعدّل، لا يحذف، ولا يغيّر أي إعداد في الحساب.

Weather integration of the project, same read-only pattern as the
Google integrations, but over plain REST (like the Groq free client).
It reads the current weather and the 5-day forecast only — it never
creates, updates, deletes or changes any account setting.

## الحدود (Limits)

- النقطتان المسموح بهما فقط (GET فقط):
  - `GET /data/2.5/weather` — الطقس الحالي لمدينة أو إحداثيات
  - `GET /data/2.5/forecast` — توقعات 5 أيام (كل 3 ساعات)
- كل نقطة أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان النقل يوفّرها — بما فيها `/onecall` و `/air_pollution`
  و `/forecast/hourly` و `/forecast/daily` و `/stations`.
- كل طريقة غير GET مرفوضة أيضاً: POST و PUT و PATCH و DELETE...
- مفتاح API مجاني من OpenWeather يكفي للنقطتين، ولا دفع إطلاقاً.
  المفتاح يمرَّر وقت التشغيل فقط من متغير البيئة
  `OPENWEATHER_API_KEY` أو من وسيط `api_key=`، ولا يُحفَظ ولا يُسجَّل
  في أي ملف. يُرسل إلى OpenWeather كمعامل الاستعلام `appid`، وهي
  طريقة المصادقة المعتمدة في هذا الـ API.

## الاستخدام (Usage)

```python
from integrations.weather_readonly import WeatherReadOnly, build_service

# المفتاح من متغير البيئة OPENWEATHER_API_KEY
weather = build_service()

weather.current_weather(city="Damascus")        # الطقس الحالي
weather.current_summary(city="Damascus")        # ملخص قصير
weather.forecast(city="Damascus", cnt=8)        # توقعات 5 أيام
weather.forecast_summaries(city="Damascus")     # ملخصات التوقعات
weather.current_weather(lat=33.51, lon=36.29)   # بالإحداثيات
```

لا يحتاج التشغيل الحقيقي إلى أي مكتبة خارجية — المكتبة القياسية
(`urllib`) فقط. أنشئ مفتاحاً مجانياً من:

https://home.openweathermap.org/api_keys

```bash
export OPENWEATHER_API_KEY="your-free-key"
```

## الاختبارات (Tests)

بدون شبكة وبدون مفتاح حقيقي — نقل وهمي يسجّل كل طلب:

```bash
python3 -m unittest discover -s integrations/weather_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا ترسل إلا GET إلى
`/data/2.5/weather` و `/data/2.5/forecast`،
وأن أي نقطة أخرى أو أي طريقة غير GET مرفوضة برفع
`ReadOnlyViolationError` قبل أن يُرسَل أي طلب، وأن غياب المفتاح
يرفض الطلب قبل أي شبكة، وأن استخراج الملخصات يعمل على ردود وهمية.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_weather_readonly.py` — الاختبارات (15 اختباراً)
- `TASK-026.md` — ملاحظة المهمة
- `README.md` — هذا الملف
