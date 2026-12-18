import pytest
import smtplib

from app.services.email_service import send_smtp_test
from app.services.settings_service import RuntimeConfig


def config(**overrides):
    values = dict(
        llm_provider="template", gemini_api_key="", gemini_model="",
        openai_api_key="", openai_base_url="", openai_model="",
        ollama_base_url="", ollama_model="", bedrock_region="", bedrock_model="",
        smtp_enabled=True, smtp_host="mail.example.test", smtp_port=587,
        smtp_username="mailer", smtp_password="test-password", smtp_use_tls=True,
        smtp_from_email="ews@example.test", smtp_from_name="EWS",
    )
    values.update(overrides)
    return RuntimeConfig(**values)


class FakeSMTP:
    def __init__(self, host, port, timeout):
        assert host == "mail.example.test"
        assert port == 587
        assert timeout == 15

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def ehlo(self):
        pass

    def starttls(self):
        pass

    def login(self, username, password):
        assert username == "mailer"
        assert password == "test-password"

    def send_message(self, message):
        assert message["To"] == "recipient@example.test"


def test_smtp_service_loads_deployment_config_and_sends_without_exposing_password(monkeypatch):
    monkeypatch.setattr("app.services.email_service.smtplib.SMTP", FakeSMTP)
    result = send_smtp_test(config(), "recipient@example.test")
    assert result == {"ok": True, "message": "SMTP test email sent successfully."}


def test_smtp_service_reports_missing_configuration_without_credentials():
    with pytest.raises(ValueError, match="SMTP is disabled"):
        send_smtp_test(config(smtp_enabled=False), "recipient@example.test")
    with pytest.raises(ValueError, match="SMTP host is not configured"):
        send_smtp_test(config(smtp_host=""), "recipient@example.test")


def test_smtp_service_redacts_provider_error(monkeypatch):
    class FailingSMTP(FakeSMTP):
        def login(self, username, password):
            raise smtplib.SMTPException("password=test-password authentication failed")

    monkeypatch.setattr("app.services.email_service.smtplib.SMTP", FailingSMTP)
    with pytest.raises(ValueError) as exc:
        send_smtp_test(config(), "recipient@example.test")
    assert "test-password" not in str(exc.value)
    assert "[redacted]" in str(exc.value)
