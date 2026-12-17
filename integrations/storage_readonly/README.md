# Google Cloud Storage — قراءة فقط (Read-only)

تكامل قراءة فقط في المشروع، بنفس نمط Gmail و Google Calendar و Google
Drive و Google Docs وغيرها. يعرض حاويات (buckets) وملفات (objects)
Google Cloud Storage وبياناتها الوصفية فقط — لا ينشئ، لا يعدّل، لا يحذف،
ولا يغيّر أي صلاحيات، ولا ينزّل محتوى الملفات.

A read-only integration of the project, same pattern as the other
read-only integrations. It lists Cloud Storage buckets and objects and
reads their metadata only — it never creates, updates, deletes, changes
any permissions, or downloads object content.

## الحدود (Limits)

- النطاق الوحيد المستخدم: `https://www.googleapis.com/auth/devstorage.read_only`
- العمليات المسموح بها فقط:
  - `buckets.list` — عرض حاويات مشروع
  - `buckets.get` — قراءة بيانات حاوية واحدة
  - `objects.list` — عرض ملفات حاوية (مع فلترة بالبادئة اختيارياً)
  - `objects.get` — قراءة بيانات ملف واحد (بدون تنزيل المحتوى)
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `buckets.insert` و
  `buckets.delete` و `objects.insert` و `objects.delete` و
  `objects.copy` و `objects.rewrite` و `objects.compose` وكل عمليات
  `bucketAccessControls` و `objectAccessControls` و `notifications`.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.storage_readonly import StorageReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
storage = StorageReadOnly(service)

storage.list_buckets("project-id")            # buckets in a project
storage.get_bucket("photos")                  # one bucket's metadata
storage.list_objects("photos")                # objects in a bucket
storage.list_objects("photos", prefix="img/") # objects under a prefix
storage.get_object("photos", "img/001.jpg")   # one object's metadata
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/storage_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`buckets.list` و `buckets.get` و `objects.list` و `objects.get`،
وأن أي محاولة `insert` أو `update` أو `delete` أو `copy` أو `rewrite`
أو `compose` أو تغيير صلاحيات مرفوضة برفع `ReadOnlyViolationError`
قبل أن تصل إلى الخدمة.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_storage_readonly.py` — الاختبارات (10 اختبارات)
- `TASK-017.md` — ملاحظة المهمة
- `README.md` — هذا الملف
