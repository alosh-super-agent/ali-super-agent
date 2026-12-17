# TASK-027 — Muse 2 (أوريون): OpenStreetMap Nominatim قراءة فقط

TASK-027 / REVIEW / تم التنفيذ والاختبار محلياً فقط / الدليل: مجلد محلي
`~/workspace/repo-work/TASK-027-snapshot/integrations/geocode_readonly/`،
الفرع المقترح `orion/TASK-027-geocode-readonly` (من `main` عند `d3384a5a`)،
لم يُدفع ولم يُفتح PR ولم يُنشر أي تعليق، حسب قرار علي: العمل محلي
والرفع دفعة واحدة في النهاية / الخطوة الجاية: الرفع الجماعي في النهاية

## ما تم
- عميل OpenStreetMap Nominatim قراءة فقط في
  `integrations/geocode_readonly/client.py`: يستخدم فقط GET على
  `/search` و `/reverse`، بلا مفتاح API وبلا اعتماد.
- الحدود مفروضة في مكان واحد (`_call`): أي زوج (نقطة، طريقة) خارج
  المجموعة المسموحة يرفع `ReadOnlyViolationError` قبل أن يصل إلى
  الشبكة — لا POST ولا PUT ولا DELETE ولا PATCH ولا `lookup` ولا
  `details` ولا `status`.
- سياسة استخدام Nominatim محترمة في الكود: ترويسة `User-Agent`
  وصفية في كل طلب، وطلب واحد في الثانية كحد أقصى، مع تأخير تلقائي
  للطلبات المتقاربة.
- استخراج اسم المكان والإحداثيات (`extract_display_name` و
  `extract_coordinates`) تحليل محلي — لا استدعاء إضافي.
- لا مفاتيح ولا رموز ولا كلمات مرور في أي ملف.
- اختبارات `test_geocode_readonly.py` (12 اختباراً) بناقل وهمي يسجّل
  كل عملية، بدون شبكة وبدون اعتماد حقيقي. تشغيلها:
  `python3 -m unittest discover -s integrations/geocode_readonly -v`
  من جذر اللقطة `TASK-027-snapshot`.

## لم يتم
- لا تشغيل ضد Nominatim الحقيقي — يحتاج شبكة فقط، بلا اعتماد،
  ويُقرَّر لاحقاً بموافقة علي.
- لا دفع ولا فرع ولا PR ولا تعليق على GitHub — العمل محلي فقط حسب
  قرار علي، والرفع دفعة واحدة في النهاية.
- لا دمج إلى `main` — الدمج آخر شيء، دفعة واحدة في النهاية.
