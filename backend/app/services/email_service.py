"""Email Approval and Dispatch Workflow Service.

Supports:
1. Human-in-the-loop approval lifecycle: DRAFT -> APPROVED -> SENT (or FAILED / REJECTED)
2. Real SMTP delivery via smtplib when SMTP is enabled & configured
3. Safe Simulated Outbox delivery mode when SMTP is disabled (for demo & portfolio evaluation)
4. Full EmailDeliveryLog audit trail
"""

from datetime import datetime, timezone
from email.message import EmailMessage
import smtplib
import uuid
import re
from sqlalchemy.orm import Session

from app.models import EmailDeliveryLog, StakeholderReport, Student
from app.services.settings_service import RuntimeConfig


def _safe_smtp_error(exc: Exception) -> str:
    message = str(exc)
    message = re.sub(r'(?i)(password|pass|authorization|bearer|token|api[_ -]?key)[=: ]+[^,; ]+', r'\1=[redacted]', message)
    return message[:240] or 'SMTP delivery failed'


def send_smtp_test(cfg: RuntimeConfig, recipient_email: str) -> dict[str, str | bool]:
    if not cfg.smtp_enabled:
        raise ValueError('SMTP is disabled; enable Live SMTP Delivery first.')
    if not cfg.smtp_host.strip():
        raise ValueError('SMTP host is not configured.')
    msg = EmailMessage()
    msg['Subject'] = 'Early Warning System - SMTP Test'
    msg['From'] = f'{cfg.smtp_from_name} <{cfg.smtp_from_email}>'
    msg['To'] = recipient_email
    msg.set_content('This is a test email from the Student Early Warning System. No action is required.')
    try:
        with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=15) as server:
            server.ehlo()
            if cfg.smtp_use_tls:
                server.starttls()
                server.ehlo()
            if cfg.smtp_username.strip():
                server.login(cfg.smtp_username, cfg.smtp_password)
            server.send_message(msg)
    except (OSError, smtplib.SMTPException) as exc:
        raise ValueError(_safe_smtp_error(exc)) from exc
    return {'ok': True, 'message': 'SMTP test email sent successfully.'}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def approve_report(db: Session, report: StakeholderReport, approved_by: str) -> StakeholderReport:
    if report.status == "SENT":
        return report
    report.status = "APPROVED"
    report.approved_by = approved_by.strip() or "Academic Coordinator"
    report.approved_at = _utcnow()
    report.error_message = None
    db.commit()
    db.refresh(report)
    return report


def reject_report(db: Session, report: StakeholderReport, approved_by: str) -> StakeholderReport:
    if report.status == "SENT":
        raise ValueError("Cannot reject an already sent report")
    report.status = "REJECTED"
    report.approved_by = approved_by.strip() or "Academic Coordinator"
    report.approved_at = _utcnow()
    db.commit()
    db.refresh(report)
    return report


def send_report_email(
    db: Session,
    report: StakeholderReport,
    cfg: RuntimeConfig,
    auto_approve_if_draft: bool = False,
    approved_by: str = "Academic Coordinator",
) -> EmailDeliveryLog:
    if report.status == "REJECTED":
        raise ValueError("Rejected reports cannot be sent; edit or regenerate first.")
    if report.status == "DRAFT":
        if auto_approve_if_draft:
            approve_report(db, report, approved_by=approved_by)
        else:
            raise ValueError("Report must be APPROVED before sending.")

    student = db.query(Student).filter(Student.id == report.student_pk).first()
    student_id = student.student_id if student else f"PK-{report.student_pk}"
    message_id = f"<{uuid.uuid4().hex}@academy-ews.local>"

    if cfg.smtp_enabled and cfg.smtp_host.strip():
        delivery_mode = "smtp"
        try:
            msg = EmailMessage()
            msg["Subject"] = report.subject
            msg["From"] = f"{cfg.smtp_from_name} <{cfg.smtp_from_email}>"
            msg["To"] = f"{report.recipient_name} <{report.recipient_email}>"
            msg["Message-ID"] = message_id
            msg.set_content(report.body)

            if cfg.smtp_use_tls:
                with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=15) as server:
                    server.starttls()
                    if cfg.smtp_username.strip():
                        server.login(cfg.smtp_username, cfg.smtp_password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=15) as server:
                    if cfg.smtp_username.strip():
                        server.login(cfg.smtp_username, cfg.smtp_password)
                    server.send_message(msg)

            report.status = "SENT"
            report.sent_at = _utcnow()
            report.error_message = None
            delivery_status = "SENT"
            detail = f"Dispatched via SMTP server {cfg.smtp_host}:{cfg.smtp_port}"
        except Exception as exc:
            report.status = "FAILED"
            report.error_message = _safe_smtp_error(exc)
            delivery_status = "FAILED"
            detail = f"SMTP delivery failed: {report.error_message}"
    else:
        delivery_mode = "simulated_outbox"
        report.status = "SENT"
        report.sent_at = _utcnow()
        report.error_message = None
        delivery_status = "SENT"
        detail = (
            "Delivered to Simulated Institutional Outbox (SMTP is disabled in backend configuration; "
            "enable SMTP with deployment credentials for live external dispatch)."
        )

    log = EmailDeliveryLog(
        report_id=report.id,
        student_id=student_id,
        stakeholder_type=report.stakeholder_type,
        recipient_email=report.recipient_email,
        subject=report.subject,
        delivery_mode=delivery_mode,
        delivery_status=delivery_status,
        message_id=message_id,
        detail=detail,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    db.refresh(report)
    return log
