# Google Custom Search — قراءة فقط (Read-only)

تكامل بحث الويب في المشروع، بنفس نمط Gmail و Google Calendar و
Google Drive و Google Docs قراءة فقط. يبحث في الويب عبر محرك بحث
قابل للبرمجة (Programmable Search Engine) فقط — لا ينشئ، لا يعدّل،
لا يحذف، ولا يغيّر أي شيء.

Web-search integration of the project, same pattern as the other
read-only integrations. It searches the web through a Programmable
Search Engine only — it never creates, updates, deletes or changes
anything. The Custom Search JSON API offers no write operations at
all.

## الحدود (Limits)

- لا يوجد نطاق OAuth: المصادقة بمفتاح API فقط.
- العمليات المسموح بها فقط:
  - `cse.list` — بحث ويب عام
  - `cse.siterestrict.list` — بحث مقيَّد بمواقع محرك البحث
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `insert` و `create` و
  `update` و `patch` و `delete` و `batchUpdate` و `watch`.
- مفتاح الـ API ومعرّف محرك البحث (`cx`) يمرَّران وقت التشغيل فقط
  (وسيطان لـ `build_service`، أو متغيرا البيئة `CUSTOMSEARCH_API_KEY`
  و `CUSTOMSEARCH_CX`)، ولا يُسجَّلان ولا يُحفَظان في أي ملف. كائن
  العميل نفسه لا يخزّن المفتاح إطلاقاً، بل يخزّن `cx` فقط.
- الحصة المجانية للبحث المخصّص (100 استعلام يومياً) تنطبق؛ تجاوزها
  يفشل الطلب فقط — لا دفع إطلاقاً.

## الاستخدام (Usage)

```python
from integrations.customsearch_readonly import (
    CustomSearchReadOnly, build_service,
)

service = build_service(api_key="API-KEY", cx="SEARCH-ENGINE-ID")
search = CustomSearchReadOnly(service, cx="SEARCH-ENGINE-ID")

search.search("python")                     # raw response
search.search_titles("python")              # titles only
search.search_links("python")               # URLs only
search.search_results("python")             # title/link/snippet dicts
search.search_siterestrict("docs")          # sites of the engine only
```

أو عبر متغيرات البيئة (وقت التشغيل فقط، لا ملفات):

```bash
export CUSTOMSEARCH_API_KEY="API-KEY"
export CUSTOMSEARCH_CX="SEARCH-ENGINE-ID"
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون مفتاح حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/customsearch_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`cse.list` و `siterestrict.list`،
وأن أي محاولة `insert` أو `create` أو `update` أو `delete` أو
`batchUpdate` مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل
إلى الخدمة، وأن مفتاح الـ API لا يُخزَّن على كائن العميل، وأن
استخراج العناوين والروابط والنتائج يعمل على ردّ وهمي.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_customsearch_readonly.py` — الاختبارات (12 اختباراً)
- `TASK-025.md` — ملاحظة المهمة
- `README.md` — هذا الملف
