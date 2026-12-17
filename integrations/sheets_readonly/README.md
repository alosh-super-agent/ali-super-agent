# Google Sheets — قراءة فقط (Read-only)

خامس تكامل في المشروع، بنفس نمط Gmail و Google Calendar و Google Drive
و Google Docs قراءة فقط. يقرأ جداول Google Sheets وقيمها فقط — لا ينشئ،
لا يعدّل، لا يحذف، ولا يغيّر أي صلاحيات.

Fifth integration of the project, same pattern as Gmail, Calendar, Drive
and Docs read-only. It reads Google Sheets and their values only — it
never creates, updates, deletes or changes any permissions.

## الحدود (Limits)

- النطاق الوحيد المستخدم للقراءة: `https://www.googleapis.com/auth/spreadsheets.readonly`
- العمليات المسموح بها فقط:
  - `spreadsheets.get` — قراءة بيانات جدول واحد (الأوراق والعناوين)
  - `spreadsheets.values.get` — قراءة قيم نطاق واحد
  - `spreadsheets.values.batchGet` — قراءة قيم عدة نطاقات دفعة واحدة
- كل عملية أخرى مرفوضة في `client.py` (`ReadOnlyViolationError`)،
  حتى لو كان كائن الخدمة يوفّرها — بما فيها `spreadsheets.create` و
  `spreadsheets.batchUpdate` و `values.update` و `values.append` و
  `values.clear` و `values.batchUpdate` و `values.batchClear` وكل عمليات
  الحذف والنسخ.
- لا مفاتيح ولا رموز ولا كلمات مرور في هذا الريبو. الاعتماد (credentials)
  يمرَّر وقت التشغيل فقط، ولا يُسجَّل ولا يُحفَظ.

## الاستخدام (Usage)

```python
from integrations.sheets_readonly import SheetsReadOnly, build_service

service = build_service(credentials_path="path/to/service-account.json")
sheets = SheetsReadOnly(service)

sheets.get_spreadsheet("spreadsheet-id")              # metadata
sheets.get_sheet_names("spreadsheet-id")              # ["Sheet1", "Data"]
sheets.get_values("spreadsheet-id", "Sheet1!A1:C10")  # {"values": [...]}
sheets.get_values_batch("spreadsheet-id", ["Sheet1!A1:B5", "Data!A1:D20"])
sheets.get_range_records("spreadsheet-id", "Sheet1!A1:C10")  # [{"col": ...}]
```

يحتاج التشغيل الحقيقي إلى:

```bash
pip install google-api-python-client google-auth
```

## الاختبارات (Tests)

بدون شبكة وبدون اعتماد حقيقي — خدمة وهمية تسجّل كل عملية:

```bash
python3 -m unittest discover -s integrations/sheets_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا
`spreadsheets.get` و `values.get` و `values.batchGet`،
وأن أي محاولة `create` أو `update` أو `append` أو `clear` أو
`batchUpdate` أو حذف مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل
إلى الخدمة، وأن استخراج أسماء الأوراق وتحويل القيم إلى سجلات يعمل
على بيانات وهمية.

## الملفات (Files)

- `client.py` — العميل، وحدود القراءة فقط
- `__init__.py` — الواجهة العامة
- `test_sheets_readonly.py` — الاختبارات (10 اختبارات)
- `TASK-007.md` — ملاحظة المهمة
- `README.md` — هذا الملف
