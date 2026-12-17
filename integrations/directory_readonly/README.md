# Google Admin SDK Directory — قراءة فقط (Read-only)

تكامل قراءة فقط في المشروع، بنفس نمط Gmail و Google Calendar و
Google Drive و Google Docs وغيرها. يعرض مستخدمي ومجموعات نطاق
Google Workspace فقط — لا ينشئ، لا يعدّل، لا يحذف، ولا يغيّر أي
صلاحيات.

Same pattern as the other read-only integrations. It reads users and
groups of a Google Workspace domain only — it never creates, updates,
deletes or changes any permissions.

## الحدود (Limits)

- النطاقات الوحيدة المستخدمة للقراءة:
  - `https://www.googleapis.com/auth/admin.directory.user.readonly`
  - `https://www.googleapis.com/auth/admin.directory.group.readonly`
- العمليات المسموح بها فقط:
  - `users.list` — قائمة المستخدمين في النطاق
  - `users.get` — قراءة ملف مستخدم واحد
  - `groups.list` — قائمة المجموعات في النطاق
  - `groups.get` — قراءة ملف مجموعة واحدة
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `users.insert` و
  `users.update` و `users.patch` و `users.delete` و `users.makeAdmin`
  و `users.undelete` و `users.watch` وكل عمليات `groups` للكتابة،
  وكل عمليات `members` (القائمة والقراءة والإضافة والحذف).
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.directory_readonly import DirectoryReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
directory = DirectoryReadOnly(service)

directory.list_users(domain="example.com")     # users in the domain
directory.get_user("ali@example.com")          # one user
directory.list_user_emails(domain="example.com")
directory.list_groups(domain="example.com")    # groups in the domain
directory.get_group("team@example.com")        # one group
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

ملاحظة: حساب الخدمة يحتاج تفويضاً على مستوى النطاق (domain-wide
delegation) من مشرف Workspace للوصول إلى Directory API.

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/directory_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`users.list` و `users.get` و `groups.list` و `groups.get`،
وأن أي محاولة `insert` أو `update` أو `patch` أو `delete` أو
`makeAdmin` أو `undelete` أو `watch` أو أي عملية على `members`
مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل إلى الخدمة،
وأن استخراج عناوين البريد يعمل على قائمة وهمية.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_directory_readonly.py` — الاختبارات (10 اختبارات)
- `TASK-020.md` — ملاحظة المهمة
- `README.md` — هذا الملف
