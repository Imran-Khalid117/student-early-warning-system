import io
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest
from sync_client import TestClient
from sqlalchemy.orm import Session

# Ensure backend app is importable
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

# Use an isolated temporary SQLite DB before importing app. Tests never mutate
# the real backend/ews.db database.
TEST_DB = Path(tempfile.gettempdir()) / f"ews_test_{os.getpid()}.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"

from app.database import Base, engine  # noqa: E402
from app.models import (  # noqa: E402
    AssessmentSnapshot,
    AuditLog,
    EmailDeliveryLog,
    LoginAttempt,
    StakeholderReport,
    Student,
    SystemSetting,
    UserSession,
    User,
    AcademicSession, Course, ClassSection,
)
from app.main import app  # noqa: E402
from app.services.auth_service import cleanup_sessions, create_admin, create_session  # noqa: E402
from app.services.risk_engine import (  # noqa: E402
    build_xai_explanation,
    classify_risk,
    compute_raw_percentages,
)
from app.config import settings  # noqa: E402
from app.services.settings_service import get_runtime_config  # noqa: E402

assert Path(settings.database_url.replace('sqlite:///', '')).resolve() != (BACKEND_DIR / 'ews.db').resolve(), (
    'Refusing tests against backend/ews.db; configure an isolated temporary DATABASE_URL'
)


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with Session(engine) as session:
        create_admin(session, "testadmin", "CorrectHorseBatteryStaple!")
    yield
    Base.metadata.drop_all(bind=engine)


def login_admin(client: TestClient) -> dict:
    response = client.post(
        "/api/auth/login",
        json={"username": "testadmin", "password": "CorrectHorseBatteryStaple!"},
    )
    assert response.status_code == 200
    auth = response.json()
    client.headers["X-CSRF-Token"] = auth["csrf_token"]
    return auth


def test_deterministic_risk_edge_cases():
    # Exact threshold boundary: 75% attendance & 50% marks -> Low Risk
    assert classify_risk(75.0, 50.0) == "Low Risk"
    assert classify_risk(85.0, 72.0) == "Low Risk"

    # Exactly one violated -> High Risk
    assert classify_risk(74.99, 50.0) == "High Risk"
    assert classify_risk(75.0, 49.99) == "High Risk"
    assert classify_risk(60.0, 80.0) == "High Risk"
    assert classify_risk(90.0, 35.0) == "High Risk"

    # Both violated -> Critical Risk
    assert classify_risk(74.99, 49.99) == "Critical Risk"
    assert classify_risk(58.0, 42.0) == "Critical Risk"


def test_raw_percentage_computation_and_validation():
    metrics = compute_raw_percentages(50, 29, 100, 42)
    assert metrics.attendance_percentage == 58.0
    assert metrics.marks_percentage == 42.0

    # Division by zero / invalid bounds
    with pytest.raises(ValueError):
        compute_raw_percentages(0, 0, 100, 50)
    with pytest.raises(ValueError):
        compute_raw_percentages(40, 41, 100, 50)
    with pytest.raises(ValueError):
        compute_raw_percentages(40, 30, 0, 0)
    with pytest.raises(ValueError):
        compute_raw_percentages(40, 30, 100, 105)


def test_xai_explanation_structure():
    xai = build_xai_explanation(
        student_id="STU-001",
        full_name="Ahmed Khan",
        attendance_pct=58.0,
        marks_pct=42.0,
        classes_attended=29,
        total_classes_held=50,
        obtained_marks=42,
        total_marks=100,
    )
    assert xai.risk_category == "Critical Risk"
    assert xai.attendance_deficit == 17.0
    assert xai.marks_deficit == 8.0
    assert len(xai.violated_criteria) == 2
    assert xai.supplementary_risk_score == 51.6
    assert "No ML/SHAP" in xai.method
    assert len(xai.rule_trace) == 3
    assert len(xai.feature_contributions) == 2


