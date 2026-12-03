import pytest

from app import scanning
from app.production import validate_production


@pytest.fixture
def production_env(monkeypatch):
    for key, value in {
        "APP_ENV": "production",
        "APP_ORIGINS": "https://aureon.example.com",
        "COOKIE_SECURE": "true",
        "DOCUMENT_STORAGE": "mysql",
        "CLAMAV_HOST": "scanner.internal",
        "AI_PROVIDER": "groq",
        "GROQ_API_KEY": "unit-test-value",
        "REDIS_URL": "redis://queue.internal:6379",
    }.items():
        monkeypatch.setenv(key, value)


def test_production_configuration(production_env):
    validate_production()


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("CLAMAV_HOST", ""),
        ("DOCUMENT_STORAGE", "filesystem"),
        ("COOKIE_SECURE", "false"),
        ("APP_ORIGINS", "*"),
        ("APP_ORIGINS", "http://aureon.example.com"),
        ("TASK_MODE", "inline"),
        ("GROQ_API_KEY", ""),
    ],
)
def test_production_fails_closed(production_env, monkeypatch, key, value):
    monkeypatch.setenv(key, value)
    with pytest.raises(RuntimeError):
        validate_production()


@pytest.mark.parametrize(
    ("reply", "error"),
    [
        (b"stream: synthetic FOUND", scanning.UnsafeUpload),
        (b"stream: size limit ERROR", scanning.ScannerUnavailable),
        (b"", scanning.ScannerUnavailable),
    ],
)
def test_scanner_verdicts_fail_closed(monkeypatch, reply, error):
    monkeypatch.setattr(scanning, "scanner_exchange", lambda *_: reply)
    with pytest.raises(error):
        scanning.scan(b"synthetic content")


def test_scanner_accepts_only_clean_verdict(monkeypatch):
    monkeypatch.setattr(scanning, "scanner_exchange", lambda *_: b"stream: OK")
    scanning.scan(b"synthetic content")
