import asyncio

from src.assistant.service import AssistantService
from src.assistant.providers import default_providers
from src.runtime.settings import Settings


class FakeProvider:
    name = "fake"
    models = {"openrouter/free"}

    def __init__(self):
        self.messages = []

    async def complete(self, model, messages):
        self.messages = messages
        return "provider answer"


def test_assistant_payload_contains_current_question_once():
    provider = FakeProvider()
    service = AssistantService([provider])
    result = asyncio.run(
        service.answer(
            mode="chat",
            question="Which phone wins?",
            phone_specs=[],
            ranking_data=None,
            conversation_history=[
                {"role": "user", "content": "Prior question"},
                {"role": "assistant", "content": "Prior answer"},
            ],
            model="openrouter/free",
        )
    )
    assert result.answer == "provider answer"
    assert result.provider == "fake"
    assert sum(
        message["content"] == "Which phone wins?" for message in provider.messages
    ) == 1


class FailingProvider(FakeProvider):
    async def complete(self, model, messages):
        raise RuntimeError("offline")


def test_assistant_returns_structured_fallback_metadata():
    result = asyncio.run(
        AssistantService([FailingProvider()]).answer(
            mode="chat",
            question="Help",
            phone_specs=[],
            ranking_data=None,
            conversation_history=[],
            model="openrouter/free",
        )
    )
    assert result.fallback
    assert result.provider == "local"
    assert result.model == "template_fallback"


def test_openrouter_referrer_is_only_sent_when_configured(monkeypatch):
    monkeypatch.delenv("OPENROUTER_SITE_URL", raising=False)
    without_referrer = default_providers(Settings.from_env())[0]
    assert "HTTP-Referer" not in without_referrer.extra_headers

    monkeypatch.setenv("OPENROUTER_SITE_URL", "https://smartpick.example.test")
    with_referrer = default_providers(Settings.from_env())[0]
    assert with_referrer.extra_headers["HTTP-Referer"] == "https://smartpick.example.test"
