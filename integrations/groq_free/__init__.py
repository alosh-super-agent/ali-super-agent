"""Groq free-model integration — public API of this package."""

from .client import (
    ALLOWED_MODELS,
    CHAT_COMPLETIONS_URL,
    DEFAULT_MODEL,
    GroqApiError,
    GroqClient,
    GroqConfigError,
    build_client,
    extract_text,
)

__all__ = [
    "ALLOWED_MODELS",
    "CHAT_COMPLETIONS_URL",
    "DEFAULT_MODEL",
    "GroqApiError",
    "GroqClient",
    "GroqConfigError",
    "build_client",
    "extract_text",
]
