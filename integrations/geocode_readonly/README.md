# OpenStreetMap Nominatim — قراءة فقط (Read-only)

تكامل جديد في المشروع، بنفس نمط Gmail و Google Calendar و Google Drive
قراءة فقط. يحوّل أسماء الأماكن إلى إحداثيات (geocoding) وبالعكس
(reverse geocoding) عبر OpenStreetMap Nominatim — قراءة فقط، لا يكتب
شيئاً إطلاقاً.

New integration of the project, same pattern as the other read-only
integrations. It geocodes place names to coordinates and back via
OpenStreetMap Nominatim — read-only, it never writes anything.

## الحدود (Limits)

- النقطتان الوحيدتان المستخدمتان، وكلتاهما GET فقط:
  - `GET /search` — تحويل اسم مكان إلى إحداثيات
  - `GET /reverse` — تحويل إحداثيات إلى مكان
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`) قبل
  أن تصل إلى الشبكة — بما فيها POST و PUT و DELETE و PATCH، ونقطتا
  `lookup` و `details` و `status`.
- لا مفتاح API ولا اعتماد ولا كلمة مرور: Nominatim خدمة مجانية لا
  تحتاج مفتاحاً إطلاقاً.
- سياسة الاستخدام (Usage policy) محترمة في الكود نفسه:
  - ترويسة `User-Agent` وصفية في كل طلب
  - طلب واحد في الثانية كحد أقصى (`MIN_INTERVAL_SECONDS = 1.0`)،
    والعميل يؤخّر الطلبات المتقاربة تلقائياً
  - لا استخدام مكثّف (bulk) ولا طلبات ثقيلة

## الاستخدام (Usage)

```python
from integrations.geocode_readonly import GeocodeReadOnly, build_client

geo = build_client()

geo.search("Damascus")                    # forward: name -> places
geo.search("Aleppo", limit=3, addressdetails=True)
geo.reverse(33.5138, 36.2765)             # reverse: coords -> place
```

لا يحتاج التشغيل الحقيقي إلى أي مكتبة خارجية — المكتبة القياسية
(`urllib`) فقط:

```bash
python3 -c "from integrations.geocode_readonly import build_client; print(build_client().search('Damascus', limit=1))"
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — ناقل (transport) وهمي يسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/geocode_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا GET على `/search`
و `/reverse`، وأن أي طريقة أو نقطة أخرى مرفوضة برفع
`ReadOnlyViolationError` قبل أن تصل إلى الناقل، وأن ترويسة
`User-Agent` تُرسل في كل طلب، وأن الطلبات المتقاربة تُؤخَّر حسب
حدّ طلب واحد في الثانية.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط، واحترام سياسة الاستخدام
- `__init__.py` — الواجهة العامة
- `test_geocode_readonly.py` — الاختبارات (12 اختباراً)
- `TASK-027.md` — ملاحظة المهمة
- `README.md` — هذا الملف
