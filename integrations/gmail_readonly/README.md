# Gmail — قراءة فقط (Read-only)

أول تكامل في المشروع. يبحث في Gmail ويقرأ الرسائل فقط — لا يرسل،
لا يحذف، لا يؤرشف، لا يغيّر labels، ولا يعدّل أي شيء.

First integration of the project. It searches and reads Gmail only —
it never sends, deletes, archives, labels or modifies anything.

## الحدود (Limits)

- النطاق الوحيد المستخدم: `https://www.googleapis.com/auth/gmail.readonly`
- العمليات المسموح بها فقط:
  - `users.messages.list` — بحث وقائمة رسائل
  - `users.messages.get` — قراءة رسالة واحدة
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.gmail_readonly import GmailReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
gmail = GmailReadOnly(service)

gmail.list_messages("from:ali", max_results=10)   # ids only
gmail.get_message("m1")                          # one message
gmail.search("newer:2026/12/01")                # full messages
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/gmail_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا `list` و `get`،
وأن أي محاولة `send` أو `delete` أو `modify` أو غيرها مرفوضة
برفع `ReadOnlyViolationError` قبل أن تصل إلى الخدمة.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_gmail_readonly.py` — الاختبارات (9 اختبارات)
- `TASK-003.md` — ملاحظة المهمة
- `README.md` — هذا الملف
