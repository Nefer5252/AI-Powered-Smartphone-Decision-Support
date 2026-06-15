"""API routes for the decision-support system.

Endpoints
---------
GET  /api/smartphones       – List all smartphones
GET  /api/smartphones/{id}  – Get single phone details
GET  /api/criteria          – List all criteria with directions
POST /api/preferences       – Submit preference sliders → direct weights
POST /api/rank              – Run TOPSIS ranking
GET  /api/rank/{id}         – Retrieve a saved ranking
POST /api/explain           – Ask AI to explain a ranking
GET  /api/artifacts         – List training artifacts
"""

from __future__ import annotations

import csv
import json
import logging
import time
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.api.schemas import (
    ChatRequest,
    ChatResponse,
    CriteriaListResponse,
    CriterionResponse,
    ExplainRequest,
    ExplainResponse,
    PreferencesRequest,
    PreferencesResponse,
    PairwisePreferencesRequest,
    PairwisePreferencesResponse,
    RankingEntry,
    RankingResponse,
    RankRequest,
    RenameAnalysisRequest,
    SavedAnalysisListResponse,
    SavedAnalysisSummary,
    SmartphoneListResponse,
    SmartphoneResponse,
    SmartphoneSpecs,
    CatalogProvenance,
    TopMatchResponse,
)
from src.database.database import get_db
from src.database.models import Criterion, Smartphone
from src.catalog import get_active_phone, list_active_phones
from src.decision_engine.analysis import (
    DIRECT_METHOD,
    PreferenceValidationError,
    analyze,
    calculate_sensitivity,
    calculate_pairwise_weights,
    normalize_direct_weights,
)
from src.decision_engine.criteria import CRITERIA_ORDER
from src.assistant import AssistantService, DEFAULT_CHAT_MODEL, DEFAULT_EXPLAIN_MODEL
from src.saved_analysis import service as saved_analyses
from src.onnx_model import ONNXModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Decision Support"])
assistant_service = AssistantService()


# ── Helpers ──────────────────────────────────────────────────────────────────

_DEFAULT_SCORES_CACHE: Optional[Dict[str, float]] = None


def _build_default_scores(db: Session) -> Dict[str, float]:
    """Pre-compute a default balanced-weights TOPSIS score for every phone."""
    phones = list_active_phones(db)
    if not phones:
        return {}
    phone_dicts = [p.to_criteria_dict() for p in phones]
    balanced_prefs = {c: 0.5 for c in CRITERIA_ORDER}
    weights = normalize_direct_weights(balanced_prefs)
    result = analyze(phone_dicts, direct_weights=weights)
    scores: Dict[str, float] = {}
    for entry in result["rankings"]:
        scores[entry["id"]] = entry["score"]
    return scores


def _phone_to_response(p: Smartphone, scores: Dict[str, float]) -> SmartphoneResponse:
    """Convert an ORM Smartphone to a Pydantic SmartphoneResponse."""
    return SmartphoneResponse(
        id=p.id,
        brand=p.brand,
        model_name=p.model_name,
        image_url=p.image_url or "",
        supported_by_cv=p.supported_by_cv,
        tech_specs=json.loads(p.tech_specs) if p.tech_specs else {},
        default_score=scores.get(p.id),
        specs=SmartphoneSpecs(
            price=p.price,
            battery_mah=p.battery_mah,
            camera_score=p.camera_score,
            antutu_score=p.antutu_score,
            storage_gb=p.storage_gb,
            weight_g=p.weight_g,
            charging_watts=p.charging_watts,
            screen_ratio=p.screen_ratio,
        ),
        provenance=CatalogProvenance(
            source_label=p.source_label,
            source_url=p.source_url,
            data_as_of=p.data_as_of,
            catalog_version=p.catalog_version,
        ),
    )


# ── Smartphones ──────────────────────────────────────────────────────────────

@router.get("/smartphones", response_model=SmartphoneListResponse)
def list_smartphones(db: Session = Depends(get_db)):
    """Return all smartphones in the database."""
    phones = list_active_phones(db)
    scores = _build_default_scores(db)
    return SmartphoneListResponse(
        smartphones=[_phone_to_response(p, scores) for p in phones]
    )


@router.get("/smartphones/{phone_id}", response_model=SmartphoneResponse)
def get_smartphone(phone_id: str, db: Session = Depends(get_db)):
    """Return a single smartphone by ID."""
    phone = get_active_phone(db, phone_id)
    if phone is None:
        raise HTTPException(status_code=404, detail=f"Smartphone '{phone_id}' not found.")
    scores = _build_default_scores(db)
    return _phone_to_response(phone, scores)


