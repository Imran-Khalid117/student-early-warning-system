from dataclasses import dataclass
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from app.config import settings
from app.models import SystemSetting
from app.schemas import SystemSettingsResponse, SystemSettingsUpdate

SECRET_KEYS = {"gemini_api_key", "openai_api_key", "smtp_password"}
ENCRYPTED_PREFIX = "enc:v1:"


def _fernet() -> Fernet:
    if not settings.settings_encryption_key.strip():
        raise ValueError(
            "SETTINGS_ENCRYPTION_KEY is required before secrets can be saved in the database"
        )
    try:
        return Fernet(settings.settings_encryption_key.encode("utf-8"))
    except ValueError as exc:
        raise ValueError("SETTINGS_ENCRYPTION_KEY is not a valid Fernet key") from exc


def _decrypt_secret(value: str) -> str:
    if not value.startswith(ENCRYPTED_PREFIX):
        return value  # Legacy plaintext is preserved until an explicit migration.
    try:
        return _fernet().decrypt(value[len(ENCRYPTED_PREFIX):].encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("A stored setting could not be decrypted with SETTINGS_ENCRYPTION_KEY") from exc


def encrypt_secret(value: str) -> str:
    return ENCRYPTED_PREFIX + _fernet().encrypt(value.encode("utf-8")).decode("utf-8")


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
    bedrock_region: str
    bedrock_model: str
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


def get_runtime_config(db: Session | None = None) -> RuntimeConfig:
    """Load AI and email configuration from deployment environment only."""
    return RuntimeConfig(
        llm_provider=settings.llm_provider, gemini_api_key=settings.gemini_api_key,
        gemini_model=settings.gemini_model, openai_api_key=settings.openai_api_key,
        openai_base_url=settings.openai_base_url, openai_model=settings.openai_model,
        ollama_base_url=settings.ollama_base_url, ollama_model=settings.ollama_model,
        bedrock_region=settings.bedrock_region, bedrock_model=settings.bedrock_model,
        smtp_enabled=settings.smtp_enabled, smtp_host=settings.smtp_host,
        smtp_port=settings.smtp_port, smtp_username=settings.smtp_username,
        smtp_password=settings.smtp_password, smtp_use_tls=settings.smtp_use_tls,
        smtp_from_email=settings.smtp_from_email, smtp_from_name=settings.smtp_from_name,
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
        bedrock_region=cfg.bedrock_region,
        bedrock_model=cfg.bedrock_model,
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
        if key in SECRET_KEYS:
            str_val = encrypt_secret(str_val)
        row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
        if row:
            row.value = str_val
            row.is_secret = key in SECRET_KEYS
        else:
            db.add(SystemSetting(key=key, value=str_val, is_secret=key in SECRET_KEYS))
    db.commit()
    return get_public_settings(db)