def test_full_api_workflow_sample_reports_approval_and_send():
    with TestClient(app) as client:
        login_admin(client)
        # 1. Load 36-student sample dataset
        res = client.post("/api/students/load-sample")
        assert res.status_code == 200
        assert res.json()["total"] == 36

        # 2. Dashboard KPIs & charts
        dash = client.get("/api/dashboard")
        assert dash.status_code == 200
        djson = dash.json()
        assert djson["kpis"]["total_students"] == 36
        assert djson["kpis"]["critical_risk_students"] == 7
        assert djson["kpis"]["high_risk_students"] == 12
        assert djson["kpis"]["low_risk_students"] == 17
        assert len(djson["risk_trend"]) >= 4

        # 3. Filter students & verify boundary student Nadia Hussain (75%, 50% -> Low Risk)
        lst = client.get("/api/students?search=Nadia")
        assert lst.status_code == 200
        nadia = lst.json()["items"][0]
        assert nadia["attendance_percentage"] == 75.0
        assert nadia["marks_percentage"] == 50.0
        assert nadia["risk_category"] == "Low Risk"

        # 4. Inspect Critical Risk student Ahmed Khan + generate 3 stakeholder drafts
        ahmed_list = client.get("/api/students?search=Ahmed%20Khan").json()["items"]
        ahmed_pk = ahmed_list[0]["id"]

        gen = client.post(f"/api/students/{ahmed_pk}/generate-reports")
        assert gen.status_code == 200
        reports = gen.json()
        assert len(reports) == 3
        types = {r["stakeholder_type"] for r in reports}
        assert types == {"instructor", "hod", "parent"}
        for r in reports:
            assert r["status"] == "DRAFT"
            assert r["provider_used"] == "template_fallback"
            assert "Ahmed" in r["body"]

        # 5. Edit, Approve, and Send email (Simulated Outbox)
        inst_rep = next(r for r in reports if r["stakeholder_type"] == "instructor")
        upd = client.put(
            f"/api/reports/{inst_rep['id']}",
            json={"subject": "Updated Alert: Ahmed Khan"},
        )
        assert upd.status_code == 200
        assert upd.json()["subject"] == "Updated Alert: Ahmed Khan"

        appr = client.post(f"/api/reports/{inst_rep['id']}/approve")
        assert appr.status_code == 200
        assert appr.json()["status"] == "APPROVED"

        snd = client.post(f"/api/reports/{inst_rep['id']}/send")
        assert snd.status_code == 200
        assert snd.json()["report"]["status"] == "SENT"
        assert snd.json()["delivery_log"]["delivery_mode"] == "simulated_outbox"

        # 6. Test CSV / Excel export
        csv_resp = client.get("/api/students/export/csv?risk_category=Critical%20Risk")
        assert csv_resp.status_code == 200
        assert "Ahmed Khan" in csv_resp.text

        xlsx_resp = client.get("/api/students/export/xlsx?risk_category=Critical%20Risk")
        assert xlsx_resp.status_code == 200
        assert len(xlsx_resp.content) > 1000


def test_csv_import_ignores_inaccurate_percentage_and_computes_from_raw():
    df = pd.DataFrame(
        [
            {
                "student_id": "IMP-101",
                "full_name": "Test Imported Student",
                "student_email": "imp101@academy-demo.edu",
                "parent_name": "Guardian One",
                "parent_email": "g1@family-demo.example",
                "department": "Computer Science",
                "program_class": "BSCS-A",
                "semester": "Semester 3",
                "course": "CS-301",
                "instructor_name": "Dr. Malik",
                "instructor_email": "malik@academy-demo.edu",
                "hod_name": "Prof. Qureshi",
                "hod_email": "hod@academy-demo.edu",
                "total_classes_held": 40,
                "classes_attended": 20,  # True 50.0%
                "attendance_percentage": 95.0,  # Inaccurate value in sheet -> must be ignored!
                "total_marks": 100,
                "obtained_marks": 40,  # True 40.0%
                "marks_percentage": 90.0,  # Inaccurate value in sheet -> must be ignored!
                "last_assessment_date": "2026-11-25",
            }
        ]
    )
    buf = io.BytesIO()
    df.to_csv(buf, index=False)

    with TestClient(app) as client:
        login_admin(client)
        resp = client.post(
            "/api/students/import",
            files={"file": ("students.csv", buf.getvalue(), "text/csv")},
        )
        assert resp.status_code == 200
        assert resp.json()["created_count"] == 1

        st = client.get("/api/students?search=IMP-101").json()["items"][0]
        assert st["attendance_percentage"] == 50.0
        assert st["marks_percentage"] == 40.0
        assert st["risk_category"] == "Critical Risk"


