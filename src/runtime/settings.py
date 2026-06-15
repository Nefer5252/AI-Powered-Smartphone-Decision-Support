from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field, field_validator


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseModel):
    database_url: str
    cors_origins: tuple[str, ...]
    model_paths: dict[str, Path]
    confidence_threshold: float = Field(0.5, ge=0, le=1)
    model_confidence_thresholds: dict[str, float]
    max_upload_bytes: int = Field(10 * 1024 * 1024, gt=0)
    max_image_pixels: int = Field(24_000_000, gt=0)
    max_concurrent_inference: int = Field(2, gt=0, le=32)
    openrouter_api_key: str = ""
    openrouter_site_url: str = ""
    openrouter_models: tuple[str, ...] = ("openrouter/free",)
    groq_api_key: str = ""
    groq_models: tuple[str, ...] = (
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "meta-llama/llama-4-scout-17b-16e-instruct",
        "qwen/qwen3-32b",
    )
    assistant_explain_models: tuple[str, ...] = ("openrouter/free",)
    log_level: str = "INFO"

    @field_validator("cors_origins")
    @classmethod
    def require_origins(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if not value:
            raise ValueError("At least one CORS origin is required.")
        return value

    @field_validator("model_confidence_thresholds")
    @classmethod
    def validate_model_thresholds(cls, value: dict[str, float]) -> dict[str, float]:
        if set(value) != {"model1", "model2", "model3"}:
            raise ValueError("Confidence thresholds are required for model1, model2, and model3.")
        if any(threshold < 0 or threshold > 1 for threshold in value.values()):
            raise ValueError("Model confidence thresholds must be between zero and one.")
        return value

    @classmethod
    def from_env(cls) -> "Settings":
        default_database = PROJECT_ROOT / "data" / "smartphones.db"
        database_url = os.getenv("DATABASE_URL", "").strip()
        if not database_url:
            database_path = Path(os.getenv("DATABASE_PATH", str(default_database)))
            database_url = f"sqlite:///{database_path.as_posix()}"
        origins = tuple(
            origin.strip()
            for origin in os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,http://localhost:5174,http://localhost:3000,"
                "http://127.0.0.1:5173",
            ).split(",")
            if origin.strip()
        )
        model_paths = {
            key: Path(
                os.getenv(
                    f"{key.upper()}_PATH",
                    str(PROJECT_ROOT / "computer_vision" / "models" / "onnx" / f"model_{index}.onnx"),
                )
            )
            for index, key in enumerate(("model1", "model2", "model3"), start=1)
        }
        confidence_threshold = float(os.getenv("VISION_CONFIDENCE_THRESHOLD", "0.5"))
        model_confidence_thresholds = {
            "model1": float(os.getenv("MODEL1_CONFIDENCE_THRESHOLD", "0.975")),
            "model2": float(os.getenv("MODEL2_CONFIDENCE_THRESHOLD", str(confidence_threshold))),
            "model3": float(os.getenv("MODEL3_CONFIDENCE_THRESHOLD", str(confidence_threshold))),
        }
        return cls(
            database_url=database_url,
            cors_origins=origins,
            model_paths=model_paths,
            confidence_threshold=confidence_threshold,
            model_confidence_thresholds=model_confidence_thresholds,
            max_upload_bytes=int(os.getenv("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024))),
            max_image_pixels=int(os.getenv("MAX_IMAGE_PIXELS", "24000000")),
            max_concurrent_inference=int(os.getenv("MAX_CONCURRENT_INFERENCE", "2")),
            openrouter_api_key=os.getenv("OPENROUTER_API_KEY", ""),
            openrouter_site_url=os.getenv("OPENROUTER_SITE_URL", "").strip(),
            openrouter_models=tuple(
                model.strip()
                for model in os.getenv("OPENROUTER_MODELS", "openrouter/free").split(",")
                if model.strip()
            ),
            groq_api_key=os.getenv("GROQ_API_KEY", ""),
            groq_models=tuple(
                model.strip()
                for model in os.getenv(
                    "GROQ_MODELS",
                    "llama-3.3-70b-versatile,llama-3.1-8b-instant,"
                    "meta-llama/llama-4-scout-17b-16e-instruct,qwen/qwen3-32b",
                ).split(",")
                if model.strip()
            ),
            assistant_explain_models=tuple(
                model.strip()
                for model in os.getenv(
                    "ASSISTANT_EXPLAIN_MODELS",
                    "openrouter/free",
                ).split(",")
                if model.strip()
            ),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
        )


@lru_cache
def get_settings() -> Settings:
    return Settings.from_env()
