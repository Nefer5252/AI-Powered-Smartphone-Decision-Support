from src.runtime.settings import Settings


def test_settings_read_temporary_environment(monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", "data/test-settings.db")
    monkeypatch.setenv("CORS_ORIGINS", "https://example.test,https://admin.example.test")
    monkeypatch.setenv("VISION_CONFIDENCE_THRESHOLD", "0.65")
    monkeypatch.setenv("MODEL1_CONFIDENCE_THRESHOLD", "0.98")
    monkeypatch.setenv("MAX_UPLOAD_BYTES", "1234")
    monkeypatch.setenv("MAX_CONCURRENT_INFERENCE", "3")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("OPENROUTER_SITE_URL", "https://smartpick.example.test")
    monkeypatch.setenv("GROQ_MODELS", "model-a,model-b")
    settings = Settings.from_env()
    assert settings.database_url.endswith("test-settings.db")
    assert settings.cors_origins == (
        "https://example.test",
        "https://admin.example.test",
    )
    assert settings.confidence_threshold == 0.65
    assert settings.model_confidence_thresholds == {
        "model1": 0.98,
        "model2": 0.65,
        "model3": 0.65,
    }
    assert settings.max_upload_bytes == 1234
    assert settings.max_concurrent_inference == 3
    assert settings.openrouter_api_key == "test-key"
    assert settings.openrouter_site_url == "https://smartpick.example.test"
    assert settings.groq_models == ("model-a", "model-b")
