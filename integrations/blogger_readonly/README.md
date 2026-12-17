# Blogger — قراءة فقط (Read-only)

تكامل قراءة فقط لـ Blogger، بنفس نمط Gmail و Google Calendar و
Google Drive و Google Docs و Google Sheets و YouTube قراءة فقط.
يعرض المدونات ومنشوراتها ونصّها فقط — لا ينشئ، لا يعدّل، لا يحذف،
لا ينشر، ولا يتراجع عن أي منشور.

Blogger read-only integration, same pattern as the Gmail, Calendar,
Drive, Docs, Sheets and YouTube read-only integrations. It reads blogs
and their posts and text only — it never creates, updates, deletes,
publishes or reverts anything.

## الحدود (Limits)

- النطاق الوحيد المستخدم للقراءة: `https://www.googleapis.com/auth/blogger.readonly`
- العمليات المسموح بها فقط:
  - `blogs.get` — قراءة مدونة واحدة
  - `blogs.listByUser` — قائمة مدونات المستخدم
  - `posts.list` — قائمة منشورات مدونة
  - `posts.get` — قراءة منشور واحد كاملاً
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `posts.insert` و
  `posts.update` و `posts.delete` و `posts.publish` و `posts.revert`
  و `blogs.insert` وكل عمليات `comments` و `pages`.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.blogger_readonly import BloggerReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
blogger = BloggerReadOnly(service)

blogger.get_blog("blog-id")                  # one blog
blogger.list_blogs()                         # user's blogs
blogger.list_posts("blog-id")                # a blog's posts
blogger.list_posts_by_label("blog-id", "news")
blogger.get_post("blog-id", "post-id")       # one post
blogger.get_post_text("blog-id", "post-id")  # plain text only
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/blogger_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`blogs.get` و `blogs.listByUser` و `posts.list` و `posts.get`،
وأن أي محاولة `insert` أو `update` أو `delete` أو `publish`
أو `revert` مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل
إلى الخدمة، وأن استخراج النص يعمل على منشور وهمي.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_blogger_readonly.py` — الاختبارات (11 اختباراً)
- `TASK-014.md` — ملاحظة المهمة
- `README.md` — هذا الملف
