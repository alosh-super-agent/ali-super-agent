# TASK-023 — Muse 2 (أوريون): Google Places قراءة فقط

TASK-023 / REVIEW / تم التنفيذ والاختبار / الدليل: لقطة محلية
`TASK-023-snapshot/integrations/places_readonly/`، الفرع المقترح
`orion/TASK-023-places-readonly` (من `main` عند `d3384a5a`) / الخطوة
الجاية: الرفع دفعة واحدة في النهاية حسب قرار علي (عمل محلي فقط،
بدون دفع أو PR أو تعليق على GitHub)، ثم الدمج دفعة واحدة في النهاية،
ولا دمج من قبلي

## ما تم
- عميل Google Places قراءة فقط في
  `integrations/places_readonly/client.py`: يستخدم فقط
  `places.searchText` و `places.get` من Places API (New).
- الحدود مفروضة في مكان واحد (`_call`): أي زوج (مورد، عملية) خارج
  المجموعة المسموحة يرفع `ReadOnlyViolationError` قبل أن يصل إلى
  الخدمة — بما فيها `searchNearby` و `autocomplete` (عمليتا قراءة لا
  يستخدمهما هذا العميل) وكل عمليات الكتابة.
- مفتاح Places API يمرَّر وقت التشغيل فقط (وسيط `api_key` أو متغير
  البيئة `GOOGLE_PLACES_API_KEY`)؛ العميل يستخدم مكتبة Python
  القياسية فقط (`urllib`)، ولا مفاتيح ولا رموز في أي ملف.
- استخراج ملخص المكان (`get_place_summary`) تحليل محلي لمخرجات
  `places.get` — لا استدعاء إضافي.
- اختبارات `test_places_readonly.py` (11 اختباراً) بخدمة وهمية تسجّل
  كل عملية، بدون شبكة وبدون مفتاح حقيقي. تشغيلها:
  `python3 -m unittest discover -s integrations/places_readonly -v`

## لم يتم
- لا ربط بحساب حقيقي ولا مفتاح API حقيقي، ولا تشغيل ضد Places API
  الحقيقي — هذا يحتاج مفتاح وقت التشغيل، ويُقرَّر لاحقاً بموافقة علي.
- لا دفع إلى GitHub ولا فرع ولا PR ولا تعليق — عمل محلي فقط حسب
  قرار علي (الرفع دفعة واحدة في النهاية).
- لا دمج إلى `main` — الدمج آخر شيء، دفعة واحدة في النهاية، حسب قرار علي.
