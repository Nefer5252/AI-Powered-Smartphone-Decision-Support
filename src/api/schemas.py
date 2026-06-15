"""Pydantic request / response schemas for the decision-support API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# ── Smartphones ──────────────────────────────────────────────────────────────

class SmartphoneSpecs(BaseModel):
    price: float
    battery_mah: float
    camera_score: float
    antutu_score: float
    storage_gb: float
    weight_g: float
    charging_watts: float
    screen_ratio: float


class CatalogProvenance(BaseModel):
    source_label: str
    source_url: Optional[str] = None
    data_as_of: Optional[str] = None
    catalog_version: str


class SmartphoneResponse(BaseModel):
    id: str
    brand: str
    model_name: str
    image_url: str = ""
    supported_by_cv: bool = True
    tech_specs: dict = {}
    default_score: Optional[float] = None
    specs: SmartphoneSpecs
    provenance: CatalogProvenance


class SmartphoneListResponse(BaseModel):
    smartphones: List[SmartphoneResponse]


# ── Criteria ─────────────────────────────────────────────────────────────────

class CriterionResponse(BaseModel):
    id: str
    name: str
    direction: str
    unit: str


class CriteriaListResponse(BaseModel):
    criteria: List[CriterionResponse]


# ── Preferences / AHP ────────────────────────────────────────────────────────

class PreferencesRequest(BaseModel):
    price: float = Field(0.5, ge=0.0, le=1.0)
    battery: float = Field(0.5, ge=0.0, le=1.0)
    camera: float = Field(0.5, ge=0.0, le=1.0)
    antutu: float = Field(0.5, ge=0.0, le=1.0)
    storage: float = Field(0.5, ge=0.0, le=1.0)
    weight: float = Field(0.5, ge=0.0, le=1.0)
    charging: float = Field(0.5, ge=0.0, le=1.0)
    screen_ratio: float = Field(0.5, ge=0.0, le=1.0)

    def to_raw_dict(self) -> Dict[str, float]:
        return {
            "price": self.price,
            "battery": self.battery,
            "camera_score": self.camera,
            "antutu": self.antutu,
            "storage": self.storage,
            "weight": self.weight,
            "charging": self.charging,
            "screen_ratio": self.screen_ratio,
        }


class PreferencesResponse(BaseModel):
    weights: Dict[str, float]


class PairwisePreferencesRequest(BaseModel):
    pairwise_matrix: List[List[float]]


class PairwisePreferencesResponse(BaseModel):
    weights: Dict[str, float]
    lambda_max: float
    consistency_index: float
    consistency_ratio: float
    is_consistent: bool


# ── Ranking ──────────────────────────────────────────────────────────────────

class RankingEntry(BaseModel):
    rank: int
    id: str
    model_name: str
    brand: str
    closeness_coefficient: float
    score: float
    s_plus: float
    s_minus: float
    weighted_normalized: Dict[str, float]


class TopMatchResponse(BaseModel):
    rank: int
    id: str
    model_name: str
    brand: str
    closeness_coefficient: float
    score: float


class RankingResponse(BaseModel):
    method: str = "Direct Weighting + TOPSIS"
    ranking_id: str
    top_match: TopMatchResponse
    rankings: List[RankingEntry]
    weights_used: Dict[str, float]
    ideal_best: Dict[str, float]
    ideal_worst: Dict[str, float]
    criteria_directions: Dict[str, str]
    weighting_evidence: Dict[str, Any] = Field(default_factory=dict)
    sensitivity: Dict[str, Any] = Field(default_factory=dict)


class RankRequest(BaseModel):
    """Request body for POST /api/rank.

    If weights are omitted, default balanced weights are used.
    """
    model_config = ConfigDict(extra="forbid")

    weights: Optional[Dict[str, Any]] = None
    pairwise_matrix: Optional[List[List[float]]] = None


class SavedAnalysisSummary(BaseModel):
    id: str
    title: Optional[str] = None
    method: str
    created_at: datetime
    top_phone_id: Optional[str] = None
    preference_summary: Optional[str] = None


class SavedAnalysisListResponse(BaseModel):
    analyses: List[SavedAnalysisSummary]
    total: int


class RenameAnalysisRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)

    @field_validator("title")
    @classmethod
    def require_visible_title(cls, value: str) -> str:
        title = value.strip()
        if not title:
            raise ValueError("Title must contain visible characters.")
        return title


# ── Explanation ──────────────────────────────────────────────────────────────

class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=4000)


class ExplainRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    ranking_id: str
    conversation_history: List[ConversationMessage] = Field(default_factory=list, max_length=30)
    model: Optional[str] = None

    @model_validator(mode="after")
    def validate_total_history_size(self):
        if sum(len(message.content) for message in self.conversation_history) > 20_000:
            raise ValueError("Conversation history exceeds the total size limit.")
        return self


class ExplainResponse(BaseModel):
    answer: str
    model_used: str = "template"
    provider: str = "local"
    fallback: bool = False
    latency_ms: int = 0
    evidence_available: List[str] = Field(default_factory=list)


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    ranking_id: Optional[str] = None
    conversation_history: List[ConversationMessage] = Field(default_factory=list, max_length=30)
    model: Optional[str] = None

    @model_validator(mode="after")
    def validate_total_history_size(self):
        if sum(len(message.content) for message in self.conversation_history) > 20_000:
            raise ValueError("Conversation history exceeds the total size limit.")
        return self


class ChatResponse(BaseModel):
    answer: str
    model_used: str = "chatbot"
    provider: str = "local"
    fallback: bool = False
    latency_ms: int = 0
    evidence_available: List[str] = Field(default_factory=list)


# ── Detection (matches existing /identify response) ─────────────────────────

class Detection(BaseModel):
    class_name: str = Field(default="", alias="class")
    confidence: float = 0.0
    bbox: list[float] = Field(default_factory=list)


class DetectionResponse(BaseModel):
    detected_object: str = "smartphone"
    model_id: str
    matched_phone_id: Optional[str] = None
    confidence_score: float
    action: str
    detections: list[dict] = Field(default_factory=list)
    image_width: Optional[int] = None
    image_height: Optional[int] = None
