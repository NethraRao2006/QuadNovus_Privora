import subprocess
import sys

from config import DEMO_MODE, ROOT, SEED_APP, STATE_DB, STORAGE_MODE


expected_seed = (ROOT / "seed_app").resolve()
expected_state = (ROOT / "data" / "consenttrace.db").resolve()
if not DEMO_MODE or STORAGE_MODE != "sqlite_demo":
    raise SystemExit("Demo reset is disabled unless sqlite_demo and demo mode are enabled.")
if SEED_APP != expected_seed or STATE_DB != expected_state:
    raise SystemExit("Demo reset only supports the workspace's bundled synthetic data.")

subprocess.run([sys.executable, str(SEED_APP / "seed.py")], check=True)
if STATE_DB.exists():
    STATE_DB.unlink()
print("Synthetic seed data and local ConsentTrace state have been reset.")
