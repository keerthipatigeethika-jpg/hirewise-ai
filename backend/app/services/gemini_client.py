"""Central Google Gemini integration powered by LangChain.

Features:
- Backend-only API key handling (never exposed to the frontend).
- Strict JSON parsing and Pydantic schema validation.
- Automatic retry (once) if Gemini returns invalid JSON.
- Friendly, plain-English error messages for rate limits, bad keys, and network issues.
"""

import json
import re
from typing import TypeVar
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings


SchemaT = TypeVar("SchemaT", bound=BaseModel)


class AIServiceError(Exception):
    """Raised when the AI service fails in a user-facing, readable way."""


class AIRateLimitError(AIServiceError):
    """Raised when the Gemini API quota or rate limit is reached."""


def strip_json_fences(raw_text: str) -> str:
    """Remove ```json ... ``` wrappers if the model adds markdown formatting."""
    text = raw_text.strip()
    fence_match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    # Fallback: extract first JSON object if extra prose surrounds it.
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


def translate_ai_exception(exc: Exception) -> AIServiceError:
    """Convert raw SDK/HTTP errors into clear, beginner-friendly messages."""
    msg = str(exc)
    lower = msg.lower()

    if any(token in lower for token in ("429", "resource_exhausted", "rate limit", "quota")):
        return AIRateLimitError(
            "Google Gemini rate limit or quota was reached. Please wait a minute and try again, "
            "or switch to DEMO_MODE=true in your .env file to keep testing."
        )

    if any(token in lower for token in ("api_key_invalid", "invalid api key", "401", "403", "permission")):
        return AIServiceError(
            "Your Google Gemini API key appears invalid or lacks permission. "
            "Please check GEMINI_API_KEY in your .env file."
        )

    if any(token in lower for token in ("timeout", "timed out", "connection", "network", "dns")):
        return AIServiceError(
            "Could not reach Google Gemini due to a network issue or timeout. "
            "Please check your internet connection and try again."
        )

    return AIServiceError(
        "The AI service encountered an unexpected error while processing this request. "
        "Please try again in a moment."
    )


def get_gemini_chat_model():
    """Build a LangChain ChatGoogleGenerativeAI model configured for JSON output."""
    settings = get_settings()
    if not settings.has_real_gemini_key:
        raise AIServiceError(
            "No Google Gemini API key is configured. Add GEMINI_API_KEY to your .env file."
        )

    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
    except ImportError as exc:
        raise AIServiceError(
            "The 'langchain-google-genai' package is not installed. Run 'pip install -r requirements.txt'."
        ) from exc

    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.gemini_api_key,
        temperature=0.0,  # Keep answers consistent and deterministic.
        model_kwargs={"response_mime_type": "application/json"},
    )


def _extract_response_text(response: object) -> str:
    """Safely extract plain string content from a LangChain AI message."""
    content = getattr(response, "content", response)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict) and "text" in part:
                parts.append(str(part["text"]))
            else:
                parts.append(str(part))
        return "\n".join(parts)
    return str(content)


def invoke_json_with_retry(
    messages: list,
    schema_cls: type[SchemaT],
    max_retries: int = 1,
    llm: object | None = None,
) -> SchemaT:
    """Call Gemini with LangChain messages, validate JSON via Pydantic, and retry once if invalid.

    Accepting an optional `llm` argument makes unit testing retry and error paths easy
    without needing a live API key.
    """
    model = llm if llm is not None else get_gemini_chat_model()
    attempt_messages = list(messages)
    last_error = ""

    for attempt in range(max_retries + 1):
        try:
            raw_response = model.invoke(attempt_messages)
        except AIServiceError:
            raise
        except Exception as exc:
            raise translate_ai_exception(exc) from exc

        raw_text = _extract_response_text(raw_response)
        cleaned_json = strip_json_fences(raw_text)

        try:
            data = json.loads(cleaned_json)
            return schema_cls.model_validate(data)
        except (json.JSONDecodeError, ValidationError, TypeError) as exc:
            last_error = str(exc)
            if attempt < max_retries:
                # Ask Gemini once to fix the invalid JSON using the exact validation feedback.
                from langchain_core.messages import HumanMessage

                attempt_messages = list(messages) + [
                    HumanMessage(
                        content=(
                            "Your previous response was not valid JSON matching the required schema. "
                            f"Validation error: {last_error}\n"
                            "Return ONLY a single valid JSON object matching the exact schema. "
                            "Do not include markdown code fences or commentary."
                        )
                    )
                ]
                continue

    raise AIServiceError(
        "The AI returned an invalid data format twice in a row. "
        "Please try analyzing this resume again."
    )
