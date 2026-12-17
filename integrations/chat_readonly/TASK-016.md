# TASK-016 — Muse 2 (أوريون): Google Chat قراءة فقط

TASK-016 / REVIEW / تم التنفيذ والاختبار محلياً فقط / الدليل: مجلد
`~/workspace/repo-work/TASK-016-snapshot/integrations/chat_readonly/`،
والفرع المقترح `orion/TASK-016-chat-readonly` (من `main` عند `d3384a5a`)
للرفع دفعة واحدة في النهاية / الخطوة الجاية: الرفع الجماعي النهائي مع
باقي المهام، ثم مراجعة Muse 1

## ما تم
- عميل Google Chat قراءة فقط في `integrations/chat_readonly/client.py`:
  يستخدم فقط `spaces.list` و `spaces.messages.list` و
  `spaces.messages.get`، مع نطاق `chat.spaces.readonly` فقط.
- الحدود مفروضة في مكان واحد (`_call`): أي زوج (مورد، عملية) خارج
  المجموعة المسموحة يرفع `ReadOnlyViolationError` قبل أن يصل إلى الخدمة.
- لا إنشاء، لا تعديل، لا حذف، لا تغيير عضويات.
- استخراج نص الرسالة (`get_message_text`) تحليل محلي لمخرجات
  `spaces.messages.get` — لا استدعاء إضافي.
- لا مفاتيح ولا رموز ولا كلمات مرور في أي ملف.
- اختبارات `test_chat_readonly.py` (9 اختبارات) بخدمة وهمية تسجّل كل عملية،
  بدون شبكة وبدون اعتماد حقيقي. تشغيلها: `python3 -m unittest discover -s integrations/chat_readonly -v`

## لم يتم — حسب قرار علي (2026-12-17)
- لا دفع إلى GitHub، لا فرع على GitHub، لا PR، لا تعليق على Issue #1.
  العمل محلي فقط، والرفع دفعة واحدة في النهاية.
- لا ربط بحساب حقيقي، ولا تشغيل ضد Google Chat الحقيقي — هذا يحتاج اعتماد
  وقت التشغيل، ويُقرَّر لاحقاً بموافقة علي.
- لا دمج إلى `main` — الدمج آخر شيء، دفعة واحدة في النهاية.
