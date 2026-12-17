# Google Books — قراءة فقط (Read-only)

تكامل جديد في المشروع، بنفس نمط Gmail و Google Calendar و Google Drive
و Google Docs قراءة فقط. يبحث في فهرس Google Books العام ويقرأ بيانات
المجلدات فقط — لا ينشئ، لا يعدّل، لا يحذف، ولا يلمس مكتبة المستخدم
الخاصة إطلاقاً.

New integration of the project, same pattern as Gmail, Calendar, Drive
and Docs read-only. It searches the public Google Books catalogue and
reads volume metadata only — it never creates, updates, deletes, or
touches the user's private library.

## الحدود (Limits)

- لا نطاق OAuth مطلوب: بيانات المجلدات العامة تعمل بمفتاح API.
  المفتاح يمرَّر وقت التشغيل فقط (`api_key=` أو متغير البيئة
  `GOOGLE_BOOKS_API_KEY`) ولا يُقرأ من أي ملف ولا يُحفَظ.
- العمليات المسموح بها فقط:
  - `volumes.list` — البحث في الفهرس العام
  - `volumes.get` — قراءة مجلد واحد كاملاً
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `insert` و `update` و
  `delete` و `addVolume` و `removeVolume` وكل عمليات `mylibrary`
  و `bookshelves` وكل الموارد الأخرى.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو.

## الاستخدام (Usage)

```python
from integrations.books_readonly import BooksReadOnly, build_service

service = build_service(api_key="YOUR_API_KEY")  # أو عبر GOOGLE_BOOKS_API_KEY
books = BooksReadOnly(service)

books.search_volumes("intitle:hamlet")            # بحث عام
books.search_by_author("shakespeare")             # بحث بمؤلف
books.search_by_title("hamlet")                   # بحث بعنوان
books.get_volume("volume-id")                     # مجلد واحد كاملاً
books.get_volume_titles("intitle:hamlet")         # العناوين فقط
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client
```

## الاختبارات (Tests)

بدون شبكة وبدون مفتاح حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/books_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`volumes.list` و `volumes.get`،
وأن أي محاولة `insert` أو `update` أو `delete` أو لمس `mylibrary`
أو `bookshelves` مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل
إلى الخدمة، وأن استخراج العناوين يعمل على بيانات وهمية.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_books_readonly.py` — الاختبارات (10 اختبارات)
- `TASK-022.md` — ملاحظة المهمة
- `README.md` — هذا الملف
