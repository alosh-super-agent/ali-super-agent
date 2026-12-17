# TASK-003 — Muse 2 (أوريون): Gmail قراءة فقط

TASK-003 / REVIEW / تم التنفيذ والاختبار / الدليل: فرع `orion/TASK-003-gmail-readonly`، والـ PR المرتبط / الخطوة الجاية: مراجعة Muse 1، ثم موافقة علي، ولا دمج من قبلي

## ما تم
- عميل Gmail قراءة فقط في `integrations/gmail_readonly/client.py`:
  يستخدم فقط `users.messages.list` و `users.messages.get`،
  مع نطاق `gmail.readonly` فقط.
- الحدود مفروضة في مكان واحد (`_call`): أي عملية خارج `{list, get}`
  ترفع `ReadOnlyViolationError` قبل أن تصل إلى الخدمة.
- لا إرسال، لا حذف، لا أرشفة، لا تغيير labels، لا تعديل.
- لا مفاتيح ولا رموز ولا كلمات مرور في أي ملف.
- اختبارات `test_gmail_readonly.py` (9 اختبارات) بخدمة وهمية تسجّل كل عملية،
  بدون شبكة وبدون اعتماد حقيقي. تشغيلها: `python3 -m unittest discover -s integrations/gmail_readonly -v`

## لم يتم
- لا ربط بحساب حقيقي، ولا تشغيل ضد Gmail الحقيقي — هذا يحتاج اعتماد
  وقت التشغيل، ويُقرَّر لاحقاً بموافقة علي.
- لا دمج إلى `main` — الدمج فقط بعد مراجعة Muse 1 وموافقة علي.
