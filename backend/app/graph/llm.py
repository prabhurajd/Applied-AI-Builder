"""LLM factory — prefers Gemini (free tier), falls back to OpenRouter.

Both providers are wrapped as LangChain BaseChatModel so the rest of the
pipeline is provider-agnostic.
"""

from __future__ import annotations

import re
import time
from typing import Any, Optional

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI

from app.config import settings


def get_llm(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    temperature: float = 0.2,
    max_tokens: int = 4096,
) -> BaseChatModel:
    """Return a configured chat model.

    - provider=None → uses settings.primary_model_provider
    - 'gemini' → Google Gemini via langchain_google_genai
    - 'openrouter' → OpenAI-compatible endpoint pointed at openrouter.ai
    """
    provider = provider or settings.primary_model_provider

    if provider == "gemini":
        if not settings.google_api_key:
            raise RuntimeError(
                "GOOGLE_API_KEY not set. Either set it or switch "
                "PRIMARY_MODEL_PROVIDER to 'openrouter'."
            )
        return ChatGoogleGenerativeAI(
            model=model or settings.gemini_model,
            google_api_key=settings.google_api_key,
            temperature=temperature,
            max_output_tokens=max_tokens,
        )

    if provider == "openrouter":
        if not settings.openrouter_api_key:
            raise RuntimeError("OPENROUTER_API_KEY not set.")
        return ChatOpenAI(
            model=model or settings.openrouter_model,
            api_key=settings.openrouter_api_key,
            base_url="https://openrouter.ai/api/v1",
            temperature=temperature,
            max_tokens=max_tokens,
            default_headers={
                "HTTP-Referer": "https://ddr-generator.local",
                "X-Title": "DDR Report Generator",
            },
        )

    raise ValueError(f"Unknown provider: {provider}")


def get_llm_with_fallback(
    temperature: float = 0.2, max_tokens: int = 4096
) -> BaseChatModel:
    """Use primary provider, fall back to the other if it's unavailable."""
    try:
        return get_llm(temperature=temperature, max_tokens=max_tokens)
    except RuntimeError:
        other = "openrouter" if settings.primary_model_provider == "gemini" else "gemini"
        return get_llm(provider=other, temperature=temperature, max_tokens=max_tokens)


_RETRY_DELAY_RE = re.compile(r"retry in\s+([\d.]+)s", re.IGNORECASE)


def _retry_delay_from_error(err: Exception) -> Optional[float]:
    """Pull a suggested retry delay out of a Gemini quota error message."""
    m = _RETRY_DELAY_RE.search(str(err))
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            return None
    # Some errors include `retry_delay { seconds: N }` without the 's' suffix
    m2 = re.search(r"retry_delay[^}]*seconds:\s*(\d+)", str(err))
    if m2:
        try:
            return float(m2.group(1))
        except ValueError:
            return None
    return None


def invoke_with_retry(
    llm: BaseChatModel,
    messages: list[BaseMessage],
    *,
    max_attempts: int = 4,
    base_delay: float = 2.0,
    allow_fallback: bool = True,
    temperature: float = 0.2,
    max_tokens: int = 4096,
) -> Any:
    """Invoke a chat model with retry on 429 / transient errors.

    Behavior:
    - On 429 rate-limit: honor any server-suggested retry delay, else exponential backoff.
    - After `max_attempts` on primary, optionally fall back to the other provider once.
    """
    last_err: Optional[Exception] = None
    for attempt in range(max_attempts):
        try:
            return llm.invoke(messages)
        except Exception as e:  # noqa: BLE001
            last_err = e
            msg = str(e)
            transient = (
                "429" in msg
                or "quota" in msg.lower()
                or "ResourceExhausted" in msg
                or "rate limit" in msg.lower()
                or "timeout" in msg.lower()
                or "temporarily" in msg.lower()
            )
            if not transient:
                raise
            if attempt == max_attempts - 1:
                break
            suggested = _retry_delay_from_error(e)
            delay = suggested + 1.0 if suggested is not None else base_delay * (2 ** attempt)
            delay = min(delay, 60.0)
            time.sleep(delay)

    # Exhausted primary provider retries — try the other one if allowed
    if allow_fallback:
        other = "openrouter" if settings.primary_model_provider == "gemini" else "gemini"
        try:
            fallback = get_llm(provider=other, temperature=temperature, max_tokens=max_tokens)
            return fallback.invoke(messages)
        except Exception:
            pass

    if last_err is not None:
        raise last_err
    raise RuntimeError("LLM invocation failed with no error recorded")
