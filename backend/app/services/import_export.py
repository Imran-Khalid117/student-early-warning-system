"""CSV and Excel (.xlsx) Import & Export Services.

Always computes attendance_percentage and marks_percentage from raw counts
(classes_attended / total_classes_held * 100 and obtained_marks / total_marks * 100)
and ignores any pre-computed or inaccurate percentage columns in uploaded sheets.
"""

from io import BytesIO
import pandas as pd
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.models import Student
from app.schemas import ImportResult, ImportRowError, StudentCreate
from app.services.student_service import upsert_student

HEADER_ALIASES = {
    "student_id": "student_id",
    "id": "student_id",
    "roll_no": "student_id",
    "full_name": "full_name",
    "name": "full_name",
    "student_name": "full_name",
    "student_email": "student_email",
    "email": "student_email",
    "parent_name": "parent_name",
    "father_name": "parent_name",
    "guardian_name": "parent_name",
    "father_parent_guardian_name": "parent_name",
    "parent_email": "parent_email",
    "guardian_email": "parent_email",
    "father_email": "parent_email",
    "phone_number": "phone_number",
    "phone": "phone_number",
    "department": "department",
    "program_class": "program_class",
    "program": "program_class",
    "class": "program_class",
    "semester": "semester",
    "course": "course",
    "instructor_name": "instructor_name",
    "instructor": "instructor_name",
    "instructor_email": "instructor_email",
    "hod_name": "hod_name",
    "hod": "hod_name",
    "hod_email": "hod_email",
    "total_classes_held": "total_classes_held",
    "classes_held": "total_classes_held",
    "classes_attended": "classes_attended",
    "attended_classes": "classes_attended",
    "total_marks": "total_marks",
    "max_marks": "total_marks",
    "obtained_marks": "obtained_marks",
    "marks_obtained": "obtained_marks",
    "last_assessment_date": "last_assessment_date",
    "assessment_date": "last_assessment_date",
    "date_of_last_assessment": "last_assessment_date",
}


def _normalize_col(col: str) -> str:
    cleaned = str(col).strip().lower().replace("/", "_").replace("-", "_").replace(" ", "_")
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return HEADER_ALIASES.get(cleaned, cleaned)


def _clean_cell(val):
    if pd.isna(val):
        return None
    if isinstance(val, str):
        s = val.strip()
        return s if s != "" else None
    return val


def import_students_from_file(db: Session, filename: str, content: bytes) -> ImportResult:
    lower = filename.lower()
    if lower.endswith(".csv"):
        df = pd.read_csv(BytesIO(content))
    elif lower.endswith(".xlsx") or lower.endswith(".xls"):
        df = pd.read_excel(BytesIO(content))
    else:
        raise ValueError("Unsupported file format. Please upload a .csv or .xlsx file.")

    if df.empty:
        raise ValueError("The uploaded file contains no student rows.")

    df.columns = [_normalize_col(c) for c in df.columns]

    created_count = 0
    updated_count = 0
    errors: list[ImportRowError] = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 2  # 1-based Excel/CSV row assuming header at row 1
        raw_dict = {col: _clean_cell(row[col]) for col in df.columns}
        sid_preview = str(raw_dict.get("student_id") or "") or None

        try:
            if raw_dict.get("phone_number") is not None:
                raw_dict["phone_number"] = str(raw_dict["phone_number"])
            if raw_dict.get("semester") is not None:
                raw_dict["semester"] = str(raw_dict["semester"])
            if raw_dict.get("last_assessment_date") is not None:
                raw_dict["last_assessment_date"] = str(raw_dict["last_assessment_date"])[:10]

            payload = StudentCreate(**raw_dict)
            _, action = upsert_student(db, payload)
            if action == "created":
                created_count += 1
            else:
                updated_count += 1
        except (ValidationError, ValueError, TypeError) as exc:
            errors.append(
                ImportRowError(
                    row_number=row_num,
                    student_id=sid_preview,
                    error=str(exc),
                )
            )

    return ImportResult(
        total_rows=len(df),
        created_count=created_count,
        updated_count=updated_count,
        failed_count=len(errors),
        errors=errors,
    )


def students_to_dataframe(students: list[Student]) -> pd.DataFrame:
    records = [
        {
            "student_id": s.student_id,
            "full_name": s.full_name,
            "student_email": s.student_email,
            "parent_name": s.parent_name,
            "parent_email": s.parent_email,
            "phone_number": s.phone_number or "",
            "department": s.department,
            "program_class": s.program_class,
            "semester": s.semester,
            "course": s.course,
            "instructor_name": s.instructor_name,
            "instructor_email": s.instructor_email,
            "hod_name": s.hod_name,
            "hod_email": s.hod_email,
            "total_classes_held": s.total_classes_held,
            "classes_attended": s.classes_attended,
            "attendance_percentage": round(s.attendance_percentage, 2),
            "total_marks": s.total_marks,
            "obtained_marks": s.obtained_marks,
            "marks_percentage": round(s.marks_percentage, 2),
            "risk_category": s.risk_category,
            "risk_score": s.risk_score,
            "risk_explanation": s.risk_explanation,
            "last_assessment_date": s.last_assessment_date,
        }
        for s in students
    ]
    return pd.DataFrame(records)


def export_students_csv(students: list[Student]) -> bytes:
    df = students_to_dataframe(students)
    return df.to_csv(index=False).encode("utf-8")


def export_students_excel(students: list[Student]) -> bytes:
    df = students_to_dataframe(students)
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Student Risk Report")
    return buf.getvalue()