# ── Criteria ─────────────────────────────────────────────────────────────────

@router.get("/criteria", response_model=CriteriaListResponse)
def list_criteria(db: Session = Depends(get_db)):
    """Return all criteria with directions."""
    criteria = db.query(Criterion).all()
    return CriteriaListResponse(
        criteria=[
            CriterionResponse(id=c.id, name=c.name, direction=c.direction, unit=c.unit)
            for c in criteria
        ]
    )


# ── Preferences ──────────────────────────────────────────────────────────────

@router.post("/preferences", response_model=PreferencesResponse)
def submit_preferences(prefs: PreferencesRequest):
    """Submit slider preferences and receive normalized direct weights."""
    raw = prefs.to_raw_dict()
    weights = normalize_direct_weights(raw)
    return PreferencesResponse(weights=weights)


@router.post("/preferences/pairwise", response_model=PairwisePreferencesResponse)
def validate_pairwise_preferences(body: PairwisePreferencesRequest):
    try:
        evidence = calculate_pairwise_weights(body.pairwise_matrix)
    except PreferenceValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return PairwisePreferencesResponse(
        weights=evidence.weights,
        lambda_max=evidence.lambda_max,
        consistency_index=evidence.consistency_index,
        consistency_ratio=evidence.consistency_ratio,
        is_consistent=evidence.is_consistent,
    )


# ── Ranking ──────────────────────────────────────────────────────────────────

@router.post("/rank", response_model=RankingResponse)
def run_ranking(
    body: RankRequest | None = None,
    db: Session = Depends(get_db),
):
    """Run TOPSIS ranking with the given (or default) weights."""
    # Default balanced weights if none provided
    if body is None or (body.weights is None and body.pairwise_matrix is None):
        default_prefs = {c: 0.5 for c in CRITERIA_ORDER}
        weights = normalize_direct_weights(default_prefs)
        pairwise_matrix = None
    else:
        weights = body.weights
        pairwise_matrix = body.pairwise_matrix

    # Fetch all phones from DB
    phones = list_active_phones(db)
    if not phones:
        raise HTTPException(status_code=404, detail="No smartphones in database.")

    phone_dicts = [p.to_criteria_dict() for p in phones]

    try:
        result = analyze(
            phone_dicts,
            direct_weights=weights if pairwise_matrix is None else None,
            pairwise_matrix=pairwise_matrix,
        )
    except PreferenceValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    # Persist the result
    ranking_id = str(uuid.uuid4())
    saved_analyses.save_analysis(
        db,
        ranking_id=ranking_id,
        result=result,
        preference_summary=", ".join(
            f"{key}: {value:.1%}" for key, value in result["weights_used"].items()
        ),
    )

    top = result["top_match"]

    return RankingResponse(
        method=result["method"],
        ranking_id=ranking_id,
        top_match=TopMatchResponse(
            rank=top["rank"],
            id=top["id"],
            model_name=top["model_name"],
            brand=top["brand"],
            closeness_coefficient=top["closeness_coefficient"],
            score=top["score"],
        ),
        rankings=[
            RankingEntry(**r) for r in result["rankings"]
        ],
        weights_used=result["weights_used"],
        ideal_best=result["ideal_best"],
        ideal_worst=result["ideal_worst"],
        criteria_directions=result["criteria_directions"],
        weighting_evidence=result.get("weighting_evidence", {}),
        sensitivity=result.get("sensitivity", {}),
    )


