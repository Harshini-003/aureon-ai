"""Wait for a healthy database before the single portfolio migration/start sequence."""

import os
import subprocess
import time

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from .db import engine
from .production import portfolio, validate_production


def main():
    validate_production()
    if not portfolio():
        raise SystemExit("Select the portfolio profile before starting its web process.")
    for attempt in range(5):
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            break
        except OperationalError:
            if attempt == 4:
                raise SystemExit("Database did not become ready for migrations.") from None
            time.sleep(2**attempt)
    engine.dispose()
    subprocess.run(["alembic", "upgrade", "head"], check=True)
    port = os.getenv("PORT", "8000")
    os.execvp(
        "uvicorn",
        [
            "uvicorn",
            "app.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            port,
            "--workers",
            "1",
            "--limit-concurrency",
            "24",
            "--no-proxy-headers",
        ],
    )


if __name__ == "__main__":
    main()
