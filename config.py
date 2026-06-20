from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
MEMORY_DIR = PROJECT_ROOT / "memory"
PROFILE_PATH = MEMORY_DIR / "profile.json"
UI_PREFERENCES_PATH = MEMORY_DIR / "ui_preferences.json"
CHAT_HISTORY_PATH = MEMORY_DIR / "chat_history.json"
ASSETS_DIR = PROJECT_ROOT / "assets"
CHARACTER_DIR = ASSETS_DIR / "character"
IDLE_IMAGE_PATH = CHARACTER_DIR / "idle.png"
PET_ASSET_DIR = CHARACTER_DIR / "pet"
PET_MANIFEST_PATH = PET_ASSET_DIR / "manifest.json"
