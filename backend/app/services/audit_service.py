import logging
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog, User


logger = logging.getLogger(__name__)


def record_audit(
    db: Session,
    *,
    action: str,
    success: bool,
    actor: User | None = None,
    actor_user_id: int | None = None,
    actor_username: str | None = None,
    target_type: str | None = None,
    target_id: str | int | None = None,
    client_ip: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Append an audit event and fail loudly if durable recording fails."""
    safe_metadata = metadata or {}
    forbidden = {"password", "token", "csrf", "api_key", "smtp_password", "secret"}
    if any(any(word in key.lower() for word in forbidden) for key in safe_metadata):
        raise ValueError("Audit metadata contains a forbidden sensitive key")
    event = AuditLog(
        actor_user_id=actor.id if actor else actor_user_id,
        actor_username=actor.username if actor else actor_username,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        success=success,
        client_ip=client_ip,
        metadata_json=safe_metadata,
    )
    db.add(event)
    try:
        db.commit()
        db.refresh(event)
    except Exception:
        db.rollback()
        logger.exception("Audit event could not be persisted for action %s", action)
        raise
    return event
