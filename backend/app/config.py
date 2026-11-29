from pathlib import Path
import sys
from pydantic_settings import BaseSettings, SettingsConfigDict


def get_app_data_dir() -> Path:
    """Persistent writable directory for ews.db and .env (next to EXE when frozen)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_bundle_root_dir() -> Path:
    """Bundled read-only resource root (PyInstaller _MEIPASS when frozen, project root otherwise)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent.parent


BASE_DIR = get_app_data_dir()
BUNDLE_ROOT = get_bundle_root_dir()


class Settings(BaseSettings):
    app_name: str = "Explainable GenAI Student Early Warning System"
    developer: str = "Tahir Mehmood"
    database_url: str = f"sqlite:///{(BASE_DIR / 'ews.db').as_posix()}"

    # LLM defaults (override via environment variables or UI Settings)
    llm_provider: str = "template"  # template | gemini | openai | ollama
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"

    # SMTP defaults (override via environment variables or UI Settings)
    smtp_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    smtp_from_email: str = "ews-alerts@academy.edu"
    smtp_from_name: str = "Academy Early Warning System"

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
