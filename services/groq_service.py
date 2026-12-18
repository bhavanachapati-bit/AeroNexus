"""Groq Llama 3.3 integration with retry, timeout, and deterministic fallback."""

import json
import os
import time
from typing import Any, Callable

from utils.logger import get_logger
from utils.validators import extract_json_object

logger = get_logger("aeronexus.groq")


class GroqService:
    """Wrapper around Groq Llama 3.3 API with resilience and structured JSON parsing."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout: int | None = None,
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.getenv("GROQ_API_KEY", "")).strip()
        self.model = model or os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
        self.timeout = timeout or int(os.getenv("GROQ_TIMEOUT_SECONDS", "25"))

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate_structured_json(
        self,
        system_prompt: str,
        user_payload: dict[str, Any],
        fallback_fn: Callable[[], dict[str, Any]],
        max_retries: int = 2,
    ) -> tuple[dict[str, Any], str]:
        """Call Groq Llama 3.3 for structured JSON; fall back deterministically on failure.

        Returns:
            Tuple of (parsed_json_dict, provider_label).
        """
        if not self.is_configured:
            logger.info("GROQ_API_KEY not set; using deterministic fallback logic.")
            return fallback_fn(), "deterministic-fallback"

        try:
            from groq import Groq
        except ImportError:
            logger.warning("groq SDK unavailable; using deterministic fallback.")
            return fallback_fn(), "deterministic-fallback"

        user_content = (
            "Analyze the following airport operations JSON and respond ONLY with a valid JSON object.\n"
            + json.dumps(user_payload, indent=2, default=str)
        )

        last_error: Exception | None = None
        for attempt in range(max_retries + 1):
            try:
                client = Groq(api_key=self.api_key, timeout=self.timeout)
                response = client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_content},
                    ],
                    temperature=0.2,
                    max_tokens=1500,
                    response_format={"type": "json_object"},
                )
                raw = response.choices[0].message.content or ""
                parsed = extract_json_object(raw)
                return parsed, f"groq:{self.model}"
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                logger.warning(
                    "Groq API call failed (attempt %d/%d): %s",
                    attempt + 1,
                    max_retries + 1,
                    exc,
                )
                if attempt < max_retries:
                    time.sleep(0.5 * (2**attempt))

        logger.error("Groq API exhausted retries (%s); using deterministic fallback.", last_error)
        return fallback_fn(), "deterministic-fallback"
