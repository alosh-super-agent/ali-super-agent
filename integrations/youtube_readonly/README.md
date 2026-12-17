# YouTube — قراءة فقط (Read-only)

تكامل قراءة فقط في المشروع، بنفس نمط Gmail و Google Calendar و
Google Drive و Google Docs و Google Sheets. يعرض فيديوهات وقنوات
وقوائم تشغيل YouTube ونتائج البحث فقط — لا يرفع، لا يعدّل، لا يحذف،
ولا يقيّم أي فيديو.

A read-only integration of the project, same pattern as Gmail, Calendar,
Drive, Docs and Sheets. It reads YouTube videos, channels, playlists
and search results only — it never uploads, updates, deletes or rates
anything.

## الحدود (Limits)

- النطاق الوحيد المستخدم للقراءة: `https://www.googleapis.com/auth/youtube.readonly`
- العمليات المسموح بها فقط (كلها `list`):
  - `videos.list` — قراءة بيانات فيديو (أو عدة فيديوهات)
  - `channels.list` — قراءة بيانات قناة (بالمعرّف أو اسم المستخدم)
  - `playlists.list` — قراءة قوائم تشغيل قناة
  - `playlistItems.list` — قراءة فيديوهات قائمة تشغيل
  - `search.list` — البحث في YouTube
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `videos.insert` و
  `videos.update` و `videos.delete` و `videos.rate` وكل عمليات
  `commentThreads`.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.youtube_readonly import YouTubeReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
yt = YouTubeReadOnly(service)

yt.get_video("video-id")                       # one video's metadata
yt.list_videos(["video-id-1", "video-id-2"])  # several videos at once
yt.get_channel(channel_id="channel-id")        # a channel
yt.get_channel(for_username="someuser")        # a channel by username
yt.list_channel_playlists("channel-id")        # a channel's playlists
yt.list_playlist_items("playlist-id")          # videos in a playlist
yt.search("cats")                              # search results
yt.search_video_titles("cats")                 # just the titles
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/youtube_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا عمليات `list`
المسموحة، وأن أي محاولة `insert` أو `update` أو `delete` أو `rate`
مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل إلى الخدمة، وأن
استخراج العناوين يعمل على نتائج وهمية.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_youtube_readonly.py` — الاختبارات (13 اختباراً)
- `TASK-011.md` — ملاحظة المهمة
- `README.md` — هذا الملف
