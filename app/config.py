import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings:
    def __init__(self) -> None:
        site_name = os.getenv("SITE_NAME", "FurFund Stories").strip()
        self.site_name = site_name if 0 < len(site_name) <= 60 else "FurFund Stories"
        self.site_tagline = os.getenv("SITE_TAGLINE", "").strip()[:120]
        requested_theme = os.getenv("THEME", "default").strip().lower() or "default"
        self.themes = {"default", "ocean", "plum", "petroleum", "indigo"}
        self.theme = requested_theme if requested_theme in self.themes else "default"
        if requested_theme not in self.themes:
            import logging
            logging.getLogger(__name__).warning("Unknown THEME %r; using default.", requested_theme)
        database_url = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'data' / 'furfund.db'}").strip()
        # Hosting panels hand out "postgres://..." or "postgresql://..."; SQLAlchemy needs the driver named.
        for prefix in ("postgres://", "postgresql://"):
            if database_url.startswith(prefix):
                database_url = "postgresql+psycopg://" + database_url[len(prefix):]
        self.database_url = database_url

        # Never start with a predictable signing key. Generate one and provide it
        # through the deployment environment before starting the application.
        self.secret_key = os.getenv("SECRET_KEY", "").strip()
        if len(self.secret_key) < 32 or self.secret_key.lower() in {
            "change-this-development-secret-key",
            "replace-with-a-long-random-secret",
        }:
            raise RuntimeError(
                "SECRET_KEY ausente ou insegura. Defina uma chave aleatória "
                "com pelo menos 32 caracteres no ambiente."
            )

        site_url = os.getenv("SITE_URL", "").strip().rstrip("/")
        self.site_url = site_url if site_url.startswith(("http://", "https://")) else ""
        # Optional address for the "Suggestions" link in the footer; set it in the hosting panel, never in the code.
        self.contact_email = os.getenv("CONTACT_EMAIL", "").strip()
        self.cookie_secure = os.getenv("COOKIE_SECURE", "false").lower() == "true"

        # Bootstrap is deliberately opt-in. No demo administrator is created
        # unless both credentials are explicitly configured.
        self.bootstrap_email = os.getenv("BOOTSTRAP_EMAIL", "").strip().lower()
        self.bootstrap_password = os.getenv("BOOTSTRAP_PASSWORD", "")

        self.upload_dir = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "data" / "uploads")))
        self.max_upload_bytes = 5 * 1024 * 1024
        self.operator_emails = {
            value.strip().lower() for value in os.getenv("OPERATOR_EMAILS", "").split(",") if value.strip()
        }
        self.auto_approve = os.getenv("AUTO_APPROVE", "false").strip().lower() == "true"
        self.require_story_photo = os.getenv("REQUIRE_STORY_PHOTO", "true").strip().lower() == "true"
        self.demo_mode = os.getenv("DEMO_MODE", "false").strip().lower() == "true"
        self.demo_seed = os.getenv("DEMO_SEED", "false").strip().lower() == "true"
        try:
            self.trusted_proxy_hops = max(0, min(10, int(os.getenv("TRUSTED_PROXY_HOPS", "0"))))
        except ValueError:
            self.trusted_proxy_hops = 0
        try:
            self.report_threshold = max(2, int(os.getenv("REPORT_THRESHOLD", "3")))
        except ValueError:
            self.report_threshold = 3


settings = Settings()
