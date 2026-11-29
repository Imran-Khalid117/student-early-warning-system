from dataclasses import dataclass
from sqlalchemy.orm import Session

from app.config import settings
from app.models import SystemSetting
from app.schemas import SystemSettingsResponse, SystemSettingsUpdate

SECRET_KEYS = {"gemini_api_key", "openai_api_key", "smtp_password"}


@dataclass
class RuntimeConfig:
    llm_provider: str
    gemini_api_key: str
    gemini_model: str
    openai_api_key: str
    openai_base_url: str
    openai_model: str
    ollama_base_url: str
    ollama_model: str
    smtp_enabled: bool
    smtp_host: str
    smtp_port: int
    smtp_username: str
    smtp_password: str
    smtp_use_tls: bool
    smtp_from_email: str
    smtp_from_name: str


def _get_map(db: Session) -> dict[str, str]:
    rows = db.query(SystemSetting).all()
    return {row.key: row.value for row in rows}


def get_runtime_config(db: Session) -> RuntimeConfig:
    stored = _get_map(db)

    def val(key: str, default: str) -> str:
        return stored.get(key, default)

    def bool_val(key: str, default: bool) -> bool:
        raw = stored.get(key)
        if raw is None:
            return default
        return raw.lower() in {"1", "true", "yes", "on"}

    def int_val(key: str, default: int) -> int:
        raw = stored.get(key)
        if raw is None or not raw.strip():
            return default
        try:
            return int(raw)
        except ValueError:
            return default

    return RuntimeConfig(
        llm_provider=val("llm_provider", settings.llm_provider),
        gemini_api_key=val("gemini_api_key", settings.gemini_api_key),
        gemini_model=val("gemini_model", settings.gemini_model),
        openai_api_key=val("openai_api_key", settings.openai_api_key),
        openai_base_url=val("openai_base_url", settings.openai_base_url),
        openai_model=val("openai_model", settings.openai_model),
        ollama_base_url=val("ollama_base_url", settings.ollama_base_url),
        ollama_model=val("ollama_model", settings.ollama_model),
        smtp_enabled=bool_val("smtp_enabled", settings.smtp_enabled),
        smtp_host=val("smtp_host", settings.smtp_host),
        smtp_port=int_val("smtp_port", settings.smtp_port),
        smtp_username=val("smtp_username", settings.smtp_username),
        smtp_password=val("smtp_password", settings.smtp_password),
        smtp_use_tls=bool_val("smtp_use_tls", settings.smtp_use_tls),
        smtp_from_email=val("smtp_from_email", settings.smtp_from_email),
        smtp_from_name=val("smtp_from_name", settings.smtp_from_name),
    )


def get_public_settings(db: Session) -> SystemSettingsResponse:
    cfg = get_runtime_config(db)
    return SystemSettingsResponse(
        llm_provider=cfg.llm_provider,
        gemini_model=cfg.gemini_model,
        gemini_api_key_set=bool(cfg.gemini_api_key.strip()),
        openai_base_url=cfg.openai_base_url,
        openai_model=cfg.openai_model,
        openai_api_key_set=bool(cfg.openai_api_key.strip()),
        ollama_base_url=cfg.ollama_base_url,
        ollama_model=cfg.ollama_model,
        smtp_enabled=cfg.smtp_enabled,
        smtp_host=cfg.smtp_host,
        smtp_port=cfg.smtp_port,
        smtp_username=cfg.smtp_username,
        smtp_password_set=bool(cfg.smtp_password.strip()),
        smtp_use_tls=cfg.smtp_use_tls,
        smtp_from_email=cfg.smtp_from_email,
        smtp_from_name=cfg.smtp_from_name,
    )


def update_runtime_settings(db: Session, payload: SystemSettingsUpdate) -> SystemSettingsResponse:
    data = payload.model_dump(exclude_none=True)
    for key, value in data.items():
        # Do not erase existing secret if empty placeholder sent, unless explicitly cleared?
        # If user sends "" for a secret key, keep existing secret unless they supply a new one.
        if key in SECRET_KEYS and isinstance(value, str) and value == "":
            continue
        str_val = str(value).lower() if isinstance(value, bool) else str(value)
        row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
        if row:
            row.value = str_val
            row.is_secret = key in SECRET_KEYS
        else:
            db.add(SystemSetting(key=key, value=str_val, is_secret=key in SECRET_KEYS))
    db.commit()
    return get_public_settings(db)
