# Hacker News — قراءة فقط (Read-only)

تكامل قراءة فقط جديد في المشروع، بنفس نمط التكاملات السابقة
(Nominatim و Feed reader وغيرها). يعرض قصص Hacker News وتعليقاتها
فقط — لا ينشر، لا يصوّت، لا يعلّق، ولا يغيّر أي شيء.

A new read-only integration in the project, same pattern as the
earlier ones (Nominatim, Feed reader, and others). It reads Hacker
News stories and their comments only — it never posts, votes,
comments, or changes anything.

## الحدود (Limits)

- لا مفتاح API ولا اعتماد — واجهة Hacker News عامة ومجانية:
  `https://hacker-news.firebaseio.com/v0`
- العمليات المسموح بها فقط (كلها HTTP GET):
  - `topstories` — معرّفات القصص الأعلى
  - `newstories` — معرّفات أحدث القصص
  - `beststories` — معرّفات أفضل القصص
  - `item` — عنصر واحد (قصة، تعليق، وظيفة، استطلاع) حسب المعرّف
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان النقل يوفّرها — بما فيها `POST` و `PUT` و `DELETE` و
  `PATCH`، ونقاط النهاية غير المسموحة مثل `user` و `updates`.
- جلب قصة مع تعليقاتها (`get_story_with_comments`) تجميع محلي من
  استدعاءات GET فقط — لا نوع آخر من الطلبات.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. لا اعتماد أصلاً.

## الاستخدام (Usage)

```python
from integrations.hackernews_readonly import HackerNewsReadOnly, build_client

hn = build_client()

hn.get_top_stories(5)                    # top 5 stories
hn.get_new_stories(5)                    # newest 5 stories
hn.get_best_stories(5)                   # best 5 stories
hn.get_item(8863)                        # one item by id
hn.get_story_with_comments(8863)         # story + direct comments
hn.get_story_with_comments(8863, depth=2)  # story + comments + replies
```

التشغيل الحقيقي لا يحتاج أي تثبيت إضافي — المكتبة القياسية فقط
(`urllib`).

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — نقل وهمي يسجّل كل استدعاء، مع عيّنات
JSON حقيقية الشكل لقصة وتعليقات:

```bash
python3 -m unittest discover -s integrations/hackernews_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تصدر إلا طلبات GET، وأن أي
محاولة `POST` أو `PUT` أو `DELETE` أو `PATCH` أو نقطة نهاية غير
مسموحة مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل إلى النقل،
وأن تحليل القصص والتعليقات (بما فيها العمق) يعمل.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_hackernews_readonly.py` — الاختبارات (14 اختباراً)
- `TASK-031.md` — ملاحظة المهمة
- `README.md` — هذا الملف
