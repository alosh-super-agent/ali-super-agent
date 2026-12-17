# GitHub REST API — قراءة فقط (Read-only)

تكامل قراءة فقط مع GitHub REST API، بنفس نمط التكاملات السابقة
(Gmail و Calendar و Drive و Docs و Maps Directions...). يقرأ
المستودعات والقضايا (issues) وطلبات السحب (pull requests) والالتزامات
(commits) والمحتوى فقط — لا ينشئ، لا يعدّل، لا يغلق، لا يدمج،
لا يعلّق، ولا يغيّر أي إعدادات.

Read-only integration with the GitHub REST API, same pattern as the
earlier integrations. It reads repositories, issues, pull requests,
commits and contents only — it never creates, updates, closes,
merges, comments or changes any settings.

## الحدود (Limits)

- النقطة الوحيدة المستخدمة: `https://api.github.com`
- الطريقة الوحيدة المستخدمة: `GET` — أي طريقة أخرى (`POST` / `PATCH` /
  `PUT` / `DELETE`) مرفوضة في `client.py` (`ReadOnlyViolationError`)
  قبل أن تصل إلى الشبكة، والنقل الافتراضي (`urllib`) يرفضها أيضاً.
- العمليات المسموح بها فقط:
  - `repos.get` — `GET /repos/{owner}/{repo}`
  - `issues.list` — `GET /repos/{owner}/{repo}/issues`
  - `pulls.list` — `GET /repos/{owner}/{repo}/pulls`
  - `commits.list` — `GET /repos/{owner}/{repo}/commits`
  - `contents.get` — `GET /repos/{owner}/{repo}/contents/{path}`
- كل عملية أخرى مرفوضة، بما فيها إنشاء قضية أو تعليق، ودمج طلب سحب،
  وإنشاء فرع، ورفع ملفات، وتغيير الإعدادات.
- الرمز (token) اختياري — المستودعات العامة لا تحتاجه. يُمرَّر وقت
  التشغيل فقط (وسيط `token=` أو متغير البيئة `GITHUB_TOKEN`)،
  ولا يُحفَظ ولا يُسجَّل ولا يظهر في `repr`.

## الاستخدام (Usage)

```python
from integrations.github_readonly import GitHubReadOnly, build_service

# بدون رمز — يكفي للمستودعات العامة
gh = build_service()
gh = GitHubReadOnly()

# مع رمز (وقت التشغيل فقط)
gh = build_service(token="ghp_...")  # أو GITHUB_TOKEN في البيئة

gh.get_repo("alosh-super-agent", "ali-super-agent")
gh.list_issues("alosh-super-agent", "ali-super-agent")
gh.list_pulls("alosh-super-agent", "ali-super-agent", state="all")
gh.list_commits("alosh-super-agent", "ali-super-agent", per_page=10)
gh.get_contents("alosh-super-agent", "ali-super-agent", "README.md")
```

التشغيل الحقيقي لا يحتاج أي مكتبة خارجية — المكتبة القياسية فقط
(`urllib`).

## الاختبارات (Tests)

بدون شبكة وبدون رمز حقيقي — نقل وهمي يسجّل كل استدعاء:

```bash
python3 -m unittest discover -s integrations/github_readonly -v
```

الاختبارات تثبت أن الجلسة الكاملة لا تستدعي إلا `GET` على المسارات
المسموحة الخمسة، وأن أي محاولة `POST` أو `PATCH` أو `PUT` أو `DELETE`
أو دمج مرفوضة برفع `ReadOnlyViolationError` قبل أن تصل إلى الخدمة،
وأن الرمز يُرسَل في الترويسة فقط عند تمريره، ولا يظهر في `repr`.
