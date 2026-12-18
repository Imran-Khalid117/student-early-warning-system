import argparse
import getpass
import os

from app.database import SessionLocal, init_db
from app.config import settings
from app.models import SystemSetting
from app.services.audit_service import record_audit
from app.services.auth_service import cleanup_sessions, create_admin, reset_admin_password
from app.services.email_service import send_smtp_test
from app.services.settings_service import get_runtime_config
from app.services.settings_service import ENCRYPTED_PREFIX, SECRET_KEYS, encrypt_secret


def bootstrap_admin(args: argparse.Namespace) -> int:
    init_db()
    username = args.username or os.getenv("EWS_ADMIN_USERNAME") or input("Administrator username: ").strip()
    password = os.getenv("EWS_ADMIN_PASSWORD") or getpass.getpass("Administrator password: ")
    confirmation = password if os.getenv("EWS_ADMIN_PASSWORD") else getpass.getpass("Confirm password: ")
    if password != confirmation:
        print("Passwords do not match.")
        return 1
    with SessionLocal() as db:
        try:
            user = create_admin(db, username, password)
        except ValueError as exc:
            print(f"Administrator was not created: {exc}")
            return 1
    print(f"Administrator '{user.username}' created successfully. No password was displayed or logged.")
    return 0


def reset_password(args: argparse.Namespace) -> int:
    init_db()
    username = args.username or input("Administrator username: ").strip()
    password = os.getenv("EWS_ADMIN_NEW_PASSWORD") or getpass.getpass("New administrator password: ")
    confirmation = password if os.getenv("EWS_ADMIN_NEW_PASSWORD") else getpass.getpass("Confirm password: ")
    if password != confirmation:
        print("Passwords do not match.")
        return 1
    with SessionLocal() as db:
        try:
            user, revoked = reset_admin_password(db, username, password)
            record_audit(
                db,
                action="auth.password_reset",
                success=True,
                actor_username="local-operator",
                target_type="user",
                target_id=user.id,
                metadata={"revoked_sessions": revoked, "source": "local_cli"},
            )
            reset_username = user.username
        except ValueError as exc:
            print(f"Password was not reset: {exc}")
            return 1
    print(f"Password reset completed for '{reset_username}'; {revoked} session(s) revoked.")
    return 0


def cleanup_session_rows(args: argparse.Namespace) -> int:
    init_db()
    retention_days = args.retention_days
    with SessionLocal() as db:
        deleted = cleanup_sessions(db, retention_days)
        record_audit(
            db,
            action="auth.sessions_cleanup",
            success=True,
            actor_username="local-operator",
            target_type="session",
            metadata={"deleted_count": deleted, "retention_days": retention_days, "source": "local_cli"},
        )
    print(f"Removed {deleted} expired/revoked session(s); active sessions were preserved.")
    return 0


def send_test_email(args: argparse.Namespace) -> int:
    """Exercise the production email service without exposing an HTTP test endpoint."""
    recipient = args.recipient.strip()
    if not recipient:
        print("Email test was not sent: recipient is required.")
        return 1
    try:
        result = send_smtp_test(get_runtime_config(), recipient)
    except ValueError as exc:
        print(f"Email test failed: {exc}")
        return 1
    print(result["message"])
    return 0


def migrate_secrets(args: argparse.Namespace) -> int:
    init_db()
    if not args.backup_verified:
        print("Refusing migration: create and verify a database backup, then pass --backup-verified.")
        return 1
    if not settings.settings_encryption_key:
        print("Refusing migration: SETTINGS_ENCRYPTION_KEY is not configured.")
        return 1
    with SessionLocal() as db:
        rows = db.query(SystemSetting).filter(SystemSetting.key.in_(SECRET_KEYS)).all()
        migrated = 0
        for row in rows:
            if row.value and not row.value.startswith(ENCRYPTED_PREFIX):
                row.value = encrypt_secret(row.value)
                row.is_secret = True
                migrated += 1
        db.commit()
        record_audit(
            db,
            action="settings.secrets_migrated",
            success=True,
            actor_username="local-operator",
            target_type="system_setting",
            metadata={"migrated_count": migrated, "source": "local_cli"},
        )
    print(f"Encrypted {migrated} legacy secret setting(s). No secret values were displayed.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Student Early Warning System administration")
    subparsers = parser.add_subparsers(dest="command", required=True)
    create_parser = subparsers.add_parser("create-admin", help="Create the initial administrator")
    create_parser.add_argument("--username", help="Administrator username (password is always prompted or read from EWS_ADMIN_PASSWORD)")
    create_parser.set_defaults(handler=bootstrap_admin)
    reset_parser = subparsers.add_parser("reset-admin-password", help="Reset an administrator password locally")
    reset_parser.add_argument("--username", help="Existing administrator username")
    reset_parser.set_defaults(handler=reset_password)
    cleanup_parser = subparsers.add_parser("cleanup-sessions", help="Delete old expired and revoked sessions")
    cleanup_parser.add_argument("--retention-days", type=int, default=settings.session_retention_days)
    cleanup_parser.set_defaults(handler=cleanup_session_rows)
    email_parser = subparsers.add_parser("send-test-email", help="Send one test email using backend environment SMTP configuration")
    email_parser.add_argument("recipient", help="Recipient address for this explicitly requested test")
    email_parser.set_defaults(handler=send_test_email)
    secrets_parser = subparsers.add_parser("migrate-secrets", help="Encrypt legacy plaintext database secrets")
    secrets_parser.add_argument("--backup-verified", action="store_true")
    secrets_parser.set_defaults(handler=migrate_secrets)
    args = parser.parse_args()
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
