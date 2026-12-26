import logging
from typing import Any, TypeVar

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.core.exceptions import ProviderUnavailableError

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


def get_provider_status(settings: Settings | None = None) -> dict[str, Any]:
    cfg = settings or get_settings()
    return {
        "provider": cfg.llm_provider,
        "model": cfg.active_llm_model,
        "fallback_model": (
            cfg.gemini_fallback_model if cfg.llm_provider == "gemini" else None
        ),
        "configured": cfg.active_llm_configured,
    }


def get_chat_model(
    *,
    temperature: float = 0.0,
    model_override: str | None = None,
    max_retries: int = 1,
    settings: Settings | None = None,
    **overrides: Any,
) -> BaseChatModel:
    """Instantiate the configured LangChain chat model (Gemini or Groq only).

    No OpenAI integration is included. Only the active provider's API key is required.
    """
    cfg = settings or get_settings()
    provider = cfg.llm_provider.lower().strip()

    if provider == "gemini":
        api_key = cfg.gemini_api_key.strip()
        if not api_key:
            raise ProviderUnavailableError(
                "GEMINI_API_KEY is not configured. Add it to .env or switch LLM_PROVIDER=groq."
            )
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=model_override or cfg.gemini_model,
            google_api_key=api_key,
            temperature=temperature,
            timeout=cfg.llm_timeout_seconds,
            max_retries=max_retries,
            **overrides,
        )

    if provider == "groq":
        api_key = cfg.groq_api_key.strip()
        if not api_key:
            raise ProviderUnavailableError(
                "GROQ_API_KEY is not configured. Add it to .env or switch LLM_PROVIDER=gemini."
            )
        from langchain_groq import ChatGroq

        return ChatGroq(
            model=model_override or cfg.groq_model,
            api_key=api_key,
            temperature=temperature,
            timeout=cfg.llm_timeout_seconds,
            max_retries=max_retries,
            **overrides,
        )

    raise ProviderUnavailableError(
        f"Unsupported LLM_PROVIDER '{provider}'. Choose 'gemini' or 'groq'."
    )


def invoke_structured_with_fallback(
    schema: type[T],
    messages: list[tuple[str, str]],
    *,
    temperature: float = 0.0,
    settings: Settings | None = None,
) -> tuple[T, str]:
    """Invoke structured LLM output with optional Gemini fallback model on transient errors.

    Returns (validated_pydantic_instance, model_name_used).
    """
    cfg = settings or get_settings()
    candidate_models = [cfg.active_llm_model]
    if (
        cfg.llm_provider == "gemini"
        and cfg.gemini_fallback_model.strip()
        and cfg.gemini_fallback_model.strip() != cfg.gemini_model.strip()
    ):
        candidate_models.append(cfg.gemini_fallback_model.strip())

    last_exc: Exception | None = None
    for idx, model_name in enumerate(candidate_models):
        has_fallback = idx + 1 < len(candidate_models)
        llm = get_chat_model(
            temperature=temperature,
            model_override=model_name,
            # Fail fast on primary when a fallback model is configured
            max_retries=0 if has_fallback else 1,
            settings=cfg,
        ).with_structured_output(schema)
        try:
            raw = llm.invoke(messages)
            validated = raw if isinstance(raw, schema) else schema.model_validate(raw)
            return validated, model_name
        except ProviderUnavailableError:
            raise
        except Exception as exc:
            last_exc = exc
            if idx + 1 < len(candidate_models):
                logger.warning(
                    "LLM model '%s' failed (%s); falling back to '%s'.",
                    model_name,
                    exc,
                    candidate_models[idx + 1],
                )
            continue

    assert last_exc is not None
    raise last_exc
