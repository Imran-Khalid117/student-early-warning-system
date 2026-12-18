import os
from pathlib import Path
import sys
import subprocess
from datetime import date

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'backend'))
db_path = Path(os.environ['EWS_E2E_DB'])
if db_path.resolve() == (Path(__file__).resolve().parents[2] / 'backend' / 'ews.db').resolve():
    raise SystemExit('Refusing E2E setup against backend/ews.db')
if not db_path.parent.exists():
    raise SystemExit(f'E2E database directory does not exist: {db_path.parent}')
if db_path.exists(): db_path.unlink()
os.environ['DATABASE_URL'] = f'sqlite:///{db_path}'
from app.database import SessionLocal, init_db
init_db()
subprocess.run([
    sys.executable, '-m', 'alembic', '-c', str(Path(__file__).resolve().parents[2] / 'backend' / 'alembic.ini'), 'stamp', 'head'
], cwd=str(Path(__file__).resolve().parents[2] / 'backend'), check=True)
from app.services.auth_service import create_admin, hash_password
from app.models import User, Student, StudentUserLink, AcademicSession, Course, ClassSection, TeacherSectionAssignment, Enrollment
with SessionLocal() as db:
    create_admin(db, os.getenv('E2E_ADMIN_USER', 'e2e_admin'), os.getenv('E2E_ADMIN_PASSWORD', 'E2E-Admin-Password-123!'))
    teacher = User(username=os.getenv('E2E_TEACHER_USER','e2e_teacher'), password_hash=hash_password(os.getenv('E2E_TEACHER_PASSWORD','E2E-Teacher-Password-123!')), role='teacher')
    a = Student(student_id='E2E-A', full_name='E2E Student A', student_email='e2e.a@example.com', parent_name='Parent A', parent_email='parent.a@example.com', department='CS', program_class='E2E', semester='1', course='E2E', instructor_name='E2E Teacher', instructor_email='teacher@example.com', hod_name='E2E HOD', hod_email='hod@example.com', total_classes_held=1, classes_attended=1, attendance_percentage=100, total_marks=100, obtained_marks=100, marks_percentage=100, risk_category='Low Risk', risk_explanation='', last_assessment_date='2026-01-01')
    b = Student(student_id='E2E-B', full_name='E2E Student B', student_email='e2e.b@example.com', parent_name='Parent B', parent_email='parent.b@example.com', department='CS', program_class='E2E', semester='1', course='E2E', instructor_name='E2E Teacher', instructor_email='teacher@example.com', hod_name='E2E HOD', hod_email='hod@example.com', total_classes_held=1, classes_attended=1, attendance_percentage=100, total_marks=100, obtained_marks=100, marks_percentage=100, risk_category='Low Risk', risk_explanation='', last_assessment_date='2026-01-01')
    db.add_all([teacher,a,b]); db.flush()
    session=AcademicSession(name='E2E Session', academic_year='2026', term='E2E', start_date=date(2026,1,1), end_date=date(2026,12,31))
    course=Course(code='E2E101', title='E2E Course', department='QA')
    db.add_all([session,course]); db.flush()
    section=ClassSection(academic_session_id=session.id, course_id=course.id, name='E2E-A')
    db.add(section); db.flush()
    db.add(TeacherSectionAssignment(teacher_user_id=teacher.id, section_id=section.id, assigned_by=1))
    for student, username in ((a,'e2e_student_a'),(b,'e2e_student_b')):
        user=User(username=username, password_hash=hash_password(f'E2E-{username}-Password-123!'), role='student'); db.add(user); db.flush()
        db.add(StudentUserLink(user_id=user.id, student_id=student.id, verified_by=1)); db.add(Enrollment(student_id=student.id, section_id=section.id, effective_start=date(2026,1,1)))
    db.commit()
