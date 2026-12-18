from datetime import datetime, timedelta, timezone
import hashlib
import secrets

from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.config import settings
from app.models import LoginAttempt, User, UserSession


password_hasher = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = password_hasher.hash(secrets.token_urlsafe(32))


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def normalize_username(username: str) -> str:
    return username.strip().lower()


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters")
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_hasher.verify(password, password_hash)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def username_fingerprint(username: str) -> str:
    return hashlib.sha256(normalize_username(username).encode("utf-8")).hexdigest()


def login_is_rate_limited(db: Session, username: str, client_ip: str) -> bool:
    window_start = utcnow() - timedelta(seconds=settings.login_rate_window_seconds)
    account_failures = (
        db.query(LoginAttempt)
        .filter(
            LoginAttempt.username_hash == username_fingerprint(username),
            LoginAttempt.success.is_(False),
            LoginAttempt.attempted_at >= window_start,
        )
        .count()
    )
    client_failures = (
        db.query(LoginAttempt)
        .filter(
            LoginAttempt.client_ip == client_ip,
            LoginAttempt.success.is_(False),
            LoginAttempt.attempted_at >= window_start,
        )
        .count()
    )
    return (
        account_failures >= settings.login_rate_max_account
        or client_failures >= settings.login_rate_max_client
    )


def record_login_attempt(db: Session, username: str, client_ip: str, success: bool) -> None:
    db.add(
        LoginAttempt(
            username_hash=username_fingerprint(username),
            client_ip=client_ip,
            success=success,
        )
    )
    db.commit()


def create_admin(db: Session, username: str, password: str) -> User:
    normalized = normalize_username(username)
    if len(normalized) < 3:
        raise ValueError("Username must contain at least 3 characters")
    existing = db.query(User).filter(User.username == normalized).first()
    if existing:
        raise ValueError(f"User '{normalized}' already exists")
    user = User(
        username=normalized,
        password_hash=hash_password(password),
        role="admin",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = db.query(User).filter(User.username == normalize_username(username)).first()
    # Perform a real Argon2 verification even for unknown users to reduce
    # username enumeration through obvious timing differences.
    password_hash = user.password_hash if user else DUMMY_PASSWORD_HASH
    password_valid = verify_password(password, password_hash)
    if not user or not user.is_active or not password_valid:
        return None
    return user


def create_session(db: Session, user: User) -> tuple[str, UserSession]:
    token = secrets.token_urlsafe(48)
    session = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(token),
        csrf_token=secrets.token_urlsafe(32),
        expires_at=utcnow() + timedelta(hours=settings.session_hours),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return token, session


def resolve_session(db: Session, token: str | None) -> UserSession | None:
    if not token:
        return None
    session = db.query(UserSession).filter(UserSession.token_hash == hash_session_token(token)).first()
    if not session or session.revoked_at is not None or not session.user.is_active:
        return None
    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= utcnow():
        session.revoked_at = utcnow()
        db.commit()
        return None
    session.last_seen_at = utcnow()
    db.commit()
    return session


def revoke_session(db: Session, session: UserSession) -> None:
    session.revoked_at = utcnow()
    db.commit()


def change_password(
    db: Session,
    user: User,
    current_password: str,
    new_password: str,
    confirm_password: str,
    current_session_id: int,
) -> int:
    if not verify_password(current_password, user.password_hash):
        raise ValueError("Current password is incorrect")
    if new_password != confirm_password:
        raise ValueError("New password and confirmation do not match")
    if verify_password(new_password, user.password_hash):
        raise ValueError("New password must be different from the current password")
    user.password_hash = hash_password(new_password)
    now = utcnow()
    revoked = (
        db.query(UserSession)
        .filter(
            UserSession.user_id == user.id,
            UserSession.id != current_session_id,
            UserSession.revoked_at.is_(None),
        )
        .update({UserSession.revoked_at: now}, synchronize_session=False)
    )
    db.commit()
    return revoked


def reset_admin_password(db: Session, username: str, new_password: str) -> tuple[User, int]:
    user = db.query(User).filter(User.username == normalize_username(username), User.role == "admin").first()
    if not user:
        raise ValueError("Administrator was not found")
    if verify_password(new_password, user.password_hash):
        raise ValueError("New password must be different from the current password")
    user.password_hash = hash_password(new_password)
    revoked = (
        db.query(UserSession)
        .filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .update({UserSession.revoked_at: utcnow()}, synchronize_session=False)
    )
    # A local password reset is also an explicit account-recovery action. Clear
    # only this account's failed login throttle so the new password can be used
    # immediately; failed attempts for other accounts/IPs remain protected.
    db.query(LoginAttempt).filter(
        LoginAttempt.username_hash == username_fingerprint(username),
        LoginAttempt.success.is_(False),
    ).delete(synchronize_session=False)
    db.commit()
    return user, revoked


def cleanup_sessions(db: Session, retention_days: int) -> int:
    cutoff = utcnow() - timedelta(days=max(0, retention_days))
    deleted = (
        db.query(UserSession)
        .filter(
            (UserSession.expires_at < cutoff)
            | ((UserSession.revoked_at.is_not(None)) & (UserSession.revoked_at < cutoff))
        )
        .delete(synchronize_session=False)
    )
    db.commit()
    return deleted
