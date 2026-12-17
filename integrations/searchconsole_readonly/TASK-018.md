# TASK-018 — Muse 2 (أوريون): Google Search Console قراءة فقط

TASK-018 / REVIEW / تم التنفيذ والاختبار محلياً فقط / الدليل: الفرع المقترح
`orion/TASK-018-searchconsole-readonly` (من `main` عند `d3384a5a`)،
الملفات في `~/workspace/repo-work/TASK-018-snapshot/` / الخطوة الجاية:
الرفع دفعة واحدة في النهاية حسب قرار علي (عمل محلي فقط)، ولا دمج من قبلي

## ما تم
- عميل Google Search Console قراءة فقط في
  `integrations/searchconsole_readonly/client.py`: يستخدم فقط
  `sites.list` و `sites.get` و `searchanalytics.query` و `sitemaps.list`،
  مع نطاق `webmasters.readonly` فقط.
- الحدود مفروضة في مكان واحد (`_call`): أي زوج (مورد، عملية) خارج
  المجموعة المسموحة يرفع `ReadOnlyViolationError` قبل أن يصل إلى الخدمة.
- لا إضافة موقع، لا حذف، لا تقديم خريطة موقع، لا تعديل.
- ترتيب أهم الاستعلامات (`top_queries`) تحليل محلي لمخرجات
  `searchanalytics.query` — لا استدعاء إضافي.
- لا مفاتيح ولا رموز ولا كلمات مرور في أي ملف.
- اختبارات `test_searchconsole_readonly.py` (9 اختبارات) بخدمة وهمية
  تسجّل كل عملية، بدون شبكة وبدون اعتماد حقيقي. تشغيلها:
  `python3 -m unittest discover -s integrations/searchconsole_readonly -v`

## لم يتم
- لا دفع إلى GitHub، لا فرع على GitHub، لا PR، لا تعليق على Issue #1 —
  عمل محلي فقط حسب قرار علي (2026-12-17 ~23:35)، والرفع دفعة واحدة
  في النهاية.
- لا ربط بحساب حقيقي، ولا تشغيل ضد Search Console الحقيقي — هذا يحتاج
  اعتماد وقت التشغيل، ويُقرَّر لاحقاً بموافقة علي.
- لا دمج إلى `main` — الدمج آخر شيء، دفعة واحدة في النهاية، حسب قرار علي.