def test_clear_all_students_removes_dependents_and_dashboard_history():
    with TestClient(app) as client:
        login_admin(client)
        loaded = client.post("/api/students/load-sample")
        assert loaded.status_code == 200

        generated = client.post("/api/reports/generate-flagged")
        assert generated.status_code == 200

        before = client.get("/api/dashboard").json()
        assert before["kpis"]["total_students"] == 36
        assert before["risk_trend"]

        cleared = client.delete("/api/students")
        assert cleared.status_code == 200

        after = client.get("/api/dashboard").json()
        assert after["kpis"]["total_students"] == 0
        assert after["risk_trend"] == []

        with engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
            assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []

        with Session(engine) as session:
            assert session.query(Student).count() == 0
            assert session.query(AssessmentSnapshot).count() == 0
            assert session.query(StakeholderReport).count() == 0
            assert session.query(EmailDeliveryLog).count() == 0


def test_authentication_login_current_user_and_logout():
    with TestClient(app) as client:
        assert client.get("/api/dashboard").status_code == 401
        assert client.post(
            "/api/auth/login", json={"username": "testadmin", "password": "wrong-password"}
        ).status_code == 401

        auth = login_admin(client)
        assert auth["username"] == "testadmin"
        assert auth["role"] == "admin"
        assert client.get("/api/auth/me").status_code == 200
        assert client.get("/api/dashboard").status_code == 200

        logout = client.post("/api/auth/logout")
        assert logout.status_code == 200
        assert client.get("/api/auth/me").status_code == 401


def test_csrf_and_session_expiration_block_admin_actions():
    with TestClient(app) as client:
        login_admin(client)
        valid_csrf = client.headers.pop("X-CSRF-Token")
        assert client.delete("/api/students").status_code == 403
        client.headers["X-CSRF-Token"] = valid_csrf

        with Session(engine) as session:
            auth_session = session.query(UserSession).first()
            auth_session.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
            session.commit()

        assert client.get("/api/dashboard").status_code == 401
        assert client.delete("/api/students").status_code == 401


def test_runtime_ai_and_email_configuration_is_environment_authoritative(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "openai_api_key", "environment-test-key")
    monkeypatch.setattr(settings, "openai_model", "test-model")
    monkeypatch.setattr(settings, "smtp_enabled", True)
    monkeypatch.setattr(settings, "smtp_host", "mail.example.test")
    monkeypatch.setattr(settings, "smtp_username", "mailer")
    monkeypatch.setattr(settings, "smtp_password", "environment-mail-password")

    with Session(engine) as session:
        session.add(SystemSetting(key="openai_api_key", value="legacy-database-key", is_secret=True))
        session.add(SystemSetting(key="smtp_password", value="legacy-database-password", is_secret=True))
        session.commit()
        cfg = get_runtime_config(session)

    assert cfg.openai_api_key == "environment-test-key"
    assert cfg.smtp_password == "environment-mail-password"
    assert cfg.llm_provider == "openai"
    assert cfg.smtp_host == "mail.example.test"


def test_removed_settings_api_is_unavailable():
    with TestClient(app) as client:
        login_admin(client)
        assert client.get("/api/settings").status_code == 404
        assert client.post("/api/settings/test-llm").status_code in {404, 405}
        assert client.post("/api/settings/test-smtp", json={"recipient_email": "test@example.com"}).status_code in {404, 405}


def test_login_rate_limit_and_window_recovery():
    original = (
        settings.login_rate_max_account,
        settings.login_rate_max_client,
        settings.login_rate_window_seconds,
    )
    settings.login_rate_max_account = 2
    settings.login_rate_max_client = 10
    settings.login_rate_window_seconds = 60
    try:
        with TestClient(app) as client:
            for _ in range(2):
                response = client.post(
                    "/api/auth/login",
                    json={"username": "testadmin", "password": "incorrect-password"},
                )
                assert response.status_code == 401
            limited = client.post(
                "/api/auth/login",
                json={"username": "testadmin", "password": "CorrectHorseBatteryStaple!"},
            )
            assert limited.status_code == 429
            assert "try again later" in limited.json()["detail"]

            with Session(engine) as session:
                session.query(LoginAttempt).update(
                    {LoginAttempt.attempted_at: datetime.now(timezone.utc) - timedelta(minutes=2)}
                )
                session.commit()

            recovered = client.post(
                "/api/auth/login",
                json={"username": "testadmin", "password": "CorrectHorseBatteryStaple!"},
            )
            assert recovered.status_code == 200

            with Session(engine) as session:
                session.query(LoginAttempt).delete()
                session.commit()
            settings.login_rate_max_account = 10
            settings.login_rate_max_client = 2
            for username in ["unknown-one", "unknown-two"]:
                assert client.post(
                    "/api/auth/login", json={"username": username, "password": "incorrect-password"}
                ).status_code == 401
            assert client.post(
                "/api/auth/login",
                json={"username": "another-account", "password": "incorrect-password"},
            ).status_code == 429
    finally:
        (
            settings.login_rate_max_account,
            settings.login_rate_max_client,
            settings.login_rate_window_seconds,
        ) = original


