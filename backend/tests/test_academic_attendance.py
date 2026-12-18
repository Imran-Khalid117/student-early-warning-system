from datetime import date
from pathlib import Path
import sys

import pytest
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import Base, engine
from app.main import app
from app.models import Student, User
from app.services.auth_service import create_admin
from sync_client import TestClient


@pytest.fixture(autouse=True)
def isolated_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with Session(engine) as db:
        create_admin(db, 'testadmin', 'CorrectHorseBatteryStaple!')
    yield
    Base.metadata.drop_all(bind=engine)


def login(client, username, password):
    response = client.post('/api/auth/login', json={'username': username, 'password': password})
    assert response.status_code == 200, response.text
    client.headers['X-CSRF-Token'] = response.json()['csrf_token']


def make_student(identifier):
    with Session(engine) as db:
        student = Student(
            student_id=identifier, full_name=f'Student {identifier}', student_email=f'{identifier}@example.com',
            parent_name='Parent', parent_email='parent@example.com', department='CS', program_class='BSCS',
            semester='1', course='Intro', instructor_name='Teacher', instructor_email='teacher@example.com',
            hod_name='HOD', hod_email='hod@example.com', total_classes_held=1, classes_attended=1,
            attendance_percentage=100, total_marks=100, obtained_marks=80, marks_percentage=80,
            risk_category='Low Risk', risk_score=0, risk_explanation='', violated_criteria=[],
            last_assessment_date='2026-01-01',
        )
        db.add(student); db.commit(); db.refresh(student)
        return student.id


def test_academic_setup_drives_attendance_and_student_isolation():
    admin = TestClient(app); login(admin, 'testadmin', 'CorrectHorseBatteryStaple!')
    teacher = admin.post('/api/admin/accounts', json={'username':'teacher5h','password':'StrongTeacherPass!1','role':'teacher'}).json()
    student_id = make_student('5H-001')
    student2_id = make_student('5H-002')
    student_account = admin.post('/api/admin/accounts', json={'username':'student5h','password':'StrongStudentPass!1','role':'student','student_id':student_id}).json()
    admin.post('/api/admin/accounts', json={'username':'student5h2','password':'StrongStudentPass!2','role':'student','student_id':student2_id})

    academic = admin.post('/api/academic-sessions', json={'name':'5H Term','academic_year':'2026','term':'Fall','start_date':'2026-01-01','end_date':'2026-12-31'})
    assert academic.status_code == 201
    course = admin.post('/api/courses', json={'code':'5H101','title':'Attendance Testing','department':'CS'})
    assert course.status_code == 201
    assert admin.post('/api/courses', json={'code':'5H101','title':'Duplicate','department':'CS'}).status_code == 409
    section = admin.post('/api/sections', json={'academic_session_id':academic.json()['id'],'course_id':course.json()['id'],'name':'A'})
    assert section.status_code == 201
    section_id = section.json()['id']
    assert admin.post('/api/admin/teacher-assignments', json={'teacher_user_id':teacher['id'],'section_id':section_id}).status_code == 201
    assert admin.post('/api/admin/teacher-assignments', json={'teacher_user_id':teacher['id'],'section_id':section_id}).status_code == 409
    enrollment = admin.post('/api/enrollments', json={'student_id':student_id,'section_id':section_id,'effective_start':'2026-02-01','effective_end':'2026-11-30'})
    assert enrollment.status_code == 201
    assert admin.post('/api/enrollments', json={'student_id':student2_id,'section_id':section_id,'effective_start':'2025-01-01'}).status_code == 400

    teacher_client = TestClient(app); login(teacher_client, 'teacher5h', 'StrongTeacherPass!1')
    assert any(x['id'] == section_id for x in teacher_client.get('/api/lms/sections').json())
    session = teacher_client.post('/api/attendance/sessions', json={'section_id':section_id,'meeting_date':'2026-03-01','sequence':1})
    assert session.status_code == 201
    attendance_id = session.json()['id']
    assert len(session.json()['records']) == 0
    assert teacher_client.post('/api/attendance/sessions', json={'section_id':section_id,'meeting_date':'2026-03-01','sequence':1}).status_code == 400
    roster = teacher_client.get(f'/api/sections/{section_id}/enrollments').json()
    assert len(roster) == 1
    enrollment_id = roster[0]['id']
    assert teacher_client.put(f'/api/attendance/sessions/{attendance_id}/records', json={'records':[{'enrollment_id':enrollment_id,'status':'INVALID'}]}).status_code == 422
    for status in ('PRESENT','ABSENT','LATE','EXCUSED'):
        assert teacher_client.put(f'/api/attendance/sessions/{attendance_id}/records', json={'records':[{'enrollment_id':enrollment_id,'status':status}]}).status_code == 200
    assert teacher_client.post(f'/api/attendance/sessions/{attendance_id}/finalize').status_code == 200
    record_id = teacher_client.get(f'/api/attendance/sessions/{attendance_id}').json()['records'][0]['id']
    assert teacher_client.put(f'/api/attendance/sessions/{attendance_id}/records', json={'records':[{'enrollment_id':enrollment_id,'status':'PRESENT'}]}).status_code == 400
    assert teacher_client.post(f'/api/attendance/records/{record_id}/correct', json={'new_status':'PRESENT','reason':''}).status_code == 422
    correction = teacher_client.post(f'/api/attendance/records/{record_id}/correct', json={'new_status':'ABSENT','reason':'Verified correction'})
    assert correction.status_code == 200
    assert len(teacher_client.get(f'/api/attendance/records/{record_id}/corrections').json()) == 1
    assert teacher_client.post(f'/api/attendance/sessions/{attendance_id}/records', json={}).status_code == 405

    student_client = TestClient(app); login(student_client, 'student5h', 'StrongStudentPass!1')
    summary = student_client.get(f'/api/attendance/summaries?section_id={section_id}')
    assert summary.status_code == 200 and summary.json()[0]['finalized_absent'] == 1
    history = student_client.get('/api/attendance/my-history')
    assert history.status_code == 200 and history.json()[0]['status'] == 'ABSENT'
    assert student_client.get(f'/api/attendance/sessions?section_id={section_id}').status_code == 403
    student_client.headers.pop('X-CSRF-Token')
    assert student_client.post('/api/attendance/sessions', json={'section_id':section_id,'meeting_date':'2026-04-01','sequence':1}).status_code == 403
    other = TestClient(app); login(other, 'student5h2', 'StrongStudentPass!2')
    assert other.get(f'/api/attendance/summaries?section_id={section_id}').json() == []
    assert other.get('/api/attendance/my-history').json() == []

    unassigned = admin.post('/api/admin/accounts', json={'username':'teacher5h2','password':'StrongTeacherPass!2','role':'teacher'}).json()
    unassigned_client = TestClient(app); login(unassigned_client, 'teacher5h2', 'StrongTeacherPass!2')
    assert unassigned_client.get(f'/api/attendance/sessions?section_id={section_id}').status_code == 403
