# TASK-024 — Muse 2 (أوريون): Google Maps Directions قراءة فقط

TASK-024 / REVIEW (محلي) / تم التنفيذ والاختبار محلياً / الدليل: مجلد اللقطة المحلي `workspace/repo-work/TASK-024-snapshot/`، الفرع المقترح `orion/TASK-024-directions-readonly` (من `main` عند `d3384a5a`) / الخطوة الجاية: الرفع دفعة واحدة في النهاية حسب قرار علي، ولا دمج من قبلي

## ما تم
- عميل Google Maps Directions قراءة فقط في `integrations/directions_readonly/client.py`:
  يستخدم فقط GET على `directions/json` و `distancematrix/json`،
  مع مفتاح Google Maps API يمرَّر وقت التشغيل فقط
  (وسيط `api_key=` أو متغيّر البيئة `GOOGLE_MAPS_API_KEY`).
- الحدود مفروضة في مكان واحد (`_call`): أي زوج (مورد، عملية) خارج
  المجموعة المسموحة يرفع `ReadOnlyViolationError` قبل أن يصل إلى
  الشبكة؛ والنقل الافتراضي (`urllib`) يرفض أي طريقة غير GET.
- لا POST ولا PUT ولا DELETE، ولا geocode ولا places ولا elevation
  ولا roads ولا أي نقطة أخرى.
- تلخيص المسارات (`get_route_summary`) وتلخيص المصفوفة
  (`get_matrix_summary`) تحليل محلي لمخرجات الاستدعاء الواحد —
  لا استدعاء إضافي.
- المفتاح لا يُحفَظ في أي ملف، ولا يُسجَّل، ولا يظهر في `repr`.
- لا مفاتيح ولا رموز ولا كلمات مرور في أي ملف.
- اختبارات `test_directions_readonly.py` (12 اختباراً) بنقل وهمي
  يسجّل كل عملية، بدون شبكة وبدون مفتاح حقيقي. تشغيلها:
  `python3 -m unittest discover -s integrations/directions_readonly -v`

## لم يتم
- لا ربط بحساب حقيقي، ولا تشغيل ضد Google Maps الحقيقي — هذا يحتاج
  مفتاح API وقت التشغيل، ويُقرَّر لاحقاً بموافقة علي.
- لا دفع إلى GitHub، لا فرع على GitHub، لا PR، لا تعليق على Issue #1
  — الشغل محلي فقط حسب قرار علي (23:35): الرفع دفعة واحدة في النهاية.
- لا دمج إلى `main` — الدمج آخر شيء، دفعة واحدة في النهاية، حسب قرار علي.
