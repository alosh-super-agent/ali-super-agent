# Google Maps Directions — قراءة فقط (Read-only)

تكامل جديد في المشروع، بنفس نمط تكاملات القراءة فقط السابقة
(Gmail و Calendar و Drive و Docs و Sheets و Slides و Contacts و
Tasks و YouTube و Forms و Photos و Blogger و Analytics و Chat و
Cloud Storage و Search Console و Drive Activity و Admin Directory
و Books و Places). يعرض المسارات والمسافات وأوقات السفر فقط —
لا ينشئ، لا يعدّل، لا يحذف، ولا يغيّر أي شيء.

A new integration of the project, same pattern as the earlier
read-only integrations. It reads routes, distances and travel times
only — it never creates, updates or deletes anything.

## الحدود (Limits)

- النقطتان الوحيدتان المستخدمتان، وكلتاهما GET فقط:
  - `directions/json` — Directions API: المسارات بين نقطتين
  - `distancematrix/json` — Distance Matrix API: المسافات وأوقات
    السفر بين مجموعات من النقاط
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان النقل يوفّرها — بما فيها POST و PUT و DELETE و
  `geocode` و `places` و `nearbysearch` و `elevation` و `roads`
  و `timezone` و `staticmap`.
- مفتاح Google Maps API يمرَّر وقت التشغيل فقط (وسيط `api_key=`
  أو متغيّر البيئة `GOOGLE_MAPS_API_KEY`) — لا يُحفَظ في أي ملف،
  ولا يُسجَّل في أي سجل، ولا يظهر في `repr` العميل.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو.

## الاستخدام (Usage)

```python
import os
from integrations.directions_readonly import DirectionsReadOnly, build_service

# المفتاح من البيئة وقت التشغيل فقط
client = build_service()  # reads GOOGLE_MAPS_API_KEY

client.get_directions("Damascus, Syria", "Aleppo, Syria")
client.get_route_summary("Damascus, Syria", "Aleppo, Syria", mode="driving")
client.get_distance_matrix(
    ["Damascus, Syria", "Homs, Syria"],
    ["Aleppo, Syria", "Latakia, Syria"],
)
client.get_matrix_summary(["Damascus, Syria"], ["Aleppo, Syria"])
```

النقل الافتراضي يستخدم مكتبة Python القياسية فقط (`urllib`) —
لا حاجة لأي حزمة خارجية. أوضاع السفر المسموحة:
`driving` و `walking` و `bicycling` و `transit`.

## الاختبارات (Tests)

بدون شبكة وبدون مفتاح حقيقي — نقل وهمي يسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/directions_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا GET على
`directions/json` و `distancematrix/json`، وأن أي محاولة POST
أو استدعاء نقطة أخرى (geocode و places و elevation...) مرفوضة
برفع `ReadOnlyViolationError` قبل أن تصل إلى الشبكة، وأن تلخيص
المسارات والمصفوفات يعمل محلياً.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_directions_readonly.py` — الاختبارات (12 اختباراً)
- `TASK-024.md` — ملاحظة المهمة
- `README.md` — هذا الملف
