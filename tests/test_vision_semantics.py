import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from src.vision.inference import VisionInference, decode_and_letterbox
from src.yolo_postprocess import extract_detections


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODEL_FIXTURE = (
    PROJECT_ROOT
    / "computer_vision"
    / "validation_fixtures"
    / "oneplus_13_generated.png"
)


def test_raw_probabilities_are_not_passed_through_sigmoid():
    predictions = np.zeros((1, 6, 1), dtype=np.float32)
    predictions[0, :4, 0] = [50, 50, 20, 20]
    predictions[0, 4:, 0] = [0.29, 0.1]
    model_id, confidence, detections = extract_detections(
        predictions,
        ["a", "b"],
        (100, 100),
        (100, 100),
        conf_threshold=0.3,
    )
    assert model_id == "unknown_device"
    assert confidence == 0
    assert detections == []


def test_probability_above_threshold_is_preserved():
    predictions = np.zeros((1, 6, 1), dtype=np.float32)
    predictions[0, :4, 0] = [50, 50, 20, 20]
    predictions[0, 4:, 0] = [0.75, 0.1]
    model_id, confidence, detections = extract_detections(
        predictions,
        ["a", "b"],
        (100, 100),
        (100, 100),
        conf_threshold=0.3,
    )
    assert model_id == "a"
    assert confidence == pytest.approx(0.75)
    assert detections[0]["confidence"] == pytest.approx(0.75)


@pytest.mark.parametrize("size", [(800, 400), (400, 800)])
def test_letterbox_transform_maps_full_source_box(size):
    image = Image.new("RGB", size, "white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    _, transform = decode_and_letterbox(buffer.getvalue(), (640, 640), max_pixels=1_000_000)
    predictions = np.zeros((1, 5, 1), dtype=np.float32)
    predictions[0, 0, 0] = transform.pad_left + size[0] * transform.scale / 2
    predictions[0, 1, 0] = transform.pad_top + size[1] * transform.scale / 2
    predictions[0, 2, 0] = size[0] * transform.scale
    predictions[0, 3, 0] = size[1] * transform.scale
    predictions[0, 4, 0] = 0.9
    _, _, detections = extract_detections(
        predictions,
        ["phone"],
        size,
        (640, 640),
        transform=transform,
    )
    box = detections[0]["bbox"]
    assert box["x"] == pytest.approx(size[0] / 2, abs=0.2)
    assert box["y"] == pytest.approx(size[1] / 2, abs=0.2)
    assert box["width"] == pytest.approx(size[0], abs=0.2)
    assert box["height"] == pytest.approx(size[1], abs=0.2)


@pytest.mark.model_integration
@pytest.mark.parametrize("model_key", ["model1", "model2", "model3"])
def test_checked_in_model_recognizes_labeled_fixture(model_key):
    model_path = (
        PROJECT_ROOT
        / "computer_vision"
        / "models"
        / "onnx"
        / f"model_{model_key[-1]}.onnx"
    )
    if not model_path.is_file() or not MODEL_FIXTURE.is_file():
        pytest.skip("Local ONNX artifact or validation fixture is not available.")

    vision = VisionInference()
    try:
        result = vision.detect(MODEL_FIXTURE.read_bytes(), model_key)
    finally:
        vision.close()

    assert result.model_id == "oneplus_13"
    assert result.confidence_score >= 0.75
    assert result.detections


@pytest.mark.model_integration
@pytest.mark.parametrize("model_key", ["model1", "model2", "model3"])
def test_checked_in_model_rejects_neutral_image(model_key):
    model_path = (
        PROJECT_ROOT
        / "computer_vision"
        / "models"
        / "onnx"
        / f"model_{model_key[-1]}.onnx"
    )
    if not model_path.is_file():
        pytest.skip("Local ONNX artifact is not available.")

    image = Image.new("RGB", (640, 480), (127, 127, 127))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")

    vision = VisionInference()
    try:
        result = vision.detect(buffer.getvalue(), model_key)
    finally:
        vision.close()

    assert result.model_id == "unknown_device"
    assert result.confidence_score == 0
    assert result.detections == []
