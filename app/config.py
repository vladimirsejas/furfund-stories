import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings:
    def __init__(self) -> None:
        self.database_url = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'data' / 'furfund.db'}")
        self.secret_key = os.getenv("SECRET_KEY", "change-this-development-secret-key")
        self.cookie_secure = os.getenv("COOKIE_SECURE", "false").lower() == "true"
        self.bootstrap_email = os.getenv("BOOTSTRAP_EMAIL", "admin@example.org")
        self.bootstrap_password = os.getenv("BOOTSTRAP_PASSWORD", "ChangeMe123!")
        self.upload_dir = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "data" / "uploads")))
        self.max_upload_bytes = 5 * 1024 * 1024


settings = Settings()
