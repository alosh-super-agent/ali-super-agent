# TASK-032 — Muse 2 (أوريون): Open Library قراءة فقط

TASK-032 / REVIEW / تم التنفيذ والاختبار محلياً فقط / الدليل: مجلد محلي
`~/workspace/repo-work/TASK-032-snapshot/integrations/openlibrary_readonly/`،
الفرع المقترح `orion/TASK-032-openlibrary-readonly` (من `main` عند `d3384a5a`)،
لم يُدفع ولم يُفتح PR ولم يُنشر أي تعليق، حسب قرار علي: العمل محلي
والرفع دفعة واحدة في النهاية / الخطوة الجاية: الرفع الجماعي في النهاية

## ما تم
- عميل Open Library قراءة فقط في
  `integrations/openlibrary_readonly/client.py`: يستخدم فقط طلبات
  GET إلى `openlibrary.org` على سبع نقاط نهاية عامة (`search.json`
  و `search/authors.json` و `search/subjects.json` و `works` و
  `authors` و `books` و `subjects`)، بلا مفتاح API وبلا حساب وبلا
  اعتماد.
- الحدود مفروضة في مكان واحد (`_call`): أي زوج (نقطة، طريقة) خارج
  المجموعة المسموحة يرفع `ReadOnlyViolationError` قبل أن يصل إلى
  الشبكة — لا POST ولا PUT ولا DELETE ولا PATCH، ولا نقاط نهاية
  الكتابة (`account` و `borrow` و `loans` و `ratings` و `lists`...).
  النقل الافتراضي (`urllib`، مكتبة قياسية فقط) يرفض أيضاً أي طريقة
  غير GET.
- ترويسة `User-Agent` وصفية في كل طلب، كما يطلب Open Library.
- البحث عن الكتب والمؤلفين والمواضيع، وقراءة عمل أو مؤلف أو طبعة أو
  موضوع بالمفتاح (`OL123W` / `OL123A` / `OL123M`)، مع تحقق من صيغة
  المفتاح قبل الطلب. استخراج العناوين والأسماء والمفاتيح
  (`extract_titles` و `extract_work_title` و `extract_author_name`
  و `extract_work_author_names` و `extract_book_keys`) تحليل محلي —
  لا استدعاء إضافي.
- لا مفاتيح ولا رموز ولا كلمات مرور في أي ملف.
- اختبارات `test_openlibrary_readonly.py` بناقل وهمي يسجّل كل طلب
  وعيّنات JSON، بدون شبكة وبدون اعتماد حقيقي. تشغيلها:
  `python3 -m unittest discover -s integrations/openlibrary_readonly -v`
  من جذر اللقطة `TASK-032-snapshot`.

## لم يتم
- لا تشغيل ضد Open Library الحقيقي — يحتاج شبكة فقط، بلا اعتماد،
  ويُقرَّر لاحقاً بموافقة علي.
- لا دفع ولا فرع ولا PR ولا تعليق على GitHub — العمل محلي فقط حسب
  قرار علي، والرفع دفعة واحدة في النهاية.
- لا دمج إلى `main` — الدمج آخر شيء، دفعة واحدة في النهاية.
