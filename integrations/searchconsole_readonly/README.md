# Google Search Console — قراءة فقط (Read-only)

تكامل قراءة فقط جديد في المشروع، بنفس نمط Gmail و Google Calendar
و Google Drive و Google Docs و Google Sheets وغيرها. يعرض مواقع
Search Console وأداء البحث وخرائط المواقع فقط — لا يضيف، لا يحذف،
لا يعدّل، ولا يقدّم أي خريطة موقع.

A new read-only integration of the project, same pattern as Gmail,
Calendar, Drive, Docs, Sheets and the others. It reads Search Console
sites, search performance and sitemaps only — it never adds, deletes,
updates or submits anything.

## الحدود (Limits)

- النطاق الوحيد المستخدم للقراءة: `https://www.googleapis.com/auth/webmasters.readonly`
- العمليات المسموح بها فقط:
  - `sites.list` — قائمة المواقع الموثقة في Search Console
  - `sites.get` — تفاصيل موقع واحد
  - `searchanalytics.query` — أداء البحث (الاستعلامات، النقرات، الظهور)
  - `sitemaps.list` — قائمة خرائط موقع واحد
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `sites.add` و `sites.delete`
  و `sitemaps.delete` و `sitemaps.submit`.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.searchconsole_readonly import SearchConsoleReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
sc = SearchConsoleReadOnly(service)

sc.list_sites()                                            # all verified sites
sc.get_site("sc-domain:example.com")                       # one site
sc.query_search_analytics("sc-domain:example.com",
                          "2026-11-01", "2026-11-30")    # raw rows
sc.top_queries("sc-domain:example.com",
               "2026-11-01", "2026-11-30")               # ranked by clicks
sc.list_sitemaps("sc-domain:example.com")                  # submitted sitemaps
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/searchconsole_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`sites.list` و `sites.get` و `searchanalytics.query` و `sitemaps.list`،
وأن أي محاولة `add` أو `delete` أو `update` أو `submit`
مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل
إلى الخدمة، وأن ترتيب أهم الاستعلامات يعمل على بيانات وهمية.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_searchconsole_readonly.py` — الاختبارات (9 اختبارات)
- `TASK-018.md` — ملاحظة المهمة
- `README.md` — هذا الملف