def test_password_change_validation_and_other_session_invalidation():
    with TestClient(app) as first, TestClient(app) as second:
        login_admin(first)
        login_admin(second)

        wrong = first.post(
            "/api/auth/change-password",
            json={
                "current_password": "wrong-password",
                "new_password": "A-New-Strong-Password-22!",
                "confirm_password": "A-New-Strong-Password-22!",
            },
        )
        assert wrong.status_code == 400

        reused = first.post(
            "/api/auth/change-password",
            json={
                "current_password": "CorrectHorseBatteryStaple!",
                "new_password": "CorrectHorseBatteryStaple!",
                "confirm_password": "CorrectHorseBatteryStaple!",
            },
        )
        assert reused.status_code == 400

        changed = first.post(
            "/api/auth/change-password",
            json={
                "current_password": "CorrectHorseBatteryStaple!",
                "new_password": "A-New-Strong-Password-22!",
                "confirm_password": "A-New-Strong-Password-22!",
            },
        )
        assert changed.status_code == 200
        assert changed.json()["revoked_sessions"] == 1
        assert first.get("/api/dashboard").status_code == 200
        assert second.get("/api/dashboard").status_code == 401

        old_login = second.post(
            "/api/auth/login",
            json={"username": "testadmin", "password": "CorrectHorseBatteryStaple!"},
        )
        assert old_login.status_code == 401
        new_login = second.post(
            "/api/auth/login",
            json={"username": "testadmin", "password": "A-New-Strong-Password-22!"},
        )
        assert new_login.status_code == 200


def test_session_listing_and_targeted_revocation():
    with TestClient(app) as first, TestClient(app) as second:
        first_auth = login_admin(first)
        login_admin(second)
        sessions = first.get("/api/auth/sessions")
        assert sessions.status_code == 200
        assert len(sessions.json()) == 2
        current = next(item for item in sessions.json() if item["current"])
        other = next(item for item in sessions.json() if not item["current"])

        assert first.delete(f"/api/auth/sessions/{current['id']}").status_code == 400
        assert first.delete(f"/api/auth/sessions/{other['id']}").status_code == 200
        assert second.get("/api/dashboard").status_code == 401
        assert first.get("/api/dashboard").status_code == 200
        assert first_auth["csrf_token"]


def test_audit_events_are_created_and_protected():
    with TestClient(app) as anonymous:
        assert anonymous.get("/api/audit-logs").status_code == 401
        assert anonymous.delete("/api/students/999999").status_code == 401

    with TestClient(app) as client:
        login_admin(client)
        assert client.post("/api/students/load-sample").status_code == 200
        events = client.get("/api/audit-logs?search=student.sample_load")
        assert events.status_code == 200
        assert any(event["action"] == "student.sample_load" for event in events.json()["items"])
        assert all("password" not in str(event["metadata"]).lower() for event in events.json()["items"])

    with Session(engine) as session:
        assert session.query(AuditLog).filter(AuditLog.action == "auth.login").count() >= 1
        assert session.query(AuditLog).filter(AuditLog.action == "student.delete", AuditLog.success.is_(False)).count() >= 1


def test_session_cleanup_is_idempotent_and_preserves_active_sessions():
    with Session(engine) as session:
        user = session.query(User).filter(User.username == "testadmin").one()
        _, active = create_session(session, user)
        _, expired = create_session(session, user)
        _, revoked = create_session(session, user)
        old = datetime.now(timezone.utc) - timedelta(days=2)
        expired.expires_at = old
        revoked.revoked_at = old
        session.commit()
        active_id = active.id
        expired_id = expired.id
        revoked_id = revoked.id

    with Session(engine) as session:
        assert cleanup_sessions(session, retention_days=1) == 2
        assert cleanup_sessions(session, retention_days=1) == 0
        assert session.get(UserSession, active_id) is not None
        assert session.get(UserSession, expired_id) is None
        assert session.get(UserSession, revoked_id) is None


