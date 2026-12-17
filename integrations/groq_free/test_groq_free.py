"""Tests for the Groq free-model client.

No network, no real API key: every test uses a fake transport that
records every request it is asked to send. The tests prove the
zero-spend boundary in four ways:

1. No request is ever sent without a key (``GroqConfigError``).
2. Only the free allow-listed models are ever requested
   (``openai/gpt-oss-120b`` and ``openai/gpt-oss-20b``).
3. The ``Authorization`` header carries the key from the environment
   (or an explicit runtime argument) only — never from a file.
4. ``chat()`` parses the assistant text out of a chat-completions
   response correctly, and API errors surface as ``GroqApiError``.

Run: ``python3 -m unittest discover -s integrations/groq_free -v``
from the repository root.
"""

import json
import os
import unittest
from pathlib import Path
from unittest import mock

sys_path = str(Path(__file__).resolve().parent.parent.parent)
import sys
sys.path.insert(0, sys_path)

from integrations.groq_free import (
    ALLOWED_MODELS,
    CHAT_COMPLETIONS_URL,
    DEFAULT_MODEL,
    GroqApiError,
    GroqClient,
    GroqConfigError,
    build_client,
    extract_text,
)

_FAKE_RESPONSE = {
    "id": "chatcmpl-test",
    "object": "chat.completion",
    "model": DEFAULT_MODEL,
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": "أهلاً علي، أنا أوريون.",
            },
            "finish_reason": "stop",
        }
    ],
    "usage": {"prompt_tokens": 10, "completion_tokens": 8, "total_tokens": 18},
}


class _FakeTransport:
    """Records every request and returns a canned chat completion."""

    def __init__(self, status=200, response=None):
        self.calls = []
        self.status = status
        self.response = response if response is not None else _FAKE_RESPONSE

    def __call__(self, method, url, headers, body):
        payload = json.loads(body.decode("utf-8"))
        self.calls.append({
            "method": method,
            "url": url,
            "headers": dict(headers),
            "payload": payload,
        })
        return self.status, json.dumps(self.response).encode("utf-8")


def _client_with_env(key="gsk_test_key", model=DEFAULT_MODEL):
    """Build a client whose key comes from the environment, like production."""
    env = mock.patch.dict(os.environ, {"GROQ_API_KEY": key})
    env.start()
    return GroqClient(model=model), env


