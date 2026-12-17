# Google Analytics — قراءة فقط (Read-only)

تكامل قراءة فقط في المشروع، بنفس نمط Gmail و Google Calendar و Google Drive
و Google Docs و Google Sheets قراءة فقط. يقرأ بيانات Google Analytics
(خصائص GA4 وتقاريرها) فقط — لا ينشئ، لا يعدّل، لا يحذف، ولا يغيّر أي إعداد.

A read-only integration of the project, same pattern as the Gmail, Calendar,
Drive, Docs and Sheets read-only integrations. It reads Google Analytics
data (GA4 properties and their reports) only — it never creates, updates,
deletes or changes any setting.

## الحدود (Limits)

- النطاق الوحيد المستخدم للقراءة: `https://www.googleapis.com/auth/analytics.readonly`
- العمليات المسموح بها فقط:
  - `properties.get` — قراءة بيانات خاصية GA4 (Admin API)
  - `properties.runReport` — تشغيل تقرير على خاصية GA4 (Data API)
  - `properties.batchRunReports` — تشغيل عدة تقارير في استدعاء واحد (Data API)
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `properties.create` و
  `properties.update` و `properties.delete` و `properties.patch` و
  `properties.getMetadata` وكل عمليات إنشاء/تعديل/حذف/أرشفة مصادر البيانات
  والأحداث والجماهير والأبعاد والمقاييس المخصصة.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.analytics_readonly import (
    AnalyticsReadOnly, build_service, build_admin_service,
)

service = build_service(credentials_path="path/to/service-account.json")
analytics = AnalyticsReadOnly(
    service,
    admin_service=build_admin_service(credentials_path="path/to/service-account.json"),
)

analytics.get_property("properties/123")  # property metadata
analytics.run_report_simple(
    "properties/123",
    dimensions=["country"],
    metrics=["sessions"],
    start_date="7daysAgo",
    end_date="today",
)  # one standard report
analytics.run_report("properties/123", {"dimensions": [...], "metrics": [...], "dateRanges": [...]})
analytics.batch_run_reports("properties/123", [report_body_1, report_body_2])
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/analytics_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`properties.get` و `properties.runReport` و `properties.batchRunReports`،
وأن أي محاولة `create` أو `update` أو `delete` أو `patch` أو
`getMetadata` أو تغيير إعدادات مرفوضة برفع `ReadOnlyViolationError`
قبل أن تصل إلى الخدمة، وأن بناء جسم التقرير يعمل محلياً.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_analytics_readonly.py` — الاختبارات (10 اختبارات)
- `TASK-015.md` — ملاحظة المهمة
- `README.md` — هذا الملف
