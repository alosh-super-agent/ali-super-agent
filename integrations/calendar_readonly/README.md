# Google Calendar — قراءة فقط (Read-only)

ثاني تكامل في المشروع، بنفس نمط Gmail قراءة فقط. يعرض تقاويم Google
والأحداث فقط — لا ينشئ، لا يعدّل، لا ينقل، لا يحذف، ولا يراقب أي شيء.

Second integration of the project, same pattern as Gmail read-only. It
lists Google Calendars and events only — it never creates, updates,
moves, deletes or watches anything.

## الحدود (Limits)

- النطاق الوحيد المستخدم: `https://www.googleapis.com/auth/calendar.readonly`
- العمليات المسموح بها فقط:
  - `calendarList.list` — قائمة التقاويم
  - `events.list` — قائمة أحداث تقويم واحد
  - `events.get` — قراءة حدث واحد
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.calendar_readonly import CalendarReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
calendar = CalendarReadOnly(service)

calendar.list_calendars()                                    # calendars only
calendar.list_events("primary", max_results=10)              # events only
calendar.list_events("primary",
                     time_min="2026-12-18T00:00:00+03:00",
                     time_max="2026-12-19T00:00:00+03:00")  # a time window
calendar.get_event("primary", "e1")                          # one event
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/calendar_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`calendarList.list` و `events.list` و `events.get`،
وأن أي محاولة `insert` أو `update` أو `delete` أو `patch` أو `move`
أو `watch` أو غيرها مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل
إلى الخدمة.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_calendar_readonly.py` — الاختبارات (9 اختبارات)
- `TASK-004.md` — ملاحظة المهمة
- `README.md` — هذا الملف
