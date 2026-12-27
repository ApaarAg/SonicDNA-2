import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

_EXTERNAL_PROVIDER_ENV_VARS = (
    "SPOTIFY_CLIENT_ID",
    "SPOTIFY_CLIENT_SECRET",
    "SPOTIFY_REDIRECT_URI",
    "EMAIL_API_KEY",
    "RESEND_API_KEY",
    "SENDGRID_API_KEY",
    "SMTP_USERNAME",
    "SMTP_PASSWORD",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "GROQ_API_KEY",
)

_TEST_TMP_DIR: str | None = None


def pytest_configure(config):
    """Isolate DB and external provider env vars before any backend modules are imported."""
    global _TEST_TMP_DIR
    _TEST_TMP_DIR = tempfile.mkdtemp(prefix="sonicdna_pytest_")
    db_path = Path(_TEST_TMP_DIR) / "sonicdna_test.db"

    os.environ["DISABLE_EMAIL_SCHEDULER"] = "1"
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"

    live_gemini = os.environ.get("SONICDNA_RUN_LIVE_GEMINI") == "1"
    for var in _EXTERNAL_PROVIDER_ENV_VARS:
        if live_gemini and var == "GEMINI_API_KEY":
            continue
        os.environ.pop(var, None)

    import app_database

    # Clear again in case load_dotenv(override=False) populated any from a local .env file
    for var in _EXTERNAL_PROVIDER_ENV_VARS:
        if live_gemini and var == "GEMINI_API_KEY":
            continue
        os.environ.pop(var, None)

    app_database.migrate_database()


def pytest_unconfigure(config):
    """Dispose SQLAlchemy engine and remove temporary test database directory."""
    global _TEST_TMP_DIR
    try:
        import app_database

        app_database.engine.dispose()
    except Exception:
        pass
    if _TEST_TMP_DIR and os.path.exists(_TEST_TMP_DIR):
        shutil.rmtree(_TEST_TMP_DIR, ignore_errors=True)
        _TEST_TMP_DIR = None
