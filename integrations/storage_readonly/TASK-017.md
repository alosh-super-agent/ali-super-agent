# TASK-017 — Muse 2 (أوريون): Google Cloud Storage قراءة فقط

TASK-017 / REVIEW / تم التنفيذ والاختبار محلياً / الدليل: مجلد اللقطة المحلي
`workspace/repo-work/TASK-017-snapshot/`، الفرع المقترح
`orion/TASK-017-storage-readonly` (من `main` عند `d3384a5a`) / الخطوة
الجاية: الرفع دفعة واحدة في النهاية حسب قرار علي، ولا دمج من قبلي

## ما تم
- عميل Google Cloud Storage قراءة فقط في
  `integrations/storage_readonly/client.py`: يستخدم فقط `buckets.list`
  و `buckets.get` و `objects.list` و `objects.get`، مع نطاق
  `devstorage.read_only` فقط.
- الحدود مفروضة في مكان واحد (`_call`): أي زوج (مورد، عملية) خارج
  المجموعة المسموحة يرفع `ReadOnlyViolationError` قبل أن يصل إلى الخدمة.
- لا إنشاء، لا تعديل، لا حذف، لا `copy` ولا `rewrite` ولا `compose`،
  لا تغيير صلاحيات، ولا تنزيل محتوى الملفات (`objects.get` بيانات
  وصفية فقط، بدون `alt=media`).
- لا مفاتيح ولا رموز ولا كلمات مرور في أي ملف.
- اختبارات `test_storage_readonly.py` (10 اختبارات) بخدمة وهمية تسجّل كل
  عملية، بدون شبكة وبدون اعتماد حقيقي. تشغيلها:
  `python3 -m unittest discover -s integrations/storage_readonly -v`

## لم يتم
- لا دفع ولا فرع على GitHub ولا PR ولا تعليق على Issue #1 — الشغل
  محلي فقط حسب قرار علي (23:35)، والرفع دفعة واحدة في النهاية.
- لا ربط بحساب حقيقي، ولا تشغيل ضد Google Cloud Storage الحقيقي —
  هذا يحتاج اعتماد وقت التشغيل، ويُقرَّر لاحقاً بموافقة علي.
- لا دمج إلى `main` — الدمج آخر شيء، دفعة واحدة في النهاية، حسب قرار علي.
