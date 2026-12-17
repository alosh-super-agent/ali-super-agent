# TASK-031 — Muse 2 (أوريون): Hacker News قراءة فقط

TASK-031 / REVIEW / تم التنفيذ والاختبار / الدليل: الفرع المقترح
`orion/TASK-031-hackernews-readonly` (من `main` عند `d3384a5a`)،
والملفات في `~/workspace/repo-work/TASK-031-snapshot/` / الخطوة
الجاية: الرفع دفعة واحدة في النهاية حسب قرار علي (عمل محلي فقط،
لا دفع إلى GitHub ولا PR ولا تعليق)، ثم الدمج دفعة واحدة في النهاية

## ما تم
- عميل Hacker News قراءة فقط في
  `integrations/hackernews_readonly/client.py`: يستخدم فقط طلبات
  HTTP GET إلى `hacker-news.firebaseio.com/v0` — `topstories` و
  `newstories` و `beststories` و `item` — بدون مفتاح API وبدون اعتماد.
- الحدود مفروضة في مكان واحد (`_call`): أي زوج (نقطة نهاية، طريقة)
  خارج المجموعة المسموحة يرفع `ReadOnlyViolationError` قبل أن يصل
  إلى النقل — بما فيها `POST` و `PUT` و `DELETE` و `PATCH` ونقاط
  النهاية غير المسموحة مثل `user` و `updates`.
- جلب قصة مع تعليقاتها (`get_story_with_comments`) تجميع محلي من
  استدعاءات GET فقط، مع عمق قابل للتحكم (0 = القصة فقط).
- لا مفاتيح ولا رموز ولا كلمات مرور في أي ملف — لا اعتماد أصلاً.
- اختبارات `test_hackernews_readonly.py` (14 اختباراً) بنقل وهمي
  يسجّل كل استدعاء وعيّنات JSON حقيقية الشكل، بدون شبكة وبدون
  اعتماد حقيقي. تشغيلها:
  `python3 -m unittest discover -s integrations/hackernews_readonly -v`
  من جذر اللقطة `~/workspace/repo-work/TASK-031-snapshot/`

## لم يتم
- لا تشغيل ضد Hacker News الحقيقي — الاختبارات بنقل وهمي فقط؛
  التشغيل الحقيقي لا يحتاج اعتماداً، فقط شبكة.
- لا دفع إلى GitHub ولا فرع ولا PR ولا تعليق على Issue #1 — عمل
  محلي فقط حسب قرار علي: الرفع دفعة واحدة في النهاية.
- لا دمج إلى `main` — الدمج آخر شيء، دفعة واحدة في النهاية،
  حسب قرار علي.
