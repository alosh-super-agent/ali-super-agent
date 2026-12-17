# Google Forms — قراءة فقط (Read-only)

تكامل جديد في المشروع، بنفس نمط Gmail و Google Calendar و Google Drive
و Google Docs و Google Sheets قراءة فقط. يعرض نماذج Google Forms
وبنيتها (الأسئلة) وردودها فقط — لا ينشئ، لا يعدّل، لا يحذف، ولا يغيّر
أي صلاحيات.

A new integration of the project, same pattern as Gmail, Calendar,
Drive, Docs and Sheets read-only. It reads Google Forms, their
structure (questions) and their responses only — it never creates,
updates, deletes or changes any permissions.

## الحدود (Limits)

- النطاقان الوحيدان المستخدمان للقراءة:
  - `https://www.googleapis.com/auth/forms.body.readonly` — بنية النموذج
  - `https://www.googleapis.com/auth/forms.responses.readonly` — الردود
- العمليات المسموح بها فقط:
  - `forms.get` — قراءة نموذج واحد كاملاً (الأسئلة والإعدادات)
  - `forms.responses.list` — قراءة الردود المُرسَلة على النموذج (مع ترقيم الصفحات)
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `forms.create` و
  `forms.batchUpdate` و `forms.delete` و `forms.update` و
  `forms.responses.get` و `forms.responses.delete`.
- استخراج معلومات النموذج (`get_form_info`) وأسئلته (`list_questions`)
  تحليل محلي لمخرجات `forms.get` — لا استدعاء إضافي.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.forms_readonly import FormsReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
forms = FormsReadOnly(service)

forms.get_form("form-id")              # full form structure
forms.get_form_info("form-id")         # title + description only
forms.list_questions("form-id")        # [(title, type), ...]
forms.list_responses("form-id")        # all submitted responses
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/forms_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`forms.get` و `forms.responses.list`،
وأن أي محاولة `create` أو `batchUpdate` أو `update` أو `delete`
أو `submit` مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل
إلى الخدمة، وأن ترقيم صفحات الردود يعمل.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_forms_readonly.py` — الاختبارات (9 اختبارات)
- `TASK-012.md` — ملاحظة المهمة
- `README.md` — هذا الملف
