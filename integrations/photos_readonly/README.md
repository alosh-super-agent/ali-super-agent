# Google Photos — قراءة فقط (Read-only)

تكامل قراءة فقط في المشروع، بنفس نمط Gmail و Google Calendar و Google
Drive و Google Docs و Google Sheets و YouTube قراءة فقط. يعرض الصور
والفيديوهات والألبومات فقط — لا ينشئ، لا يعدّل، لا يحذف، ولا يشارك أي
شيء.

A read-only integration of the project, same pattern as Gmail, Calendar,
Drive, Docs, Sheets and YouTube read-only. It reads photos, videos and
albums only — it never creates, updates, deletes or shares anything.

## الحدود (Limits)

- النطاق الوحيد المستخدم للقراءة: `https://www.googleapis.com/auth/photoslibrary.readonly`
- العمليات المسموح بها فقط:
  - `mediaItems.list` — عرض الصور والفيديوهات
  - `mediaItems.search` — البحث في الوسائط (حسب الفلاتر أو حسب الألبوم)
  - `mediaItems.get` — قراءة عنصر وسائط واحد
  - `albums.list` — عرض الألبومات
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `mediaItems.create` و
  `mediaItems.batchCreate` و `mediaItems.delete` و `albums.create` و
  `albums.share` و `albums.join` وكل عمليات `sharedAlbums`.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.photos_readonly import PhotosReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
photos = PhotosReadOnly(service)

photos.list_media_items()                 # newest photos and videos
photos.search_media_items(filters={"mediaTypeFilter": {"mediaTypes": ["PHOTO"]}})
photos.get_media_item("media-item-id")    # one item's metadata
photos.list_albums()                      # all albums
photos.list_media_items_in_album("album-id")
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/photos_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`mediaItems.list` و `mediaItems.search` و `mediaItems.get` و
`albums.list`،
وأن أي محاولة `create` أو `batchCreate` أو `delete` أو `share` أو
`join` مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل إلى الخدمة.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_photos_readonly.py` — الاختبارات (10 اختبارات)
- `TASK-013.md` — ملاحظة المهمة
- `README.md` — هذا الملف
