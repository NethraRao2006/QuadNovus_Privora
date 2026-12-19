import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SEED_APP = Path(os.environ.get("CONSENTTRACE_SEED_APP", ROOT / "seed_app")).resolve()
STATE_DB = Path(os.environ.get("CONSENTTRACE_STATE_DB", ROOT / "data" / "consenttrace.db")).resolve()
REPORTS_DIR = Path(os.environ.get("CONSENTTRACE_REPORTS_DIR", ROOT / "data" / "reports")).resolve()
STORAGE_MODE = os.environ.get("CONSENTTRACE_STORAGE", "sqlite_demo").lower()
DEMO_MODE = os.environ.get("CONSENTTRACE_DEMO_MODE", "true").lower() == "true"
SECRET_KEY = os.environ.get("CONSENTTRACE_SECRET_KEY", "local-demo-only-change-before-deploy")
FIREBASE_STORAGE_BUCKET = os.environ.get("FIREBASE_STORAGE_BUCKET", "")
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

