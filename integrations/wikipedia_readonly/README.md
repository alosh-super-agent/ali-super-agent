# Wikipedia — قراءة فقط (Read-only)

تكامل جديد في المشروع، بنفس نمط Gmail و Google Calendar و Google Drive
و Google Docs قراءة فقط. يقرأ ملخصات المقالات والبحث والنصوص وروابط
اللغات من ويكيبيديا فقط — لا يحرّر، لا ينشئ، لا يرفع، لا يحذف، ولا ينقل
أي شيء إطلاقاً.

New integration of the project, same pattern as Gmail, Calendar, Drive
and Docs read-only. It reads article summaries, search results, extracts
and language links from Wikipedia only — it never edits, creates,
uploads, deletes or moves anything.

## الحدود (Limits)

- بلا مفتاح وبلا حساب وبلا نطاق OAuth: نقاط القراءة في ويكيبيديا عامة.
  لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو.
- العمليات المسموح بها فقط، وكلها GET:
  - `summary.get` — ملخص مقال واحد (REST API)
  - `search.list` — البحث النصي الكامل (Action API)
  - `extract.get` — النص المستخرج لمقال واحد (Action API)
  - `langlinks.get` — روابط المقال في لغات أخرى (Action API)
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)، حتى
  لو كان الناقل يوفّرها — بما فيها `edit` و `upload` و `delete` و `move`
  و `protect` و `block` وكل طرق HTTP غير GET. الناقل يرفض أيضاً أي مضيف
  خارج `*.wikipedia.org`.
- كل طلب يحمل `User-Agent` يعرّف العميل، كما تطلب ويكيبيديا.

## الاستخدام (Usage)

```python
from integrations.wikipedia_readonly import WikipediaReadOnly, build_client

wiki = build_client(language="en")          # أو build_client(language="ar")
wiki = WikipediaReadOnly(language="ar")     # الناقل الافتراضي urllib

wiki.get_summary("Albert Einstein")         # ملخص مقال
wiki.search("نظرية النسبية", lang="ar")     # بحث
wiki.search_titles("Damascus")              # عناوين النتائج فقط
wiki.get_extract("دمشق", lang="ar")         # نص المقال
wiki.get_langlinks("Damascus")              # روابط اللغات الأخرى
```

بلا أي اعتماد خارجي: المكتبة القياسية فقط (`urllib`).

## الاختبارات (Tests)

بدون شبكة — ناقل وهمي يسجّل كل طلب:

```bash
python3 -m unittest discover -s integrations/wikipedia_readonly -v
```