@router.get("/rank/{ranking_id}", response_model=RankingResponse)
def get_ranking(ranking_id: str, db: Session = Depends(get_db)):
    """Retrieve a previously saved ranking result."""
    record = saved_analyses.get_analysis(db, ranking_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Ranking '{ranking_id}' not found.")

    result = record.get_results()
    if not result.get("sensitivity") and result.get("rankings"):
        ranked_ids = [entry["id"] for entry in result["rankings"]]
        phones = db.query(Smartphone).filter(Smartphone.id.in_(ranked_ids)).all()
        phones_by_id = {phone.id: phone for phone in phones}
        if all(phone_id in phones_by_id for phone_id in ranked_ids):
            result["sensitivity"] = calculate_sensitivity(
                [phones_by_id[phone_id].to_criteria_dict() for phone_id in ranked_ids],
                result.get("weights_used", record.get_weights()),
                result,
            )
    top = result.get("top_match", {})

    return RankingResponse(
        method=result.get("method", record.method or DIRECT_METHOD),
        ranking_id=ranking_id,
        top_match=TopMatchResponse(**top) if top else TopMatchResponse(
            rank=0, id="", model_name="", brand="", closeness_coefficient=0, score=0
        ),
        rankings=[RankingEntry(**r) for r in result.get("rankings", [])],
        weights_used=result.get("weights_used", {}),
        ideal_best=result.get("ideal_best", {}),
        ideal_worst=result.get("ideal_worst", {}),
        criteria_directions=result.get("criteria_directions", {}),
        weighting_evidence=result.get("weighting_evidence", {}),
        sensitivity=result.get("sensitivity", {}),
    )


@router.get("/analyses", response_model=SavedAnalysisListResponse)
def list_analyses(
    offset: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db),
):
    if offset < 0 or limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="Invalid pagination values.")
    records, total = saved_analyses.list_analyses(db, offset=offset, limit=limit)
    return SavedAnalysisListResponse(
        analyses=[
            SavedAnalysisSummary(
                id=record.id,
                title=record.title,
                method=record.method,
                created_at=record.created_at,
                top_phone_id=record.top_phone_id,
                preference_summary=record.preference_summary,
            )
            for record in records
        ],
        total=total,
    )


@router.patch("/analyses/{ranking_id}", response_model=SavedAnalysisSummary)
def rename_analysis(
    ranking_id: str,
    body: RenameAnalysisRequest,
    db: Session = Depends(get_db),
):
    record = saved_analyses.rename_analysis(
        db,
        ranking_id=ranking_id,
        title=body.title,
    )
    if record is None:
        raise HTTPException(status_code=404, detail=f"Analysis '{ranking_id}' not found.")
    return SavedAnalysisSummary(
        id=record.id,
        title=record.title,
        method=record.method,
        created_at=record.created_at,
        top_phone_id=record.top_phone_id,
        preference_summary=record.preference_summary,
    )


@router.delete("/analyses/{ranking_id}", status_code=204)
def delete_analysis(ranking_id: str, db: Session = Depends(get_db)):
    if not saved_analyses.delete_analysis(db, ranking_id):
        raise HTTPException(status_code=404, detail=f"Analysis '{ranking_id}' not found.")


# ── Explanation ──────────────────────────────────────────────────────────────

@router.post("/chat", response_model=ChatResponse)
async def chat_with_assistant(body: ChatRequest, db: Session = Depends(get_db)):
    """Ask the in-app chatbot for general or ranking-aware smartphone guidance."""
    ranking_data = None
    selected_model = body.model or DEFAULT_CHAT_MODEL
    if not assistant_service.supports("chat", selected_model):
        raise HTTPException(status_code=400, detail="Invalid chat model specified.")

    if body.ranking_id:
        record = saved_analyses.get_analysis(db, body.ranking_id)
        if record is None:
            raise HTTPException(status_code=404, detail=f"Ranking '{body.ranking_id}' not found.")
        ranking_data = record.get_results()

    phones = list_active_phones(db)
    phone_specs = [p.to_display_dict() for p in phones]

    result = await assistant_service.answer(
        mode="chat",
        question=body.question,
        ranking_data=ranking_data,
        phone_specs=phone_specs,
        conversation_history=[message.model_dump() for message in body.conversation_history],
        model=selected_model,
    )
    return ChatResponse(
        answer=result.answer,
        model_used=result.model,
        provider=result.provider,
        fallback=result.fallback,
        latency_ms=result.latency_ms,
        evidence_available=result.evidence_available,
    )