class TestKeyHandling(unittest.TestCase):
    def test_no_request_without_a_key(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GROQ_API_KEY", None)
            transport = _FakeTransport()
            client = GroqClient(transport=transport)
            with self.assertRaises(GroqConfigError):
                client.chat([{"role": "user", "content": "hi"}])
            self.assertEqual(transport.calls, [])

    def test_key_from_environment_only(self):
        client, env = _client_with_env(key="gsk_env_key_123")
        try:
            transport = _FakeTransport()
            client = GroqClient(transport=transport)
            text = client.ask("مرحبا")
            self.assertEqual(text, "أهلاً علي، أنا أوريون.")
            self.assertEqual(len(transport.calls), 1)
            self.assertEqual(
                transport.calls[0]["headers"]["Authorization"],
                "Bearer gsk_env_key_123",
            )
        finally:
            env.stop()

    def test_explicit_runtime_key_overrides_env(self):
        client, env = _client_with_env(key="gsk_env_key_123")
        try:
            transport = _FakeTransport()
            client = GroqClient(api_key="gsk_runtime_key", transport=transport)
            client.ask("hi")
            self.assertEqual(
                transport.calls[0]["headers"]["Authorization"],
                "Bearer gsk_runtime_key",
            )
        finally:
            env.stop()

    def test_no_key_leaks_into_payload(self):
        client, env = _client_with_env(key="gsk_secret_key")
        try:
            transport = _FakeTransport()
            client = GroqClient(transport=transport)
            client.ask("hi")
            payload_text = json.dumps(transport.calls[0]["payload"])
            self.assertNotIn("gsk_secret_key", payload_text)
        finally:
            env.stop()

    def test_build_client_reads_env(self):
        with mock.patch.dict(os.environ, {"GROQ_API_KEY": "gsk_build_key"}):
            client = build_client()
            self.assertEqual(client._api_key, "gsk_build_key")
            self.assertEqual(client.model, DEFAULT_MODEL)


class TestModelAllowList(unittest.TestCase):
    def test_default_model_is_free(self):
        self.assertEqual(DEFAULT_MODEL, "openai/gpt-oss-120b")
        self.assertIn(DEFAULT_MODEL, ALLOWED_MODELS)

    def test_allow_list_contains_only_free_models(self):
        self.assertEqual(
            ALLOWED_MODELS,
            {"openai/gpt-oss-120b", "openai/gpt-oss-20b"},
        )

    def test_second_free_model_is_allowed(self):
        client, env = _client_with_env(model="openai/gpt-oss-20b")
        try:
            transport = _FakeTransport()
            client = GroqClient(model="openai/gpt-oss-20b", transport=transport)
            client.ask("hi")
            self.assertEqual(
                transport.calls[0]["payload"]["model"], "openai/gpt-oss-20b"
            )
        finally:
            env.stop()

    def test_disallowed_model_is_refused_before_any_request(self):
        for model in ("gpt-4o", "claude-sonnet-4", "llama-3.3-70b-versatile",
                      "openai/gpt-oss-120b ", "gpt-oss-120b"):
            client, env = _client_with_env()
            try:
                transport = _FakeTransport()
                client = GroqClient(model=model, transport=transport)
                with self.assertRaises(ValueError, msg=model):
                    client.ask("hi")
                self.assertEqual(transport.calls, [])
            finally:
                env.stop()


class TestChat(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {"GROQ_API_KEY": "gsk_test_key"})
        self.env.start()
        self.transport = _FakeTransport()
        self.client = GroqClient(transport=self.transport)

    def tearDown(self):
        self.env.stop()

    def test_chat_posts_to_groq_endpoint(self):
        self.client.ask("مرحبا")
        self.assertEqual(len(self.transport.calls), 1)
        call = self.transport.calls[0]
        self.assertEqual(call["method"], "POST")
        self.assertEqual(call["url"], CHAT_COMPLETIONS_URL)
        self.assertEqual(call["headers"]["Content-Type"], "application/json")

    def test_chat_parses_assistant_text(self):
        text = self.client.chat([{"role": "user", "content": "مرحبا"}])
        self.assertEqual(text, "أهلاً علي، أنا أوريون.")
        payload = self.transport.calls[0]["payload"]
        self.assertEqual(payload["model"], DEFAULT_MODEL)
        self.assertEqual(
            payload["messages"], [{"role": "user", "content": "مرحبا"}]
        )

    def test_system_message_is_prepended(self):
        self.client.chat(
            [{"role": "user", "content": "hi"}],
            system="أنت أوريون، مساعد عربي.",
        )
        messages = self.transport.calls[0]["payload"]["messages"]
        self.assertEqual(messages[0], {
            "role": "system", "content": "أنت أوريون، مساعد عربي.",
        })
        self.assertEqual(messages[1], {"role": "user", "content": "hi"})

    def test_temperature_is_sent(self):
        self.client.chat(
            [{"role": "user", "content": "hi"}], temperature=0.2
        )
        self.assertEqual(
            self.transport.calls[0]["payload"]["temperature"], 0.2
        )

    def test_ask_wraps_single_user_message(self):
        text = self.client.ask("سؤال واحد")
        self.assertEqual(text, "أهلاً علي، أنا أوريون.")
        self.assertEqual(
            self.transport.calls[0]["payload"]["messages"],
            [{"role": "user", "content": "سؤال واحد"}],
        )

    def test_empty_messages_rejected(self):
        with self.assertRaises(ValueError):
            self.client.chat([])
        with self.assertRaises(ValueError):
            self.client.ask("")
        self.assertEqual(self.transport.calls, [])

    def test_bad_temperature_rejected(self):
        for temperature in (-0.1, 2.1):
            with self.assertRaises(ValueError, msg=str(temperature)):
                self.client.chat(
                    [{"role": "user", "content": "hi"}],
                    temperature=temperature,
                )
        self.assertEqual(self.transport.calls, [])

    def test_api_error_raises_groq_api_error(self):
        transport = _FakeTransport(status=401, response={"error": {
            "message": "Invalid API Key", "type": "invalid_request_error",
        }})
        client = GroqClient(transport=transport)
        with self.assertRaises(GroqApiError):
            client.ask("hi")
        self.assertEqual(len(transport.calls), 1)

    def test_response_without_choices_raises(self):
        transport = _FakeTransport(response={"choices": []})
        client = GroqClient(transport=transport)
        with self.assertRaises(GroqApiError):
            client.ask("hi")

    def test_extract_text_parses_response(self):
        self.assertEqual(
            extract_text(_FAKE_RESPONSE), "أهلاً علي، أنا أوريون."
        )
        with self.assertRaises(GroqApiError):
            extract_text({"choices": []})
        with self.assertRaises(GroqApiError):
            extract_text({"choices": [{"message": {"content": ""}}]})


if __name__ == "__main__":
    unittest.main()
