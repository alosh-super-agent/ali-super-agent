# Google Tasks — قراءة فقط (Read-only)

ثامن تكامل في المشروع، بنفس نمط Gmail و Google Calendar و Google Drive
و Google Docs و Google Sheets و Google Slides و Google Contacts قراءة
فقط. يعرض قوائم المهام والمهام فقط — لا ينشئ، لا يعدّل، لا ينقل، لا
يمسح، ولا يحذف أي قائمة مهام أو مهمة.

Eighth integration of the project, same pattern as Gmail, Calendar,
Drive, Docs, Sheets, Slides and Contacts read-only. It reads task
lists and tasks only — it never creates, updates, moves, clears or
deletes any task list or task.

## الحدود (Limits)

- النطاق الوحيد المستخدم للقراءة: `https://www.googleapis.com/auth/tasks.readonly`
- العمليات المسموح بها فقط:
  - `tasklists.list` — قائمة قوائم المهام
  - `tasklists.get` — قراءة قائمة مهام واحدة
  - `tasks.list` — قائمة المهام في قائمة واحدة
  - `tasks.get` — قراءة مهمة واحدة
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `tasklists.insert` و
  `tasklists.update` و `tasklists.delete` و `tasks.insert` و
  `tasks.update` و `tasks.delete` و `tasks.patch` و `tasks.move` و
  `tasks.clear`.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.tasks_readonly import TasksReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
tasks = TasksReadOnly(service)

tasks.list_tasklists()                    # all task lists
tasks.get_tasklist("tasklist-id")         # one task list
tasks.list_tasks("tasklist-id")           # tasks in a list
tasks.list_open_tasks("tasklist-id")      # not-yet-completed tasks
tasks.get_task("tasklist-id", "task-id")  # one task
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/tasks_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`tasklists.list` و `tasklists.get` و `tasks.list` و `tasks.get`،
وأن أي محاولة `insert` أو `update` أو `patch` أو `delete` أو `move`
أو `clear` مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل
إلى الخدمة.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_tasks_readonly.py` — الاختبارات (10 اختبارات)
- `TASK-010.md` — ملاحظة المهمة
- `README.md` — هذا الملف
