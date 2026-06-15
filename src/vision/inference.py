"""Deep vision inference interface shared by HTTP and WebSocket callers."""

from __future__ import annotations

import io
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from src.onnx_model import ONNXModel
from src.runtime import Settings, get_settings
from src.yolo_postprocess import extract_detections


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CLASS_NAMES = (
    "asus_rog_phone_9_pro",
    "apple_iphone_16e",
    "apple_iphone_17_pm",
    "nothing_cmf_phone_2_pro",
    "oneplus_13",
    "oppo_find_x9_pro",
    "samsung_galaxy_a56_5g",
    "samsung_s25_ultra",
    "samsung_galaxy_z_fold_7",
    "xiaomi_15t",
)


@dataclass(frozen=True)
class ModelSpecification:
    key: str
    path: Path
    class_names: tuple[str, ...] = DEFAULT_CLASS_NAMES
    confidence_threshold: float = 0.5
    iou_threshold: float = 0.45
    class_agnostic_nms: bool = False


MODEL_REGISTRY = {
    key: ModelSpecification(
        key=key,
        path=PROJECT_ROOT / "computer_vision" / "models" / "onnx" / f"model_{index}.onnx",
        confidence_threshold=0.975 if key == "model1" else 0.5,
    )
    for index, key in enumerate(("model1", "model2", "model3"), start=1)
}
DEFAULT_MODEL_KEY = "model3"


@dataclass(frozen=True)
class ImageTransform:
    source_width: int
    source_height: int
    target_width: int
    target_height: int
    scale: float
    pad_left: int
    pad_top: int


@dataclass(frozen=True)
class DetectionResult:
    model_id: str
    confidence_score: float
    detections: list[dict[str, Any]]
    image_width: int
    image_height: int


def decode_and_letterbox(
    image_bytes: bytes,
    target_size: tuple[int, int],
    *,
    max_pixels: int,
) -> tuple[np.ndarray, ImageTransform]:
    with Image.open(io.BytesIO(image_bytes)) as source:
        image = source.convert("RGB")
    source_width, source_height = image.size
    if source_width * source_height > max_pixels:
        raise ValueError("Decoded image exceeds the pixel limit.")

    target_width, target_height = target_size
    scale = min(target_width / source_width, target_height / source_height)
    resized_width = max(1, round(source_width * scale))
    resized_height = max(1, round(source_height * scale))
    resized = image.resize((resized_width, resized_height), Image.Resampling.BILINEAR)
    pad_left = (target_width - resized_width) // 2
    pad_top = (target_height - resized_height) // 2
    canvas = Image.new("RGB", (target_width, target_height), (114, 114, 114))
    canvas.paste(resized, (pad_left, pad_top))

    array = np.asarray(canvas, dtype=np.float32) / 255.0
    tensor = np.expand_dims(array.transpose(2, 0, 1), axis=0)
    return tensor, ImageTransform(
        source_width=source_width,
        source_height=source_height,
        target_width=target_width,
        target_height=target_height,
        scale=scale,
        pad_left=pad_left,
        pad_top=pad_top,
    )


class VisionInference:
    def __init__(
        self,
        registry: dict[str, ModelSpecification] | None = None,
        *,
        max_upload_bytes: int = 10 * 1024 * 1024,
        max_pixels: int = 24_000_000,
    ):
        self.registry = registry or MODEL_REGISTRY
        self.max_upload_bytes = max_upload_bytes
        self.max_pixels = max_pixels
        self._models: dict[str, ONNXModel] = {}
        self._lock = threading.Lock()

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "VisionInference":
        runtime = settings or get_settings()
        registry = {
            key: ModelSpecification(
                key=key,
                path=path,
                confidence_threshold=runtime.model_confidence_thresholds.get(
                    key,
                    runtime.confidence_threshold,
                ),
            )
            for key, path in runtime.model_paths.items()
        }
        return cls(
            registry,
            max_upload_bytes=runtime.max_upload_bytes,
            max_pixels=runtime.max_image_pixels,
        )

    def model_status(self) -> dict[str, bool]:
        return {key: specification.path.is_file() for key, specification in self.registry.items()}

    def _model(self, specification: ModelSpecification) -> ONNXModel:
        with self._lock:
            model = self._models.get(specification.key)
            if model is None:
                model = ONNXModel.load(str(specification.path))
                self._models[specification.key] = model
            return model

    @staticmethod
    def _input_size(model: ONNXModel) -> tuple[int, int]:
        shape = model.session.get_inputs()[0].shape
        if len(shape) >= 4 and isinstance(shape[2], int) and isinstance(shape[3], int):
            return int(shape[3]), int(shape[2])
        return 640, 640

    def detect(self, image_bytes: bytes, model_key: str | None = None) -> DetectionResult:
        if not image_bytes:
            raise ValueError("Image is empty.")
        if len(image_bytes) > self.max_upload_bytes:
            raise ValueError("Image exceeds the upload limit.")
        key = (model_key or DEFAULT_MODEL_KEY).strip().lower()
        specification = self.registry.get(key)
        if specification is None:
            raise KeyError(key)
        if not specification.path.is_file():
            raise FileNotFoundError(specification.path.name)

        model = self._model(specification)
        input_size = self._input_size(model)
        tensor, transform = decode_and_letterbox(
            image_bytes,
            input_size,
            max_pixels=self.max_pixels,
        )
        outputs = model.predict(tensor)
        if not outputs:
            raise RuntimeError("Model returned no outputs.")
        output = np.asarray(outputs[0])
        expected_channels = 4 + len(specification.class_names)
        if output.ndim != 3 or output.shape[1] != expected_channels:
            raise RuntimeError(
                f"Model output has {output.shape[1] if output.ndim >= 2 else 'unknown'} "
                f"channels; expected {expected_channels}."
            )
        model_id, confidence, detections = extract_detections(
            output,
            list(specification.class_names),
            (transform.source_width, transform.source_height),
            input_size,
            conf_threshold=specification.confidence_threshold,
            iou_threshold=specification.iou_threshold,
            transform=transform,
            class_agnostic=specification.class_agnostic_nms,
        )
        return DetectionResult(
            model_id=model_id,
            confidence_score=confidence,
            detections=detections,
            image_width=transform.source_width,
            image_height=transform.source_height,
        )

    def close(self) -> None:
        with self._lock:
            for model in self._models.values():
                model.close()
            self._models.clear()
