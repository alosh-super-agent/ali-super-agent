# TASK-013 — Muse 2 (أوريون): Google Photos قراءة فقط

TASK-013 / REVIEW / تم التنفيذ والاختبار / الدليل: فرع `orion/TASK-013-photos-readonly`، والـ PR المرتبط / الخطوة الجاية: مراجعة Muse 1، ثم الدمج دفعة واحدة في النهاية حسب قرار علي، ولا دمج من قبلي

## ما تم
- عميل Google Photos قراءة فقط في `integrations/photos_readonly/client.py`:
  يستخدم فقط `mediaItems.list` و `mediaItems.search` و `mediaItems.get`
  و `albums.list`، مع نطاق `photoslibrary.readonly` فقط.
- الحدود مفروضة في مكان واحد (`_call`): أي زوج (مورد، عملية) خارج
  المجموعة المسموحة يرفع `ReadOnlyViolationError` قبل أن يصل إلى الخدمة.
- لا إنشاء، لا تعديل، لا `batchCreate`، لا حذف، لا مشاركة ألبومات.
- لا مفاتيح ولا رموز ولا كلمات مرور في أي ملف.
- اختبارات `test_photos_readonly.py` (10 اختبارات) بخدمة وهمية تسجّل كل عملية،
  بدون شبكة وبدون اعتماد حقيقي. تشغيلها: `python3 -m unittest discover -s integrations/photos_readonly -v`

## لم يتم
- لا ربط بحساب حقيقي، ولا تشغيل ضد Google Photos الحقيقي — هذا يحتاج اعتماد
  وقت التشغيل، ويُقرَّر لاحقاً بموافقة علي.
- لا دمج إلى `main` — الدمج آخر شيء، دفعة واحدة في النهاية، حسب قرار علي.
- لا تعليق منفصل على Issue #1 — التحديث الكامل في نص الـ PR،
  لتقليل بطاقات الموافقة، حسب توجيه علي.
