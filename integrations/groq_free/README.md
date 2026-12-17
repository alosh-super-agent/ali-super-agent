# Groq Free Model Client — عميل نموذج Groq المجاني

`integrations/groq_free/` is the real-model step of the super-assistant:
it talks to Groq's free open-source models through the OpenAI-compatible
chat completions endpoint, using only the Python standard library
(`urllib`). No paid model, no subscription, no payment of any kind.

`integrations/groq_free/` هي خطوة النموذج الحقيقي في مشروع الوكيل الخارق:
تتحدث مع نماذج Groq المجانية مفتوحة المصدر عبر نقطة نهاية إكمال المحادثات
المتوافقة مع OpenAI، باستخدام مكتبة Python القياسية فقط (`urllib`).
لا نموذج مدفوع، لا اشتراك، ولا أي دفع.

## Free models only — نماذج مجانية فقط

| Model | Notes |
|---|---|
| `openai/gpt-oss-120b` (default) | Free on Groq, strong general model |
| `openai/gpt-oss-20b` | Free on Groq, smaller and faster |

The model allow-list is enforced in one place (`_call` in
`client.py`): any other model — including every paid model — is refused
*before* any request is sent.

قائمة النماذج المسموحة مفروضة في مكان واحد (`_call` في `client.py`):
أي نموذج آخر، بما فيه كل النماذج المدفوعة، يُرفض *قبل* إرسال أي طلب.

## Setup — الإعداد

1. Create a free Groq account at <https://console.groq.com/>.
   أنشئ حساب Groq مجاني.
2. Enable **Global Zero Data Retention** in the Groq console (Settings →
   Data Controls), so prompts are not retained.
   فعّل **Zero Data Retention** في إعدادات Groq حتى لا تُحفظ المحادثات.
3. Create a free API key at <https://console.groq.com/keys>.
   أنشئ مفتاح API مجاني.
4. Export it — never put it in a file, never commit it:
   صدّره كمتغير بيئة، ولا تضعه في أي ملف أبداً:

```bash
export GROQ_API_KEY="gsk_..."
```

## Usage — الاستخدام

```python
from integrations.groq_free import GroqClient

client = GroqClient()  # key from GROQ_API_KEY
answer = client.chat(
    [{"role": "user", "content": "مرحبا، من أنت؟"}],
    system="أنت أوريون، مساعد عربي.",
)
print(answer)

# Or a single question:
answer = client.ask("ما عاصمة سوريا؟")
```

`GroqClient(api_key=...)` accepts an explicit key only when the caller
already holds it in memory (for example from a secure vault). The key
is never stored, logged, or written anywhere by this module.

## Zero-spend limits — حدود الصفر إنفاق

- No payment, no subscription, no card — the allow-list contains only
  free models. لا دفع ولا اشتراك ولا بطاقة.
- The key lives only in the `GROQ_API_KEY` environment variable.
  المفتاح يعيش فقط في متغير البيئة.
- Without a key the client refuses to send anything
  (`GroqConfigError`). بدون مفتاح لا يُرسل أي طلب.
- Groq's free tier has rate limits; a `429` answer surfaces as
  `GroqApiError` — the caller should back off and retry later, never
  retry in a tight loop.

## Tests — الاختبارات

No network, no real key. Every test uses a fake transport that records
every request:

```bash
python3 -m unittest discover -s integrations/groq_free -v
```

The tests prove: no request without a key, only allow-listed free
models are requested, the `Authorization` header carries the key from
the environment only, and `chat()` parses the assistant text correctly.