def test_session_based_attendance_workflow_and_legacy_preservation():
    with TestClient(app) as client:
        login_admin(client)
        loaded = client.post("/api/students/load-sample")
        assert loaded.status_code == 200
        student = client.get("/api/students?page_size=1").json()["items"][0]
        academic = client.post("/api/academic-sessions", json={"name":"2026 Fall","academic_year":"2026-27","term":"Fall","start_date":"2026-09-01","end_date":"2027-01-31"})
        assert academic.status_code == 201
        course = client.post("/api/courses", json={"code":"ATT-101","title":"Attendance Practice","department":"Computer Science"})
        assert course.status_code == 201
        section = client.post("/api/sections", json={"academic_session_id":academic.json()["id"],"course_id":course.json()["id"],"name":"A"})
        assert section.status_code == 201
        enrollment = client.post("/api/enrollments", json={"student_id":student["id"],"section_id":section.json()["id"],"effective_start":"2026-09-01"})
        assert enrollment.status_code == 201
        assert client.post("/api/enrollments", json={"student_id":student["id"],"section_id":section.json()["id"],"effective_start":"2026-09-01"}).status_code == 409
        attendance = client.post("/api/attendance/sessions", json={"section_id":section.json()["id"],"meeting_date":"2026-09-10","sequence":1})
        assert attendance.status_code == 201
        duplicate = client.post("/api/attendance/sessions", json={"section_id":section.json()["id"],"meeting_date":"2026-09-10","sequence":1})
        assert duplicate.status_code == 400
        aid = enrollment.json()["id"]; sid = attendance.json()["id"]
        assert client.put(f"/api/attendance/sessions/{sid}/records", json={"records":[{"enrollment_id":aid,"status":"PRESENT"}]}).status_code == 200
        finalized = client.post(f"/api/attendance/sessions/{sid}/finalize")
        assert finalized.status_code == 200
        record_id = finalized.json()["records"][0]["id"]
        assert client.post(f"/api/attendance/records/{record_id}/correct", json={"new_status":"ABSENT","reason":"Verified correction"}).status_code == 200
        corrections = client.get(f"/api/attendance/records/{record_id}/corrections")
        assert corrections.status_code == 200 and len(corrections.json()) == 1
        summary = client.get(f"/api/attendance/summaries?section_id={section.json()['id']}")
        assert summary.status_code == 200 and summary.json()[0]["attendance_percentage"] == 0.0
        legacy = client.get(f"/api/students/{student['id']}").json()
        assert legacy["attendance_percentage"] > 0


def test_lms_account_provisioning_and_role_login_isolated():
    with TestClient(app) as client:
        login_admin(client)
        with Session(engine) as db:
            student = Student(
                student_id="LMS-001", full_name="LMS Student", student_email="lms@example.com",
                parent_name="Parent", parent_email="parent@example.com", department="CS", program_class="BSCS",
                semester="1", course="Intro", instructor_name="Teacher", instructor_email="teacher@example.com",
                hod_name="HOD", hod_email="hod@example.com", total_classes_held=1, classes_attended=1,
                attendance_percentage=100, total_marks=100, obtained_marks=80, marks_percentage=80,
                risk_category="Low Risk", risk_score=0, risk_explanation="", violated_criteria=[], last_assessment_date="2026-01-01",
            )
            db.add(student); db.commit(); db.refresh(student)
        assert client.post("/api/admin/accounts", json={"username":"teacher1","password":"StrongTeacherPass!1","role":"teacher"}).status_code == 201
        assert client.post("/api/admin/accounts", json={"username":"student1","password":"StrongStudentPass!1","role":"student","student_id":student.id}).status_code == 201
        assert client.post("/api/admin/accounts", json={"username":"student2","password":"StrongStudentPass!2","role":"student","student_id":student.id}).status_code == 409
        client.post("/api/auth/logout")
        login = client.post("/api/auth/login", json={"username":"student1","password":"StrongStudentPass!1"})
        assert login.status_code == 200 and login.json()["role"] == "student"
