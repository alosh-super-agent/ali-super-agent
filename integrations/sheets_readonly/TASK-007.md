# TASK-007 — Muse 2 (أوريون): Google Sheets قراءة فقط

TASK-007 / REVIEW / تم التنفيذ والاختبار / الدليل: فرع `orion/TASK-007-sheets-readonly`، والـ PR المرتبط / الخطوة الجاية: مراجعة Muse 1، ثم الدمج دفعة واحدة في النهاية حسب قرار علي، ولا دمج من قبلي

## ما تم
- عميل Google Sheets قراءة فقط في `integrations/sheets_readonly/client.py`:
  يستخدم فقط `spreadsheets.get` و `spreadsheets.values.get` و
  `spreadsheets.values.batchGet`، مع نطاق `spreadsheets.readonly` فقط.
- الحدود مفروضة في مكان واحد (`_call`): أي زوج (مورد، عملية) خارج
  المجموعة المسموحة يرفع `ReadOnlyViolationError` قبل أن يصل إلى الخدمة.
- لا إنشاء، لا تعديل، لا `append`، لا `clear`، لا `batchUpdate`، لا حذف.
- استخراج أسماء الأوراق (`get_sheet_names`) وتحويل القيم إلى سجلات
  (`get_range_records`) تحليل محلي لمخرجات `get` — لا استدعاء إضافي.
- لا مفاتيح ولا رموز ولا كلمات مرور في أي ملف.
- اختبارات `test_sheets_readonly.py` (10 اختبارات) بخدمة وهمية تسجّل كل عملية،
  بدون شبكة وبدون اعتماد حقيقي. تشغيلها: `python3 -m unittest discover -s integrations/sheets_readonly -v`

## لم يتم
- لا ربط بحساب حقيقي، ولا تشغيل ضد Google Sheets الحقيقي — هذا يحتاج اعتماد
  وقت التشغيل، ويُقرَّر لاحقاً بموافقة علي.
- لا دمج إلى `main` — الدمج آخر شيء، دفعة واحدة في النهاية، حسب قرار علي.
- لا تعليق منفصل على Issue #1 — التحديث الكامل في نص الـ PR،
  لتقليل بطاقات الموافقة، حسب توجيه علي.
