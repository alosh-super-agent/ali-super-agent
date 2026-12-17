# Google Slides — قراءة فقط (Read-only)

سادس تكامل قراءة فقط في المشروع، بنفس نمط Gmail و Google Calendar و
Google Drive و Google Docs و Google Sheets. يعرض عروض Google Slides
ونصّها وشريحة واحدة فقط — لا ينشئ، لا يعدّل، لا يحذف.

Sixth read-only integration of the project, same pattern as Gmail,
Calendar, Drive, Docs and Sheets read-only. It reads Google Slides
presentations, their text and single slides only — it never creates,
updates or deletes anything.

## الحدود (Limits)

- النطاق الوحيد المستخدم: `https://www.googleapis.com/auth/presentations.readonly`
- العمليات المسموح بها فقط:
  - `presentations.get` — قراءة عرض واحد كاملاً
  - `presentations.pages.get` — قراءة شريحة واحدة من العرض
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `presentations.create`
  و `presentations.batchUpdate` و `presentations.delete` وكل عمليات
  `comments`.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.slides_readonly import SlidesReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
slides = SlidesReadOnly(service)

slides.get_presentation("presentation-id")        # full presentation
slides.get_presentation_text("presentation-id")   # plain text only
slides.get_page("presentation-id", "slide-id")    # one slide
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/slides_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`presentations.get` و `presentations.pages.get`،
وأن أي محاولة `create` أو `batchUpdate` أو `delete` مرفوضة برفع
`ReadOnlyViolationError` قبل أن تصل إلى الخدمة، وأن استخراج النص
يعمل على عرض وهمي (نصوص + جدول).

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_slides_readonly.py` — الاختبارات (10 اختبارات)
- `TASK-008.md` — ملاحظة المهمة
- `README.md` — هذا الملف
