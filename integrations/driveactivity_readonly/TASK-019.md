# TASK-019 — Muse 2 (أوريون): Google Drive Activity قراءة فقط

TASK-019 / REVIEW / تم التنفيذ والاختبار محلياً فقط / الدليل: مجلد اللقطة المحلي
`TASK-019-snapshot/integrations/driveactivity_readonly/`، الفرع المقترح
`orion/TASK-019-driveactivity-readonly` (من `main` عند `d3384a5a`) /
الخطوة الجاية: الرفع دفعة واحدة في النهاية مع باقي المهام، حسب قرار علي
بالعمل محلياً — لا دفع ولا PR ولا دمج من قبلي

## ما تم
- عميل Google Drive Activity قراءة فقط في
  `integrations/driveactivity_readonly/client.py`:
  يستخدم فقط `activity.query`، مع نطاق `drive.activity.readonly` فقط.
- الحدود مفروضة في مكان واحد (`_call`): أي زوج (مورد، عملية) خارج
  المجموعة المسموحة يرفع `ReadOnlyViolationError` قبل أن يصل إلى الخدمة.
- لا إنشاء، لا تعديل، لا حذف، لا نسخ، لا تصدير، لا تغيير صلاحيات،
  ولا أي عملية من واجهات Drive المجاورة (`files` و `permissions`
  و `comments` و `drives`).
- استخراج ملخصات النشاط (`get_activity_summaries` / `extract_activities`)
  تحليل محلي لمخرجات `activity.query` — لا استدعاء إضافي.
- لا مفاتيح ولا رموز ولا كلمات مرور في أي ملف.
- اختبارات `test_driveactivity_readonly.py` (10 اختبارات) بخدمة وهمية
  تسجّل كل عملية، بدون شبكة وبدون اعتماد حقيقي. تشغيلها:
  `python3 -m unittest discover -s integrations/driveactivity_readonly -v`
  من مجلد اللقطة `TASK-019-snapshot`.

## لم يتم
- لا ربط بحساب حقيقي، ولا تشغيل ضد Google Drive Activity الحقيقي — هذا
  يحتاج اعتماد وقت التشغيل، ويُقرَّر لاحقاً بموافقة علي.
- لا دفع إلى GitHub، لا فرع على GitHub، لا PR، لا تعليق على Issue #1 —
  العمل محلي فقط، والرفع دفعة واحدة في النهاية، حسب قرار علي.
- لا دمج إلى `main` — الدمج آخر شيء، دفعة واحدة في النهاية، حسب قرار علي.
