# Google Drive — قراءة فقط (Read-only)

ثالث تكامل في المشروع، بنفس نمط Gmail و Google Calendar قراءة فقط.
يعرض ملفات Google Drive وبياناتها فقط — لا ينشئ، لا يعدّل، لا ينسخ،
لا يصدّر، لا يحذف، ولا يغيّر أي صلاحيات.

Third integration of the project, same pattern as Gmail and Calendar
read-only. It lists Google Drive files and their metadata only — it
never creates, updates, copies, exports, deletes or changes any
permissions.

## الحدود (Limits)

- النطاق الوحيد المستخدم: `https://www.googleapis.com/auth/drive.readonly`
- العمليات المسموح بها فقط:
  - `files.list` — قائمة الملفات (مع فلترة اختيارية)
  - `files.get` — قراءة بيانات ملف واحد
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `files.create` و
  `files.update` و `files.delete` و `files.copy` و `files.export`
  وكل عمليات `permissions` و `drives`.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.drive_readonly import DriveReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
drive = DriveReadOnly(service)

drive.list_files()                                            # files only
drive.list_files(query="mimeType = 'application/pdf'")        # filtered
drive.list_files_in_folder("folder-id")                       # one folder
drive.get_file("file-id")                                     # one file
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/drive_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`files.list` و `files.get`،
وأن أي محاولة `create` أو `update` أو `delete` أو `copy` أو `export`
أو تغيير صلاحيات مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل
إلى الخدمة.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_drive_readonly.py` — الاختبارات (9 اختبارات)
- `TASK-005.md` — ملاحظة المهمة
- `README.md` — هذا الملف
