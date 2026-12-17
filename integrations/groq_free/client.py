"""Groq free-model client.

Talks to the Groq OpenAI-compatible chat completions endpoint with the
free open-source models ``openai/gpt-oss-120b`` (default) and
``openai/gpt-oss-20b``. Both models are free on Groq; nothing in this
module can spend money — there is no payment, no subscription and no
paid model in the allow-list.

The API key comes ONLY from the ``GROQ_API_KEY`` environment variable
(or an explicit ``api_key=`` argument at runtime). It is never
hardcoded, never written to any file, and never logged. Without a key
the client refuses to make any request (``GroqConfigError``).

All requests go through one gate: ``_call`` validates the model
against the free allow-list and requires a key before any HTTP is
sent. The transport is a plain ``urllib`` POST by default; tests (and
callers that need a different transport) inject a fake transport that
records every request.

No network is used by the tests: they use a fake transport only.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"

DEFAULT_MODEL = "openai/gpt-oss-120b"

# The only models this module is allowed to request. Both are free on
# Groq. Any other model (including paid ones) is refused before any
# request is sent.
ALLOWED_MODELS = frozenset({
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
})

_API_KEY_ENV = "GROQ_API_KEY"


class GroqConfigError(RuntimeError):
    """Raised when the client is misconfigured (missing API key)."""


class GroqApiError(RuntimeError):
    """Raised when Groq answers with an error or an unreadable response."""


def _default_transport(method, url, headers, body):
    """Send one HTTP request with urllib and return (status, body_bytes)."""
    request = urllib.request.Request(
        url, data=body, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


class GroqClient:
    """Chat client for Groq's free models.

    ``api_key`` defaults to the ``GROQ_API_KEY`` environment variable.
    Pass ``transport`` only to replace the HTTP layer (tests inject a
    fake that records requests); otherwise the client posts with
    ``urllib`` to the chat completions endpoint.
    """

    def __init__(self, api_key=None, model=DEFAULT_MODEL, transport=None):
        self._api_key = api_key if api_key is not None else os.environ.get(_API_KEY_ENV)
        self._model = model
        self._transport = transport or _default_transport

    @property
    def model(self):
        return self._model

    def _call(self, payload):
        """Validate and send one chat-completions request.

        The gate: a key must be present and the model must be in the
        free allow-list, otherwise nothing is sent. Returns the parsed
        JSON response dict.
        """
        if not self._api_key:
            raise GroqConfigError(
                "GROQ_API_KEY is not set. Create a free key at "
                "https://console.groq.com/keys and export it as "
                "GROQ_API_KEY — never put it in a file."
            )
        if self._model not in ALLOWED_MODELS:
            raise ValueError(
                "model %r is not allowed: only the free models %s "
                "may be used" % (self._model, sorted(ALLOWED_MODELS))
            )
        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Authorization": "Bearer %s" % self._api_key,
            "Content-Type": "application/json",
        }
        status, raw = self._transport("POST", CHAT_COMPLETIONS_URL, headers, body)
        if status != 200:
            raise GroqApiError(
                "Groq request failed with HTTP %s: %s"
                % (status, raw.decode("utf-8", "replace")[:500])
            )
        try:
            return json.loads(raw.decode("utf-8"))
        except ValueError as exc:
            raise GroqApiError("Groq returned unreadable JSON") from exc

    def chat(self, messages, system=None, temperature=0.7):
        """Return the assistant's reply text for a chat conversation.

        ``messages`` is a list of ``{"role": ..., "content": ...}``
        dicts (usually ``{"role": "user", "content": "..."}``). When
        ``system`` is given it is prepended as a system message.
        ``temperature`` must be between 0 and 2.
        """
        if not messages:
            raise ValueError("messages must not be empty")
        if not 0 <= temperature <= 2:
            raise ValueError("temperature must be between 0 and 2")
        full_messages = []
        if system is not None:
            full_messages.append({"role": "system", "content": system})
        full_messages.extend(messages)
        payload = {
            "model": self._model,
            "messages": full_messages,
            "temperature": temperature,
        }
        response = self._call(payload)
        return extract_text(response)

    def ask(self, prompt, system=None, temperature=0.7):
        """Ask one question and return the assistant's reply text."""
        if not prompt:
            raise ValueError("prompt must not be empty")
        return self.chat(
            [{"role": "user", "content": prompt}],
            system=system,
            temperature=temperature,
        )


def extract_text(response):
    """Extract the assistant's text from a chat-completions response.

    Pure local parsing of the response dict — no I/O. Raises
    ``GroqApiError`` when the response has no usable choice.
    """
    choices = (response or {}).get("choices") or []
    if not choices:
        raise GroqApiError("Groq response has no choices")
    message = (choices[0] or {}).get("message") or {}
    content = message.get("content")
    if not content:
        raise GroqApiError("Groq response has no message content")
    return content


def build_client(api_key=None, model=DEFAULT_MODEL):
    """Build a GroqClient with the key from the environment by default.

    The key is read from ``GROQ_API_KEY`` at call time; pass
    ``api_key=`` explicitly only when the caller already holds it in
    memory (e.g. from a secure vault). The key is never stored anywhere
    by this module.
    """
    return GroqClient(api_key=api_key, model=model)
