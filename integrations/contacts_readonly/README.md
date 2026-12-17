# Google Contacts — قراءة فقط (Read-only)

سادس تكامل قراءة فقط في المشروع، بنفس نمط Gmail و Google Calendar
و Google Drive و Google Docs و Google Sheets. يعرض جهات الاتصال
وأسماءها فقط — لا ينشئ، لا يعدّل، لا يحذف، ولا يغيّر أي مجموعة
اتصال.

Sixth read-only integration of the project, same pattern as Gmail,
Calendar, Drive, Docs and Sheets. It reads Google Contacts and their
names only — it never creates, updates, deletes or changes any
contact or contact group.

## الحدود (Limits)

- النطاق الوحيد المستخدم للقراءة: `https://www.googleapis.com/auth/contacts.readonly`
- العمليات المسموح بها فقط:
  - `people.connections.list` — قائمة جهات الاتصال
  - `people.get` — قراءة جهة اتصال واحدة بالاسم المرجعي
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `people.createContact`
  و `people.updateContact` و `people.deleteContact` وكل عمليات
  مجموعات الاتصال و `people.getBatchGet` و `people.searchContacts`
  و `people.listDirectoryPeople` وتغيير صور جهات الاتصال.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.contacts_readonly import ContactsReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
contacts = ContactsReadOnly(service)

contacts.list_connections()                    # all contacts
contacts.list_connections(page_size=20)
contacts.get_person("people/c123456789")       # one contact
contacts.get_person_name("people/c123456789")  # display name only
contacts.list_connection_names()               # display names only
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/contacts_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`people.connections.list` و `people.get`،
وأن أي محاولة `createContact` أو `updateContact` أو `deleteContact`
أو تغيير مجموعة اتصال أو بحث أو جلب جماعي مرفوضة برفع
`ReadOnlyViolationError` قبل أن تصل إلى الخدمة، وأن استخراج الاسم
يعمل على جهة اتصال وهمية.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_contacts_readonly.py` — الاختبارات (11 اختباراً)
- `TASK-009.md` — ملاحظة المهمة
- `README.md` — هذا الملف
