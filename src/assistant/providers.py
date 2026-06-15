"""Assistant provider adapters."""

from __future__ import annotations

from typing import Protocol

import httpx

from src.runtime import Settings, get_settings


class AssistantProvider(Protocol):
    name: str
    models: set[str]

    async def complete(self, model: str, messages: list[dict[str, str]]) -> str:
        ...


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        name: str,
        url: str,
        api_key_env: str,
        api_key: str,
        models: set[str],
        extra_headers: dict[str, str] | None = None,
    ):
        self.name = name
        self.url = url
        self.api_key_env = api_key_env
        self.api_key = api_key
        self.models = models
        self.extra_headers = extra_headers or {}

    async def complete(self, model: str, messages: list[dict[str, str]]) -> str:
        if model not in self.models:
            raise ValueError(f"Model '{model}' is not supported by {self.name}.")
        if not self.api_key:
            raise RuntimeError(f"{self.api_key_env} is not configured.")
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                self.url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    **self.extra_headers,
                },
                json={
                    "model": model,
                    "messages": messages,
                    "max_tokens": 1024,
                    "temperature": 0.7,
                },
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"].strip()


def default_providers(settings: Settings | None = None) -> list[AssistantProvider]:
    runtime = settings or get_settings()
    openrouter_headers = {"X-Title": "SmartPick AI"}
    if runtime.openrouter_site_url:
        openrouter_headers["HTTP-Referer"] = runtime.openrouter_site_url
    return [
        OpenAICompatibleProvider(
            name="openrouter",
            url="https://openrouter.ai/api/v1/chat/completions",
            api_key_env="OPENROUTER_API_KEY",
            api_key=runtime.openrouter_api_key,
            models=set(runtime.openrouter_models),
            extra_headers=openrouter_headers,
        ),
        OpenAICompatibleProvider(
            name="groq",
            url="https://api.groq.com/openai/v1/chat/completions",
            api_key_env="GROQ_API_KEY",
            api_key=runtime.groq_api_key,
            models=set(runtime.groq_models),
        ),
    ]
