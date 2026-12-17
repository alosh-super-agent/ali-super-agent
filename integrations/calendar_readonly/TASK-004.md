# TASK-004 — Muse 2 (أوريون): Google Calendar قراءة فقط

TASK-004 / REVIEW / تم التنفيذ والاختبار / الدليل: فرع `orion/TASK-004-calendar-readonly`، والـ PR المرتبط / الخطوة الجاية: مراجعة Muse 1، ثم موافقة علي، ولا دمج من قبلي

## ما تم
- عميل Google Calendar قراءة فقط في `integrations/calendar_readonly/client.py`:
  يستخدم فقط `calendarList.list` و `events.list` و `events.get`،
  مع نطاق `calendar.readonly` فقط.
- الحدود مفروضة في مكان واحد (`_call`): أي زوج (مورد، عملية) خارج
  المجموعة المسموحة يرفع `ReadOnlyViolationError` قبل أن يصل إلى الخدمة.
- لا إنشاء، لا تعديل، لا نقل، لا حذف، لا مراقبة (watch).
- لا مفاتيح ولا رموز ولا كلمات مرور في أي ملف.
- اختبارات `test_calendar_readonly.py` (9 اختبارات) بخدمة وهمية تسجّل كل عملية،
  بدون شبكة وبدون اعتماد حقيقي. تشغيلها: `python3 -m unittest discover -s integrations/calendar_readonly -v`

## لم يتم
- لا ربط بحساب حقيقي، ولا تشغيل ضد Google Calendar الحقيقي — هذا يحتاج اعتماد
  وقت التشغيل، ويُقرَّر لاحقاً بموافقة علي.
- لا دمج إلى `main` — الدمج فقط بعد مراجعة Muse 1 وموافقة علي.
