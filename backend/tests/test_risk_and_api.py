import io
import os
import sys
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

# Ensure backend app is importable
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

# Use isolated test SQLite DB before importing app
os.environ["DATABASE_URL"] = f"sqlite:///{(BACKEND_DIR / 'test_ews.db').as_posix()}"

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.risk_engine import (  # noqa: E402
    build_xai_explanation,
    classify_risk,
    compute_raw_percentages,
)


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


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
