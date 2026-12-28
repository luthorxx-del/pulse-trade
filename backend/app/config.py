import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from the project root (pulse-trade/.env)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = PROJECT_ROOT / ".env"
load_dotenv(dotenv_path=ENV_PATH)


class Settings:
    """Application settings loaded from environment variables."""

    def __init__(self) -> None:
        self.ssid_demo: str = os.getenv("SSID_DEMO", "").strip()
        # Phases 1-5 are strictly Demo-only
        self.account_mode: str = "DEMO"
        self.host: str = os.getenv("HOST", "127.0.0.1")
        self.port: int = int(os.getenv("PORT", "8000"))
        self.telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        owner_raw = os.getenv("OWNER_TELEGRAM_ID", "").strip()
        self.owner_telegram_id: int | None = int(owner_raw) if owner_raw.isdigit() else None

    @property
    def has_demo_ssid(self) -> bool:
        return bool(self.ssid_demo)

    @property
    def has_telegram(self) -> bool:
        return bool(self.telegram_bot_token and self.owner_telegram_id)


settings = Settings()
