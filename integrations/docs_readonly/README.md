# Google Docs — قراءة فقط (Read-only)

رابع تكامل في المشروع، بنفس نمط Gmail و Google Calendar و Google Drive
قراءة فقط. يعرض مستندات Google Docs ونصّها فقط — لا ينشئ، لا يعدّل،
لا يحذف، ولا يغيّر أي صلاحيات.

Fourth integration of the project, same pattern as Gmail, Calendar and
Drive read-only. It reads Google Docs and their text only — it never
creates, updates, deletes or changes any permissions.

## الحدود (Limits)

- النطاق الوحيد المستخدم للقراءة: `https://www.googleapis.com/auth/documents.readonly`
  (وللبحث عن المستندات: `https://www.googleapis.com/auth/drive.readonly`)
- العمليات المسموح بها فقط:
  - `documents.get` — قراءة مستند واحد كاملاً
  - `files.list` — البحث عن مستندات في Drive (فلترة حسب نوع المستند)
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `documents.create` و
  `documents.batchUpdate` و `files.create` و `files.update` و
  `files.delete` و `files.copy` و `files.export` وكل عمليات
  `permissions` و `comments`.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.docs_readonly import DocsReadOnly, build_service, build_drive_service

service = build_service(credentials_path="path/to/service-account.json")
docs = DocsReadOnly(service, drive_service=build_drive_service(credentials_path="path/to/service-account.json"))

docs.get_document("document-id")          # full document
docs.get_document_text("document-id")     # plain text only
docs.list_documents()                     # all Google Docs in Drive
docs.list_documents(query="name contains 'report'")
docs.list_documents_in_folder("folder-id")
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/docs_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`documents.get` و `files.list`،
وأن أي محاولة `create` أو `batchUpdate` أو `update` أو `delete`
أو تغيير صلاحيات مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل
إلى الخدمة، وأن استخراج النص يعمل على مستند وهمي.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_docs_readonly.py` — الاختبارات (10 اختبارات)
- `TASK-006.md` — ملاحظة المهمة
- `README.md` — هذا الملف
