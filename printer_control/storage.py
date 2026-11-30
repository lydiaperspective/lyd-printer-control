import json
from pathlib import Path
from .profiles import default_profiles

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
JOBS_DIR = DATA_DIR / "jobs"
PROFILES_FILE = DATA_DIR / "profiles.json"

def init_storage():
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not PROFILES_FILE.exists():
        PROFILES_FILE.write_text(json.dumps(default_profiles(), indent=2))

def load_profiles():
    init_storage()
    return json.loads(PROFILES_FILE.read_text())

def save_profiles(profiles):
    PROFILES_FILE.write_text(json.dumps(profiles, indent=2))
