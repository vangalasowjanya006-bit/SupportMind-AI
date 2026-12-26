from types import SimpleNamespace
from unittest.mock import patch

import pytest
from pydantic import BaseModel

from app.agents.llm_provider import (
    get_chat_model,
    get_provider_status,
    invoke_structured_with_fallback,
)
from app.core.config import Settings
from app.core.exceptions import ProviderUnavailableError


class _DummySchema(BaseModel):
    label: str


def test_gemini_provider_missing_key_raises_cleanly():
    settings = Settings(database_url="sqlite:///:memory:", llm_provider="gemini", gemini_api_key="")
    status = get_provider_status(settings)
    assert status["provider"] == "gemini"
    assert status["configured"] is False
    with pytest.raises(ProviderUnavailableError):
        get_chat_model(settings=settings)


def test_groq_provider_missing_key_raises_cleanly():
    settings = Settings(database_url="sqlite:///:memory:", llm_provider="groq", groq_api_key="")
    status = get_provider_status(settings)
    assert status["provider"] == "groq"
    assert status["configured"] is False
    with pytest.raises(ProviderUnavailableError):
        get_chat_model(settings=settings)


def test_only_selected_provider_key_required():
    gemini_only = Settings(
        database_url="sqlite:///:memory:",
        llm_provider="gemini",
        gemini_api_key="fake-gemini-key",
        groq_api_key="",
    )
    groq_only = Settings(
        database_url="sqlite:///:memory:",
        llm_provider="groq",
        gemini_api_key="",
        groq_api_key="fake-groq-key",
    )
    assert gemini_only.active_llm_configured is True
    assert groq_only.active_llm_configured is True


def test_resolved_database_url_encodes_special_password_chars():
    settings = Settings(
        postgres_host="postgres",
        postgres_port=5432,
        postgres_db="supportmind_ai",
        postgres_user="postgres",
        postgres_password="p@ss:w#rd/1%",
    )
    url = settings.resolved_database_url
    assert url == "postgresql+psycopg://postgres:p%40ss%3Aw%23rd%2F1%25@postgres:5432/supportmind_ai"


def test_gemini_fallback_model_used_on_primary_failure():
    settings = Settings(
        database_url="sqlite:///:memory:",
        llm_provider="gemini",
        gemini_api_key="fake-key",
        gemini_model="gemini-3.8-flash",
        gemini_fallback_model="gemini-3.5-flash-lite",
    )
    called_models: list[str] = []

    def _fake_get_chat_model(*, model_override=None, **_kwargs):
        called_models.append(model_override)

        class _Structured:
            def invoke(self, _messages):
                if model_override == "gemini-3.8-flash":
                    raise RuntimeError("503 high demand")
                return _DummySchema(label="ok")

        return SimpleNamespace(with_structured_output=lambda _schema: _Structured())

    with patch("app.agents.llm_provider.get_chat_model", side_effect=_fake_get_chat_model):
        result, used = invoke_structured_with_fallback(
            _DummySchema,
            [("human", "hello")],
            settings=settings,
        )

    assert called_models == ["gemini-3.8-flash", "gemini-3.5-flash-lite"]
    assert used == "gemini-3.5-flash-lite"
    assert result.label == "ok"

