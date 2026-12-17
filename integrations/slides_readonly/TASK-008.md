# TASK-008 — Muse 2 (أوريون): Google Slides قراءة فقط

TASK-008 / REVIEW / تم التنفيذ والاختبار / الدليل: فرع `orion/TASK-008-slides-readonly`، والـ PR المرتبط / الخطوة الجاية: مراجعة Muse 1، ثم الدمج دفعة واحدة في النهاية حسب قرار علي، ولا دمج من قبلي

## ما تم
- عميل Google Slides قراءة فقط في `integrations/slides_readonly/client.py`:
  يستخدم فقط `presentations.get` و `presentations.pages.get`،
  مع نطاق `presentations.readonly` فقط.
- الحدود مفروضة في مكان واحد (`_call`): أي زوج (مورد، عملية) خارج
  المجموعة المسموحة يرفع `ReadOnlyViolationError` قبل أن يصل إلى الخدمة.
- لا إنشاء، لا تعديل، لا `batchUpdate`، لا حذف، لا تغيير صلاحيات.
- استخراج نص العرض (`get_presentation_text`) تحليل محلي لمخرجات
  `presentations.get` — لا استدعاء إضافي.
- لا مفاتيح ولا رموز ولا كلمات مرور في أي ملف.
- اختبارات `test_slides_readonly.py` (10 اختبارات) بخدمة وهمية تسجّل كل عملية،
  بدون شبكة وبدون اعتماد حقيقي. تشغيلها: `python3 -m unittest discover -s integrations/slides_readonly -v`

## لم يتم
- لا ربط بحساب حقيقي، ولا تشغيل ضد Google Slides الحقيقي — هذا يحتاج اعتماد
  وقت التشغيل، ويُقرَّر لاحقاً بموافقة علي.
- لا دمج إلى `main` — الدمج آخر شيء، دفعة واحدة في النهاية، حسب قرار علي.
- لا تعليق منفصل على Issue #1 — التحديث الكامل في نص الـ PR،
  لتقليل بطاقات الموافقة، حسب توجيه علي.