@router.post("/explain", response_model=ExplainResponse)
async def explain_ranking(body: ExplainRequest, db: Session = Depends(get_db)):
    """Ask the AI to explain a ranking result."""
    selected_model = body.model or DEFAULT_EXPLAIN_MODEL
    if not assistant_service.supports("explain", selected_model):
        raise HTTPException(status_code=400, detail="Invalid explain model specified.")

    record = saved_analyses.get_analysis(db, body.ranking_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Ranking '{body.ranking_id}' not found.")

    ranking_data = record.get_results()

    # Get phone specs for context
    phones = list_active_phones(db)
    phone_specs = [p.to_display_dict() for p in phones]

    result = await assistant_service.answer(
        mode="explain",
        question=body.question,
        ranking_data=ranking_data,
        phone_specs=phone_specs,
        conversation_history=[message.model_dump() for message in body.conversation_history],
        model=selected_model,
    )
    return ExplainResponse(
        answer=result.answer,
        model_used=result.model,
        provider=result.provider,
        fallback=result.fallback,
        latency_ms=result.latency_ms,
        evidence_available=result.evidence_available,
    )


# ── Training Artifacts ─────────────────────────────────────────────────────────

ARTIFACT_BASE = Path(__file__).resolve().parents[2] / "computer_vision" / "training_artifacts"

MODEL_DIRS = {
    "model_1": ("model_1", ARTIFACT_BASE / "model_1"),
    "model_2": ("model_2", ARTIFACT_BASE / "model_2"),
    "model_3": ("model_3", ARTIFACT_BASE / "model_3" / "runs"),
}


def _artifact_label_key(path: Path) -> str:
    return "".join(character.lower() for character in path.stem if character.isalnum())


_GALLERY_KEYS = {
    "confusionmatrixnormalized",
    "boxprcurve",
    "boxf1curve",
    "boxpcurve",
    "boxrcurve",
    "results",
}


def _parse_metrics(row: dict[str, str]) -> dict[str, float | str]:
    parsed: dict[str, float | str] = {}
    for key, value in row.items():
        try:
            parsed[key.strip()] = round(float(value), 6)
        except (TypeError, ValueError):
            parsed[key.strip()] = value
    return parsed


def _metric_value(row: dict[str, str]) -> float:
    for key in ("metrics/mAP50-95(B)", "metrics/mAP50(B)", "fitness"):
        raw = row.get(key) or row.get(f" {key}")
        if raw is not None:
            try:
                return float(raw)
            except ValueError:
                continue
    return float("-inf")


@lru_cache(maxsize=3)
def _benchmark_model(model_path: str) -> float | None:
    path = Path(model_path)
    if not path.is_file():
        return None
    try:
        model = ONNXModel.load(str(path), use_cuda=False)
        shape = model.session.get_inputs()[0].shape
        dimensions = [
            dimension if isinstance(dimension, int) and dimension > 0 else (3 if index == 1 else 640)
            for index, dimension in enumerate(shape)
        ]
        dimensions[0] = 1
        sample = np.zeros(dimensions, dtype=np.float32)
        model.predict(sample)
        durations = []
        for _ in range(3):
            started = time.perf_counter()
            model.predict(sample)
            durations.append((time.perf_counter() - started) * 1000)
        model.close()
        return round(sum(durations) / len(durations), 2)
    except Exception:
        logger.exception("Model latency benchmark failed for %s", path.name)
        return None


@router.get("/artifacts", tags=["Artifacts"])
def list_artifacts():
    models: dict[str, dict] = {}
    for key, (name, model_dir) in MODEL_DIRS.items():
        if not model_dir.is_dir():
            continue

        images = [
            path.relative_to(ARTIFACT_BASE).as_posix()
            for path in sorted(model_dir.rglob("*"))
            if path.suffix.lower() in {".png", ".jpg", ".jpeg"}
            and any(
                _artifact_label_key(path).startswith(key)
                for key in _GALLERY_KEYS
            )
        ]

        best_metrics: dict | None = None
        last_metrics: dict | None = None
        best_epoch: int | None = None
        last_epoch: int | None = None
        csv_path = model_dir / "results.csv"
        if csv_path.is_file():
            try:
                with open(csv_path, newline="", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    rows = list(reader)
                    if rows:
                        best_index = max(range(len(rows)), key=lambda index: _metric_value(rows[index]))
                        best_metrics = _parse_metrics(rows[best_index])
                        last_metrics = _parse_metrics(rows[-1])
                        best_epoch = best_index + 1
                        last_epoch = len(rows)
            except Exception:
                logger.exception("Could not parse training metrics for %s", name)

        model_path = Path(__file__).resolve().parents[2] / "computer_vision" / "models" / "onnx" / f"{name}.onnx"

        models[name] = {
            "images": images,
            "best_metrics": best_metrics,
            "last_metrics": last_metrics,
            "best_epoch": best_epoch,
            "last_epoch": last_epoch,
            "model_size_mb": round(model_path.stat().st_size / (1024 * 1024), 2)
            if model_path.is_file()
            else None,
            "latency_ms": _benchmark_model(str(model_path)),
            "evidence_label": "Local training/validation evidence; not production accuracy.",
        }
    return models
