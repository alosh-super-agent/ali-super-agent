# Google Drive Activity — قراءة فقط (Read-only)

تكامل قراءة فقط، بنفس نمط Gmail و Google Calendar و Google Drive
و Google Docs و Sheets قراءة فقط. يعرض نشاط Drive فقط — من عدّل
ماذا ومتى — لا ينشئ، لا يعدّل، لا يحذف، ولا يغيّر أي صلاحيات.

Read-only integration, same pattern as Gmail, Calendar, Drive, Docs
and Sheets read-only. It reads Drive activity only — who did what
and when — it never creates, updates, deletes or changes any
permissions.

## الحدود (Limits)

- النطاق الوحيد المستخدم للقراءة: `https://www.googleapis.com/auth/drive.activity.readonly`
- العملية المسموح بها فقط:
  - `activity.query` — الاستعلام عن نشاط Drive، مع فلترة اختيارية
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `create` و `update` و
  `delete` و `copy` و `export` وكل عمليات `files` و `permissions`
  و `comments` و `drives`.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.driveactivity_readonly import DriveActivityReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
activity = DriveActivityReadOnly(service)

activity.list_recent_activity()                        # latest activity
activity.get_activity_for_item("items/<file-id>")      # activity on one item
activity.query_activity(filter="detail.action_detail_case:EDIT")
activity.get_activity_summaries()                      # plain local summaries
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/driveactivity_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`activity.query`،
وأن أي محاولة `create` أو `update` أو `delete` أو أي عملية أخرى
مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل إلى الخدمة، وأن
استخراج ملخصات النشاط يعمل على ردّ وهمي.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_driveactivity_readonly.py` — الاختبارات (10 اختبارات)
- `TASK-019.md` — ملاحظة المهمة
- `README.md` — هذا الملف
