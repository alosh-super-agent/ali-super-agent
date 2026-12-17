# Google Places — قراءة فقط (Read-only)

التكامل الثالث والعشرون في المشروع، بنفس نمط Gmail و Google Calendar
و Google Drive و Google Docs قراءة فقط. يبحث عن الأماكن ويعرض
تفاصيلها فقط — لا ينشئ، لا يعدّل، لا يحذف.

Twenty-third integration of the project, same pattern as Gmail,
Calendar, Drive and Docs read-only. It searches for places and reads
their details only — it never creates, updates or deletes anything.

## الحدود (Limits)

- العمليات المسموح بها فقط (Google Places API (New)):
  - `places.searchText` — البحث عن أماكن بنص حر
  - `places.get` — قراءة تفاصيل مكان واحد بالمعرّف
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `searchNearby` و
  `autocomplete` (وهما عمليتا قراءة أيضاً، لكن هذا العميل لا يستخدمهما)
  وكل عمليات الكتابة `create` و `update` و `delete` و `patch`.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. مفتاح Places API
  يمرَّر وقت التشغيل فقط (وسيط `api_key` أو متغير البيئة
  `GOOGLE_PLACES_API_KEY`)، ولا يُسجَّل ولا يُحفَظ في أي ملف.

## الاستخدام (Usage)

```python
from integrations.places_readonly import PlacesReadOnly, build_service

service = build_service(api_key="YOUR_API_KEY")  # or set GOOGLE_PLACES_API_KEY
places = PlacesReadOnly(service)

places.search_places("coffee shop in Damascus")   # list of place dicts
places.search_places("restaurant", language_code="ar", region_code="SY")
places.get_place("ChIJaaa111")                    # one place, full details
places.get_place_summary("ChIJaaa111")            # name, address, rating, location
```

يحتاج التشغيل الحقيقي إلى مشروع Google Cloud مفعّل فيه Places API
(New)، ومفتاح API. العميل يستخدم مكتبة Python القياسية فقط
(`urllib`) — لا حاجة لأي حزمة إضافية.

## الاختبارات (Tests)

بدون شبكة وبدون مفتاح حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/places_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`places.searchText` و `places.get`،
وأن أي محاولة `searchNearby` أو `autocomplete` أو `create` أو `update`
أو `delete` مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل
إلى الخدمة، وأن استخراج ملخص المكان يعمل على مكان وهمي، وأن
`build_service` يرفض العمل بدون مفتاح وقت التشغيل.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_places_readonly.py` — الاختبارات (11 اختباراً)
- `TASK-023.md` — ملاحظة المهمة
- `README.md` — هذا الملف
