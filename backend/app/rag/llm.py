"""Configurable Google Gemini LLM client via langchain-google-genai with streaming and rate-limit handling."""

import asyncio
from collections.abc import AsyncIterator
import logging
from typing import Any

from google.genai import errors as genai_errors
from langchain_core.messages import BaseMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from app.config import SUPPORTED_GEMINI_MODELS, Settings, get_settings

logger = logging.getLogger(__name__)

_DEPRECATED_PREFIXES = ("gemini-1.0", "gemini-1.5", "gemini-2.0", "gemini-2.5")


class LLMConfigurationError(Exception):
    """Raised when Gemini API credentials or model configuration are missing/invalid."""


class LLMRateLimitError(Exception):
    """Raised when Gemini API rate limits or quotas are exceeded."""


class LLMServiceError(Exception):
    """Raised when Gemini API returns an upstream error."""


def extract_text_from_chunk(chunk: Any) -> str:
    """Normalize LangChain AIMessageChunk content (str or content-block list) to text."""
    content = getattr(chunk, "content", chunk)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                text_val = item.get("text")
                if isinstance(text_val, str):
                    parts.append(text_val)
        return "".join(parts)
    return ""


def is_rate_limit_error(exc: Exception) -> bool:
    """Detect Gemini 429 / RESOURCE_EXHAUSTED / quota errors."""
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        if code == 429:
            return True
    msg = str(exc).upper()
    return any(
        token in msg
        for token in ("429", "RESOURCE_EXHAUSTED", "RATE LIMIT", "QUOTA")
    )


def is_retryable_error(exc: Exception) -> bool:
    """Return True for transient Gemini rate-limit or 5xx errors."""
    if is_rate_limit_error(exc):
        return True
    if isinstance(exc, genai_errors.ServerError):
        return True
    msg = str(exc).upper()
    return any(
        token in msg
        for token in ("503", "502", "504", "UNAVAILABLE", "DEADLINE_EXCEEDED", "TIMEOUT")
    )


def validate_model_name(model_name: str | None, default_model: str) -> str:
    """Resolve and validate the Gemini model ID, rejecting deprecated models."""
    resolved = (model_name or default_model).strip()
    if not resolved:
        raise LLMConfigurationError("Gemini model name cannot be empty.")
    if resolved.startswith(_DEPRECATED_PREFIXES):
        raise LLMConfigurationError(
            f"Model '{resolved}' is deprecated. Use a supported model such as: "
            + ", ".join(SUPPORTED_GEMINI_MODELS)
        )
    return resolved


class GeminiLLMClient:
    """Wrapper around ChatGoogleGenerativeAI supporting streaming and retries."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def build_model(
        self,
        model_name: str | None = None,
        *,
        streaming: bool = True,
        temperature: float | None = None,
    ) -> ChatGoogleGenerativeAI:
        """Instantiate a configured ChatGoogleGenerativeAI client."""
        if not self.settings.api_key_configured or self.settings.google_api_key is None:
            raise LLMConfigurationError(
                "GOOGLE_API_KEY is not configured in backend/.env. "
                "Add a valid Gemini API key and restart or retry."
            )

        resolved_model = validate_model_name(model_name, self.settings.default_gemini_model)
        resolved_temp = (
            self.settings.gemini_temperature if temperature is None else temperature
        )

        return ChatGoogleGenerativeAI(
            model=resolved_model,
            google_api_key=self.settings.google_api_key.get_secret_value(),
            temperature=resolved_temp,
            max_output_tokens=self.settings.gemini_max_output_tokens,
            streaming=streaming,
            max_retries=1,
            timeout=60,
        )

    async def astream_chat(
        self,
        messages: list[BaseMessage],
        *,
        model_name: str | None = None,
        max_attempts: int = 3,
    ) -> AsyncIterator[str]:
        """Stream text tokens from Gemini with exponential backoff on startup failures."""
        llm = self.build_model(model_name, streaming=True)
        delay = 1.0

        for attempt in range(1, max_attempts + 1):
            emitted_any = False
            try:
                async for chunk in llm.astream(messages):
                    text = extract_text_from_chunk(chunk)
                    if text:
                        emitted_any = True
                        yield text
                return
            except LLMConfigurationError:
                raise
            except Exception as exc:
                if not emitted_any and is_retryable_error(exc) and attempt < max_attempts:
                    logger.warning(
                        "Retryable Gemini error on attempt %d/%d: %s",
                        attempt,
                        max_attempts,
                        type(exc).__name__,
                    )
                    await asyncio.sleep(delay)
                    delay *= 2.0
                    continue

                if is_rate_limit_error(exc):
                    raise LLMRateLimitError(
                        "Gemini API rate limit reached. Please wait a moment and try again."
                    ) from exc

                raise LLMServiceError(
                    f"Gemini generation failed ({type(exc).__name__}): {exc}"
                ) from exc

    async def agenerate(
        self,
        messages: list[BaseMessage],
        *,
        model_name: str | None = None,
        temperature: float | None = None,
    ) -> str:
        """Non-streaming completion helper for query rewriting or evaluation tasks."""
        llm = self.build_model(model_name, streaming=False, temperature=temperature)
        try:
            response = await llm.ainvoke(messages)
            return extract_text_from_chunk(response)
        except Exception as exc:
            if is_rate_limit_error(exc):
                raise LLMRateLimitError(
                    "Gemini API rate limit reached. Please wait a moment and try again."
                ) from exc
            raise LLMServiceError(
                f"Gemini generation failed ({type(exc).__name__}): {exc}"
            ) from exc
