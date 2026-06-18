from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
MEMORY_DIR = PROJECT_ROOT / "memory"
PROFILE_PATH = MEMORY_DIR / "profile.json"
ASSETS_DIR = PROJECT_ROOT / "assets"
CHARACTER_DIR = ASSETS_DIR / "character"
IDLE_IMAGE_PATH = CHARACTER_DIR / "idle.png"
