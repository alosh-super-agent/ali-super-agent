# Google Chat — قراءة فقط (Read-only)

تكامل جديد في المشروع، بنفس نمط Gmail و Calendar و Drive و Docs
و Sheets قراءة فقط. يعرض مساحات Google Chat ورسائلها فقط — لا
ينشئ، لا يعدّل، لا يحذف، ولا يغيّر أي عضوية.

New integration of the project, same pattern as Gmail, Calendar,
Drive, Docs and Sheets read-only. It reads Google Chat spaces and
their messages only — it never creates, updates, deletes or changes
any membership.

## الحدود (Limits)

- النطاق الوحيد المستخدم للقراءة: `https://www.googleapis.com/auth/chat.spaces.readonly`
- العمليات المسموح بها فقط:
  - `spaces.list` — عرض مساحات Chat
  - `spaces.messages.list` — عرض رسائل مساحة واحدة
  - `spaces.messages.get` — قراءة رسالة واحدة
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `spaces.create` و
  `spaces.delete` و `messages.create` و `messages.update` و
  `messages.delete` وكل عمليات العضوية.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.chat_readonly import ChatReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
chat = ChatReadOnly(service)

chat.list_spaces()                                # all Chat spaces
chat.list_messages("spaces/AAAA...")              # messages of one space
chat.get_message("spaces/AAAA.../messages/BBBB...")  # one message
chat.get_message_text("spaces/AAAA.../messages/BBBB...")  # plain text only
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/chat_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`spaces.list` و `spaces.messages.list` و `spaces.messages.get`،
وأن أي محاولة `create` أو `update` أو `delete` أو تغيير عضوية
مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل إلى الخدمة،
وأن استخراج نص الرسالة يعمل على رسالة وهمية.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_chat_readonly.py` — الاختبارات (9 اختبارات)
- `TASK-016.md` — ملاحظة المهمة
- `README.md` — هذا الملف

## ملاحظة الرفع (Upload note)

هذا التكامل محفوظ محلياً فقط حسب قرار علي (2026-12-17): العمل
محلي، والرفع دفعة واحدة في النهاية. الفرع المقترح للرفع:
`orion/TASK-016-chat-readonly` من `main` عند `d3384a5a`.
لا دفع ولا PR ولا تعليق على GitHub من هذه المهمة.
