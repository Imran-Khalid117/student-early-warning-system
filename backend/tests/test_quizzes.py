"""Isolated API coverage for the Phase 5G quiz workflow."""
from datetime import date
import os
import sys
import tempfile
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DATABASE_URL', f"sqlite:///{(Path(tempfile.gettempdir()) / f'ews_quiz_{os.getpid()}.db').as_posix()}")

from sync_client import TestClient

from app.main import app
from app.database import engine
from app.models import Enrollment, Student, TeacherSectionAssignment, User
from app.services.auth_service import hash_password
from sqlalchemy.orm import Session

from app.database import Base
from app.services.auth_service import create_admin

assert Path(engine.url.database).resolve() != (Path(__file__).resolve().parents[1] / 'ews.db').resolve(), (
    'Refusing quiz tests against backend/ews.db'
)


@pytest.fixture(autouse=True)
def clean_quiz_db():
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


def test_quiz_publish_attempt_score_result_and_hidden_answers():
    admin = TestClient(app)
    login(admin, 'testadmin', 'CorrectHorseBatteryStaple!')
    with Session(engine) as db:
        teacher = User(username='teacher', password_hash=hash_password('TeacherPassword123!'), role='teacher')
        student_user = User(username='student', password_hash=hash_password('StudentPassword123!'), role='student')
        student = Student(student_id='S-5G', full_name='Quiz Student', student_email='student@example.com', parent_name='Parent', parent_email='parent@example.com', department='CS', program_class='C', semester='1', course='CS', instructor_name='Teacher', instructor_email='teacher@example.com', hod_name='HOD', hod_email='hod@example.com', total_classes_held=1, classes_attended=1, attendance_percentage=100, total_marks=100, obtained_marks=80, marks_percentage=80, risk_category='Low Risk', risk_explanation='', last_assessment_date='2026-01-01')
        db.add_all([teacher, student_user, student]); db.flush()
        from app.models import StudentUserLink
        db.add(StudentUserLink(user_id=student_user.id, student_id=student.id, verified_by=1))
        db.commit()
    session = admin.post('/api/academic-sessions', json={'name':'Term','academic_year':'2026','term':'Fall','start_date':'2026-01-01','end_date':'2026-12-31'}).json()
    course = admin.post('/api/courses', json={'code':'QUIZ101','title':'Quiz Course','department':'CS'}).json()
    section = admin.post('/api/sections', json={'academic_session_id':session['id'],'course_id':course['id'],'name':'A'}).json()
    assert admin.post('/api/admin/teacher-assignments', json={'teacher_user_id':2,'section_id':section['id']}).status_code == 201
    with Session(engine) as db:
        db.add(Enrollment(student_id=1, section_id=section['id'], status='ACTIVE', effective_start=date(2026,1,1))); db.commit()
    teacher_client = TestClient(app); login(teacher_client, 'teacher', 'TeacherPassword123!')
    quiz = teacher_client.post('/api/lms/quizzes', json={'section_id':section['id'],'title':'Unit quiz','max_marks':2,'max_attempts':2}).json()
    question = teacher_client.post(f"/api/lms/quizzes/{quiz['id']}/questions", json={'prompt':'2+2?','options':['3','4'],'correct_option':1,'marks':2})
    assert question.status_code == 200 and 'correct_option' not in question.json()
    assert teacher_client.post(f"/api/lms/quizzes/{quiz['id']}/publish").status_code == 200
    student_client = TestClient(app); login(student_client, 'student', 'StudentPassword123!')
    visible = student_client.get(f"/api/lms/quizzes?section_id={section['id']}")
    assert visible.status_code == 200 and 'correct_option' not in visible.text
    question_id = visible.json()[0]['questions'][0]['id']
    attempt = student_client.post(f"/api/lms/quizzes/{quiz['id']}/attempt", json={'answers':{str(question_id):1}})
    assert attempt.status_code == 200 and attempt.json()['score'] == 2
    assert student_client.get(f"/api/lms/gradebook?section_id={section['id']}").json()[0]['items'] == []
    assert teacher_client.get(f"/api/lms/quizzes/{quiz['id']}/attempts").json()[0]['is_published'] is False
    assert teacher_client.post(f"/api/lms/quizzes/{quiz['id']}/publish-result/1").status_code == 200
    assert student_client.get(f"/api/lms/gradebook?section_id={section['id']}").json()[0]['items'][0]['marks'] == 2
