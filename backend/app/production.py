import os
from urllib.parse import urlsplit


def production():
    return os.getenv("APP_ENV", "development") in {"production", "portfolio"}


def portfolio():
    environment = os.getenv("APP_ENV", "development")
    return environment == "portfolio" or (
        environment == "development" and os.getenv("JOB_BACKEND") == "database"
    )


def allowed_origins():
    return {
        value.strip()
        for value in os.getenv("APP_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        if value.strip()
    }


def validate_production():
    if not production():
        return
    origins = allowed_origins()
    if not origins or any(
        urlsplit(origin).scheme != "https"
        or not urlsplit(origin).hostname
        or urlsplit(origin).path
        or urlsplit(origin).query
        or urlsplit(origin).fragment
        or urlsplit(origin).username
        or "*" in origin
        for origin in origins
    ):
        raise RuntimeError("Production APP_ORIGINS must contain exact HTTPS origins")
    if os.getenv("COOKIE_SECURE") != "true":
        raise RuntimeError("Production requires COOKIE_SECURE=true")
    if os.getenv("DOCUMENT_STORAGE") != "mysql":
        raise RuntimeError("Hosted environments require MySQL document storage")
    if portfolio():
        if os.getenv("TIDB_TLS") != "true" or os.getenv("EMBEDDING_MODE") != "lexical":
            raise RuntimeError("Hosted portfolio requires verified database TLS and lexical embeddings")
        if os.getenv("PUBLIC_REGISTRATION") == "true" or len(os.getenv("PORTFOLIO_SIGNUP_CODE", "")) < 24:
            raise RuntimeError("Hosted portfolio requires an enrollment code and closed public registration")
    elif not os.getenv("CLAMAV_HOST"):
        raise RuntimeError("Production requires MySQL document storage and a private ClamAV scanner")
    if os.getenv("TASK_MODE") == "inline":
        raise RuntimeError("Production requires an external Celery worker")
    provider = os.getenv("AI_PROVIDER")
    if provider not in {"groq", "openai", "demo"}:
        raise RuntimeError("Production requires explicit AI_PROVIDER selection")
    if provider in {"groq", "openai"} and not os.getenv(provider.upper() + "_API_KEY"):
        raise RuntimeError("Production live AI requires provider credentials")
    if not portfolio() and not os.getenv("REDIS_URL"):
        raise RuntimeError("Production requires a private Redis connection")
