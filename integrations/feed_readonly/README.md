# قارئ RSS/Atom — قراءة فقط (Read-only)

تكامل قراءة فقط في المشروع، بنفس نمط Gmail و Google Calendar و
Google Drive قراءة فقط. يجلب خلاصات RSS 2.0 و Atom ويقرأ مدخلاتها
فقط — لا ينشر، لا يعدّل، لا يحذف، ولا يرسل أي اعتماد.

A read-only integration of the project, same pattern as Gmail,
Calendar and Drive read-only. It fetches RSS 2.0 and Atom feeds and
reads their entries only — it never posts, updates, deletes or sends
any credentials.

## الحدود (Limits)

- العملية الوحيدة المسموح بها: طلب HTTP `GET` واحد لجلب الخلاصة.
- التحليل محلي بـ `xml.etree.ElementTree` (stdlib): RSS 2.0
  (`<rss>/<channel>/<item>`) و Atom (`<feed>/<entry>`، مع دعم
  نطاقات XML).
- كل طريقة HTTP أخرى مرفوضة في `client.py`
  (`ReadOnlyViolationError`)، حتى لو كان الناقل يوفّرها — بما فيها
  `POST` و `PUT` و `PATCH` و `DELETE` و `HEAD` و `OPTIONS`.
- الفلترة (`get_latest` و `search_entries`) عمل محلي على مدخلات
  خلاصة واحدة مجلوبة — لا طلب شبكة إضافي.
- الحقول الناقصة تصبح `""`؛ XML مشوّه أو جذر غير معروف أو محتوى
  فارغ يرفع `FeedParseError`.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الخلاصات عامة
  وتُجلب دون اعتماد.

## الاستخدام (Usage)

```python
from integrations.feed_readonly import FeedReadOnly

reader = FeedReadOnly()  # urllib transport, stdlib only

feed = reader.fetch("https://example.com/feed.xml")
feed["type"]            # "rss" or "atom"
feed["title"]           # feed title
feed["entries"]         # [{"title", "link", "published", "summary"}, ...]

reader.get_latest("https://example.com/feed.xml", n=3)
reader.search_entries("https://example.com/feed.xml", "موسيقى")
```

لناقل مخصّص (مثلاً خلاصة مصادقاً عليها)، مرّر كائناً فيه
`request(method, url)` يعيد نص المستند:

```python
reader = FeedReadOnly(transport=my_transport)
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — ناقل وهمي يسجّل كل طلب، وعيّنات
XML حقيقية لـ RSS و Atom:

```bash
cd <snapshot-dir>
python3 -m unittest discover -s integrations/feed_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تصدر إلا طلبات `GET`،
وأن أي محاولة `POST` أو `PUT` أو `DELETE` أو `HEAD` مرفوضة برفع
`ReadOnlyViolationError` قبل أن تصل إلى الناقل، وأن التحليل يعمل
على RSS و Atom، وعلى الحقول الناقصة، وأن XML المشوّه مرفوض.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط، والتحليل
- `__init__.py` — الواجهة العامة
- `test_feed_readonly.py` — الاختبارات (18 اختباراً)
- `TASK-030.md` — ملاحظة المهمة
- `README.md` — هذا الملف
