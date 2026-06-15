"""Shared assistant orchestration for chat and ranking explanations."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Literal

from src.assistant.providers import AssistantProvider, default_providers
from src.runtime import get_settings


AssistantMode = Literal["chat", "explain"]
DEFAULT_CHAT_MODEL = "openrouter/free"
DEFAULT_EXPLAIN_MODEL = "openrouter/free"

GENERAL_SYSTEM_PROMPT = """You are SmartPick AI, a smartphone decision-support assistant.
Use only the supplied catalog and ranking evidence for specific claims. Do not claim live
prices, availability, or news. Keep answers concise and practical."""

EXPLAIN_SYSTEM_PROMPT = """You are SmartPick AI explaining a saved TOPSIS analysis.
Use the exact saved weighting method, ranking, and evidence. Never call direct weighting
AHP, invent specifications, or alter the ranking."""


@dataclass(frozen=True)
class AssistantAnswer:
    answer: str
    provider: str
    model: str
    fallback: bool
    latency_ms: int
    evidence_available: list[str]


def _catalog_context(phone_specs: list[dict[str, Any]]) -> str:
    lines = ["## Smartphone Catalog"]
    for phone in phone_specs:
        lines.append(f"### {phone.get('model_name', 'Unknown')}")
        specs = phone.get("specs", {})
        for key, value in specs.items():
            lines.append(f"- {key}: {value}")
    return "\n".join(lines)


def _ranking_context(ranking_data: dict[str, Any] | None) -> str:
    if not ranking_data:
        return "## Ranking Context\nNo saved ranking was supplied."
    lines = [
        "## Ranking Context",
        f"Method: {ranking_data.get('method', 'Unknown')}",
    ]
    for item in ranking_data.get("rankings", []):
        lines.append(
            f"- Rank {item['rank']}: {item['model_name']} "
            f"(score={item['score']}, closeness={item['closeness_coefficient']})"
        )
    lines.append("### Weights")
    for criterion, weight in ranking_data.get("weights_used", {}).items():
        lines.append(f"- {criterion}: {weight}")
    sensitivity = ranking_data.get("sensitivity")
    if sensitivity:
        lines.append(
            f"Stability: {'stable' if sensitivity.get('winner_stable') else 'sensitive'}; "
            f"score margin={sensitivity.get('base_score_margin')}"
        )
    return "\n".join(lines)


def _fallback(
    mode: AssistantMode,
    ranking_data: dict[str, Any] | None,
    evidence_available: list[str],
) -> str:
    if ranking_data and ranking_data.get("top_match"):
        top = ranking_data["top_match"]
        method = ranking_data.get("method", "the saved method")
        return (
            f"Based on the saved {method} analysis, {top.get('model_name', 'the top phone')} "
            f"ranks first with a score of {top.get('score', 0):.2f}. "
            f"Available evidence: {', '.join(evidence_available)}. "
            "The external assistant provider is unavailable, so this answer uses saved evidence only."
        )
    if mode == "explain":
        return "No saved ranking evidence is available to explain."
    return (
        "The external assistant provider is unavailable. I can still use the seeded catalog, "
        "but no saved ranking evidence was supplied."
    )


class AssistantService:
    def __init__(
        self,
        providers: list[AssistantProvider] | None = None,
        *,
        explain_models: set[str] | None = None,
    ):
        configured = providers or default_providers()
        self.providers = {
            model: provider
            for provider in configured
            for model in provider.models
        }
        self.explain_models = explain_models or set(get_settings().assistant_explain_models)

    def supports(self, mode: AssistantMode, model: str) -> bool:
        if mode == "explain":
            return model in self.providers and model in self.explain_models
        return model in self.providers

    async def answer(
        self,
        *,
        mode: AssistantMode,
        question: str,
        phone_specs: list[dict[str, Any]],
        ranking_data: dict[str, Any] | None,
        conversation_history: list[dict[str, str]],
        model: str,
    ) -> AssistantAnswer:
        if not self.supports(mode, model):
            raise ValueError(f"Unsupported {mode} model: {model}")

        evidence_available = ["catalog"]
        if ranking_data:
            evidence_available.extend(["ranking", "weights"])
            if ranking_data.get("sensitivity"):
                evidence_available.append("sensitivity")

        messages = [
            {
                "role": "system",
                "content": EXPLAIN_SYSTEM_PROMPT if mode == "explain" else GENERAL_SYSTEM_PROMPT,
            },
            {
                "role": "system",
                "content": f"{_catalog_context(phone_specs)}\n\n{_ranking_context(ranking_data)}",
            },
            *conversation_history,
            {"role": "user", "content": question},
        ]

        started = time.perf_counter()
        provider = self.providers[model]
        try:
            answer = await provider.complete(model, messages)
            return AssistantAnswer(
                answer=answer,
                provider=provider.name,
                model=model,
                fallback=False,
                latency_ms=round((time.perf_counter() - started) * 1000),
                evidence_available=evidence_available,
            )
        except Exception:
            return AssistantAnswer(
                answer=_fallback(mode, ranking_data, evidence_available),
                provider="local",
                model="template_fallback",
                fallback=True,
                latency_ms=round((time.perf_counter() - started) * 1000),
                evidence_available=evidence_available,
            )
