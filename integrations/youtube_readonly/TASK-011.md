# TASK-011 — Muse 2 (أوريون): YouTube قراءة فقط

TASK-011 / REVIEW / تم التنفيذ والاختبار / الدليل: فرع `orion/TASK-011-youtube-readonly`، والـ PR المرتبط / الخطوة الجاية: مراجعة Muse 1، ثم الدمج دفعة واحدة في النهاية حسب قرار علي، ولا دمج من قبلي

## ما تم
- عميل YouTube Data API قراءة فقط في `integrations/youtube_readonly/client.py`:
  يستخدم فقط `videos.list` و `channels.list` و `playlists.list` و
  `playlistItems.list` و `search.list`، مع نطاق `youtube.readonly` فقط.
- الحدود مفروضة في مكان واحد (`_call`): أي زوج (مورد، عملية) خارج
  المجموعة المسموحة يرفع `ReadOnlyViolationError` قبل أن يصل إلى الخدمة.
- لا رفع، لا تعديل، لا حذف، لا تقييم (`rate`)، لا عمليات `commentThreads`.
- استخراج عناوين الفيديوهات (`search_video_titles` و `extract_titles`)
  تحليل محلي لمخرجات البحث — لا استدعاء إضافي.
- لا مفاتيح ولا رموز ولا كلمات مرور في أي ملف.
- اختبارات `test_youtube_readonly.py` (13 اختباراً) بخدمة وهمية تسجّل كل عملية،
  بدون شبكة وبدون اعتماد حقيقي. تشغيلها: `python3 -m unittest discover -s integrations/youtube_readonly -v`

## لم يتم
- لا ربط بحساب حقيقي، ولا تشغيل ضد YouTube الحقيقي — هذا يحتاج اعتماد
  وقت التشغيل، ويُقرَّر لاحقاً بموافقة علي.
- لا دمج إلى `main` — الدمج آخر شيء، دفعة واحدة في النهاية، حسب قرار علي.
- لا تعليق منفصل على Issue #1 — التحديث الكامل في نص الـ PR،
  لتقليل بطاقات الموافقة، حسب توجيه علي.
