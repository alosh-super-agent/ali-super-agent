# TASK-020 — Muse 2 (أوريون): Google Admin SDK Directory قراءة فقط

TASK-020 / REVIEW / تم التنفيذ والاختبار / الدليل: الفرع المقترح
`orion/TASK-020-directory-readonly`، لقطة محلية
`~/workspace/repo-work/TASK-020-snapshot/` / الخطوة الجاية: الرفع
دفعة واحدة في النهاية مع باقي المهام، حسب قرار علي — لا دمج من قبلي،
ولا رفع ولا PR الآن

## ما تم
- عميل Google Admin SDK Directory قراءة فقط في
  `integrations/directory_readonly/client.py`: يستخدم فقط
  `users.list` و `users.get` و `groups.list` و `groups.get`، مع
  نطاقي `admin.directory.user.readonly` و
  `admin.directory.group.readonly` فقط.
- الحدود مفروضة في مكان واحد (`_call`): أي زوج (مورد، عملية) خارج
  المجموعة المسموحة يرفع `ReadOnlyViolationError` قبل أن يصل إلى الخدمة.
- لا إنشاء، لا تعديل، لا `patch`، لا حذف، لا `makeAdmin`، لا
  `undelete`، لا `watch`، ولا أي عملية على `members` إطلاقاً.
- استخراج عناوين البريد (`list_user_emails`) تحليل محلي لمخرجات
  `users.list` — لا استدعاء إضافي.
- لا مفاتيح ولا رموز ولا كلمات مرور في أي ملف.
- اختبارات `test_directory_readonly.py` (10 اختبارات) بخدمة وهمية
  تسجّل كل عملية، بدون شبكة وبدون اعتماد حقيقي. تشغيلها:
  `python3 -m unittest discover -s integrations/directory_readonly -v`

## لم يتم
- لا ربط بحساب حقيقي، ولا تشغيل ضد Directory API الحقيقي — هذا
  يحتاج اعتماد وقت التشغيل وتفويضاً على مستوى النطاق من مشرف
  Workspace، ويُقرَّر لاحقاً بموافقة علي.
- لا دفع ولا PR ولا تعليق على GitHub — العمل محلي فقط، والرفع دفعة
  واحدة في النهاية، حسب قرار علي (2026-12-17).
- لا دمج إلى `main` — الدمج آخر شيء، دفعة واحدة في النهاية، حسب قرار علي.
