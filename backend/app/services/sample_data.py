"""Fictional Sample Dataset (36 Students + 5-Week Historical Snapshots).

Covers all required edge cases and scenarios:
- Normal attendance & normal marks (Low Risk)
- Low attendance only (High Risk)
- Low marks only (High Risk)
- Both low attendance & low marks (Critical Risk)
- Exact boundary cases (75.0% attendance & 50.0% marks -> Low Risk; 74.0% & 50.0% -> High Risk; 75.0% & 49.0% -> High Risk)
- Close-to-threshold proximity students (e.g., 77.5% & 52.0%)
- Very low attendance (30% - 45%)
- Very low marks (18% - 35%)
"""

from io import BytesIO
import pandas as pd
from sqlalchemy.orm import Session

from app.models import AssessmentSnapshot, Student
from app.schemas import StudentCreate
from app.services.risk_engine import build_xai_explanation, compute_raw_percentages
from app.services.student_service import upsert_student


SAMPLE_STUDENTS: list[dict] = [
    # --- CRITICAL RISK CASES (Attendance < 75% AND Marks < 50%) ---
    {
        "student_id": "STU-2026-001",
        "full_name": "Ahmed Khan",
        "student_email": "ahmed.khan@academy-demo.edu",
        "parent_name": "Tariq Khan",
        "parent_email": "tariq.khan@family-demo.example",
        "phone_number": "+92-300-5550101",
        "department": "Computer Science",
        "program_class": "BSCS-A",
        "semester": "Semester 3",
        "course": "CS-301 Data Structures & Algorithms",
        "instructor_name": "Dr. Sanaullah Malik",
        "instructor_email": "s.malik@academy-demo.edu",
        "hod_name": "Prof. Farhan Qureshi",
        "hod_email": "hod.cs@academy-demo.edu",
        "total_classes_held": 50,
        "classes_attended": 29,  # 58.0%
        "total_marks": 100,
        "obtained_marks": 42,    # 42.0%
        "last_assessment_date": "2026-11-24",
    },
    {
        "student_id": "STU-2026-002",
        "full_name": "Zainab Raza",
        "student_email": "zainab.raza@academy-demo.edu",
        "parent_name": "Imran Raza",
        "parent_email": "imran.raza@family-demo.example",
        "phone_number": "+92-300-5550102",
        "department": "Computer Science",
        "program_class": "BSCS-A",
        "semester": "Semester 3",
        "course": "CS-301 Data Structures & Algorithms",
        "instructor_name": "Dr. Sanaullah Malik",
        "instructor_email": "s.malik@academy-demo.edu",
        "hod_name": "Prof. Farhan Qureshi",
        "hod_email": "hod.cs@academy-demo.edu",
        "total_classes_held": 50,
        "classes_attended": 18,  # 36.0% (very low attendance)
        "total_marks": 100,
        "obtained_marks": 31,    # 31.0% (very low marks)
        "last_assessment_date": "2026-11-24",
    },
    {
        "student_id": "STU-2026-003",
        "full_name": "Liam O'Connor",
        "student_email": "liam.oconnor@academy-demo.edu",
        "parent_name": "Patrick O'Connor",
        "parent_email": "patrick.oconnor@family-demo.example",
        "phone_number": "+92-300-5550103",
        "department": "Artificial Intelligence",
        "program_class": "BSAI-B",
        "semester": "Semester 5",
        "course": "AI-502 Machine Learning Foundations",
        "instructor_name": "Dr. Ayesha Siddiqui",
        "instructor_email": "a.siddiqui@academy-demo.edu",
        "hod_name": "Dr. Kamran Haider",
        "hod_email": "hod.ai@academy-demo.edu",
        "total_classes_held": 40,
        "classes_attended": 25,  # 62.5%
        "total_marks": 100,
        "obtained_marks": 38,    # 38.0%
        "last_assessment_date": "2026-11-23",
    },
    {
        "student_id": "STU-2026-004",
        "full_name": "Maya Lin",
        "student_email": "maya.lin@academy-demo.edu",
        "parent_name": "David Lin",
        "parent_email": "david.lin@family-demo.example",
        "phone_number": "+92-300-5550104",
        "department": "Artificial Intelligence",
        "program_class": "BSAI-B",
        "semester": "Semester 5",
        "course": "AI-502 Machine Learning Foundations",
        "instructor_name": "Dr. Ayesha Siddiqui",
        "instructor_email": "a.siddiqui@academy-demo.edu",
        "hod_name": "Dr. Kamran Haider",
        "hod_email": "hod.ai@academy-demo.edu",
        "total_classes_held": 40,
        "classes_attended": 14,  # 35.0% (very low attendance)
        "total_marks": 80,
        "obtained_marks": 19,    # 23.75% (very low marks)
        "last_assessment_date": "2026-11-23",
    },
    {
        "student_id": "STU-2026-005",
        "full_name": "Bilal Mahmood",
        "student_email": "bilal.mahmood@academy-demo.edu",
        "parent_name": "Rashid Mahmood",
        "parent_email": "rashid.mahmood@family-demo.example",
        "phone_number": "+92-300-5550105",
        "department": "Software Engineering",
        "program_class": "BSSE-A",
        "semester": "Semester 1",
        "course": "SE-104 Programming Fundamentals",
        "instructor_name": "Engr. Hamza Tariq",
        "instructor_email": "h.tariq@academy-demo.edu",
        "hod_name": "Dr. Nadia Javed",
        "hod_email": "hod.se@academy-demo.edu",
        "total_classes_held": 45,
        "classes_attended": 31,  # 68.89%
        "total_marks": 100,
        "obtained_marks": 45,    # 45.0%
        "last_assessment_date": "2026-11-22",
    },
    {
        "student_id": "STU-2026-006",
        "full_name": "Sofia Alvarez",
        "student_email": "sofia.alvarez@academy-demo.edu",
        "parent_name": "Carlos Alvarez",
        "parent_email": "carlos.alvarez@family-demo.example",
        "phone_number": "+92-300-5550106",
        "department": "Data Science",
        "program_class": "BSDS-A",
        "semester": "Semester 3",
        "course": "DS-305 Applied Statistics",
        "instructor_name": "Prof. Hina Yousuf",
        "instructor_email": "h.yousuf@academy-demo.edu",
        "hod_name": "Dr. Waqas Ahmed",
        "hod_email": "hod.ds@academy-demo.edu",
        "total_classes_held": 48,
        "classes_attended": 26,  # 54.17%
        "total_marks": 150,
        "obtained_marks": 51,    # 34.0%
        "last_assessment_date": "2026-11-24",
    },
    {
        "student_id": "STU-2026-007",
        "full_name": "Usman Farooq",
        "student_email": "usman.farooq@academy-demo.edu",
        "parent_name": "Farooq Azam",
        "parent_email": "farooq.azam@family-demo.example",
        "phone_number": None,
        "department": "Computer Science",
        "program_class": "BSCS-B",
        "semester": "Semester 7",
        "course": "CS-701 Compiler Construction",
        "instructor_name": "Dr. Sanaullah Malik",
        "instructor_email": "s.malik@academy-demo.edu",
        "hod_name": "Prof. Farhan Qureshi",
        "hod_email": "hod.cs@academy-demo.edu",
        "total_classes_held": 40,
        "classes_attended": 29,  # 72.5% (close to threshold)
        "total_marks": 100,
        "obtained_marks": 47,    # 47.0% (close to threshold)
        "last_assessment_date": "2026-11-21",
    },
    # --- HIGH RISK: LOW ATTENDANCE ONLY (Attendance < 75%, Marks >= 50%) ---
    {
        "student_id": "STU-2026-008",
        "full_name": "Fatima Noor",
        "student_email": "fatima.noor@academy-demo.edu",
        "parent_name": "Noor Muhammad",
        "parent_email": "noor.muhammad@family-demo.example",
        "phone_number": "+92-300-5550108",
        "department": "Computer Science",
        "program_class": "BSCS-A",
        "semester": "Semester 3",
        "course": "CS-301 Data Structures & Algorithms",
        "instructor_name": "Dr. Sanaullah Malik",
        "instructor_email": "s.malik@academy-demo.edu",
        "hod_name": "Prof. Farhan Qureshi",
        "hod_email": "hod.cs@academy-demo.edu",
        "total_classes_held": 50,
        "classes_attended": 31,  # 62.0%
        "total_marks": 100,
        "obtained_marks": 76,    # 76.0%
        "last_assessment_date": "2026-11-24",
    },
    {
        "student_id": "STU-2026-009",
        "full_name": "Noah Bennett",
        "student_email": "noah.bennett@academy-demo.edu",
        "parent_name": "Richard Bennett",
        "parent_email": "richard.bennett@family-demo.example",
        "phone_number": "+92-300-5550109",
        "department": "Artificial Intelligence",
        "program_class": "BSAI-B",
        "semester": "Semester 5",
        "course": "AI-502 Machine Learning Foundations",
        "instructor_name": "Dr. Ayesha Siddiqui",
        "instructor_email": "a.siddiqui@academy-demo.edu",
        "hod_name": "Dr. Kamran Haider",
        "hod_email": "hod.ai@academy-demo.edu",
        "total_classes_held": 40,
        "classes_attended": 17,  # 42.5% (very low attendance, strong exam marks)
        "total_marks": 100,
        "obtained_marks": 68,    # 68.0%
        "last_assessment_date": "2026-11-23",
    },
    {
        "student_id": "STU-2026-010",
        "full_name": "Hira Aslam",
        "student_email": "hira.aslam@academy-demo.edu",
        "parent_name": "Aslam Pervez",
        "parent_email": "aslam.pervez@family-demo.example",
        "phone_number": "+92-300-5550110",
        "department": "Software Engineering",
        "program_class": "BSSE-A",
        "semester": "Semester 1",
        "course": "SE-104 Programming Fundamentals",
        "instructor_name": "Engr. Hamza Tariq",
        "instructor_email": "h.tariq@academy-demo.edu",
        "hod_name": "Dr. Nadia Javed",
        "hod_email": "hod.se@academy-demo.edu",
        "total_classes_held": 50,
        "classes_attended": 37,  # 74.0% (just below 75%!)
        "total_marks": 100,
        "obtained_marks": 50,    # 50.0% (exact marks floor!)
        "last_assessment_date": "2026-11-22",
    },
    {
        "student_id": "STU-2026-011",
        "full_name": "Daniel Kim",
        "student_email": "daniel.kim@academy-demo.edu",
        "parent_name": "Sung-Ho Kim",
        "parent_email": "sungho.kim@family-demo.example",
        "phone_number": "+92-300-5550111",
        "department": "Data Science",
        "program_class": "BSDS-A",
        "semester": "Semester 3",
        "course": "DS-305 Applied Statistics",
        "instructor_name": "Prof. Hina Yousuf",
        "instructor_email": "h.yousuf@academy-demo.edu",
        "hod_name": "Dr. Waqas Ahmed",
        "hod_email": "hod.ds@academy-demo.edu",
        "total_classes_held": 48,
        "classes_attended": 32,  # 66.67%
        "total_marks": 100,
        "obtained_marks": 82,    # 82.0%
        "last_assessment_date": "2026-11-24",
    },
    {
        "student_id": "STU-2026-012",
        "full_name": "Areeba Shah",
        "student_email": "areeba.shah@academy-demo.edu",
        "parent_name": "Salman Shah",
        "parent_email": "salman.shah@family-demo.example",
        "phone_number": "+92-300-5550112",
        "department": "Computer Science",
        "program_class": "BSCS-B",
        "semester": "Semester 7",
        "course": "CS-701 Compiler Construction",
        "instructor_name": "Dr. Sanaullah Malik",
        "instructor_email": "s.malik@academy-demo.edu",
        "hod_name": "Prof. Farhan Qureshi",
        "hod_email": "hod.cs@academy-demo.edu",
        "total_classes_held": 40,
        "classes_attended": 27,  # 67.5%
        "total_marks": 100,
        "obtained_marks": 59,    # 59.0%
        "last_assessment_date": "2026-11-21",
    },
    {
        "student_id": "STU-2026-013",
        "full_name": "Omar Al-Mansoor",
        "student_email": "omar.mansoor@academy-demo.edu",
        "parent_name": "Khalid Al-Mansoor",
        "parent_email": "khalid.mansoor@family-demo.example",
        "phone_number": "+92-300-5550113",
        "department": "Artificial Intelligence",
        "program_class": "BSAI-A",
        "semester": "Semester 3",
        "course": "AI-304 Neural Networks Intro",
        "instructor_name": "Dr. Ayesha Siddiqui",
        "instructor_email": "a.siddiqui@academy-demo.edu",
        "hod_name": "Dr. Kamran Haider",
        "hod_email": "hod.ai@academy-demo.edu",
        "total_classes_held": 50,
        "classes_attended": 21,  # 42.0% (very low attendance)
        "total_marks": 100,
        "obtained_marks": 63,    # 63.0%
        "last_assessment_date": "2026-11-24",
    },
    # --- HIGH RISK: LOW MARKS ONLY (Attendance >= 75%, Marks < 50%) ---
    {
        "student_id": "STU-2026-014",
        "full_name": "Sana Mir",
        "student_email": "sana.mir@academy-demo.edu",
        "parent_name": "Javed Mir",
        "parent_email": "javed.mir@family-demo.example",
        "phone_number": "+92-300-5550114",
        "department": "Computer Science",
        "program_class": "BSCS-A",
        "semester": "Semester 3",
        "course": "CS-301 Data Structures & Algorithms",
        "instructor_name": "Dr. Sanaullah Malik",
        "instructor_email": "s.malik@academy-demo.edu",
        "hod_name": "Prof. Farhan Qureshi",
        "hod_email": "hod.cs@academy-demo.edu",
        "total_classes_held": 50,
        "classes_attended": 44,  # 88.0%
        "total_marks": 100,
        "obtained_marks": 39,    # 39.0%
        "last_assessment_date": "2026-11-24",
    },
    {
        "student_id": "STU-2026-015",
        "full_name": "Ethan Brooks",
        "student_email": "ethan.brooks@academy-demo.edu",
        "parent_name": "Michael Brooks",
        "parent_email": "michael.brooks@family-demo.example",
        "phone_number": "+92-300-5550115",
        "department": "Software Engineering",
        "program_class": "BSSE-A",
        "semester": "Semester 1",
        "course": "SE-104 Programming Fundamentals",
        "instructor_name": "Engr. Hamza Tariq",
        "instructor_email": "h.tariq@academy-demo.edu",
        "hod_name": "Dr. Nadia Javed",
        "hod_email": "hod.se@academy-demo.edu",
        "total_classes_held": 45,
        "classes_attended": 41,  # 91.11%
        "total_marks": 100,
        "obtained_marks": 22,    # 22.0% (very low marks despite high attendance)
        "last_assessment_date": "2026-11-22",
    },
    {
        "student_id": "STU-2026-016",
        "full_name": "Mariam Iqbal",
        "student_email": "mariam.iqbal@academy-demo.edu",
        "parent_name": "Zafar Iqbal",
        "parent_email": "zafar.iqbal@family-demo.example",
        "phone_number": "+92-300-5550116",
        "department": "Data Science",
        "program_class": "BSDS-A",
        "semester": "Semester 3",
        "course": "DS-305 Applied Statistics",
        "instructor_name": "Prof. Hina Yousuf",
        "instructor_email": "h.yousuf@academy-demo.edu",
        "hod_name": "Dr. Waqas Ahmed",
        "hod_email": "hod.ds@academy-demo.edu",
        "total_classes_held": 40,
        "classes_attended": 30,  # 75.0% (exact attendance floor!)
        "total_marks": 100,
        "obtained_marks": 48,    # 48.0% (just below 50%!)
        "last_assessment_date": "2026-11-24",
    },
    {
        "student_id": "STU-2026-017",
        "full_name": "Arjun Mehta",
        "student_email": "arjun.mehta@academy-demo.edu",
        "parent_name": "Rajesh Mehta",
        "parent_email": "rajesh.mehta@family-demo.example",
        "phone_number": "+92-300-5550117",
        "department": "Artificial Intelligence",
        "program_class": "BSAI-B",
        "semester": "Semester 5",
        "course": "AI-502 Machine Learning Foundations",
        "instructor_name": "Dr. Ayesha Siddiqui",
        "instructor_email": "a.siddiqui@academy-demo.edu",
        "hod_name": "Dr. Kamran Haider",
        "hod_email": "hod.ai@academy-demo.edu",
        "total_classes_held": 40,
        "classes_attended": 34,  # 85.0%
        "total_marks": 100,
        "obtained_marks": 28,    # 28.0% (very low marks)
        "last_assessment_date": "2026-11-23",
    },
    {
        "student_id": "STU-2026-018",
        "full_name": "Chloe Dubois",
        "student_email": "chloe.dubois@academy-demo.edu",
        "parent_name": "Henri Dubois",
        "parent_email": "henri.dubois@family-demo.example",
        "phone_number": "+92-300-5550118",
        "department": "Computer Science",
        "program_class": "BSCS-B",
        "semester": "Semester 7",
        "course": "CS-701 Compiler Construction",
        "instructor_name": "Dr. Sanaullah Malik",
        "instructor_email": "s.malik@academy-demo.edu",
        "hod_name": "Prof. Farhan Qureshi",
        "hod_email": "hod.cs@academy-demo.edu",
        "total_classes_held": 40,
        "classes_attended": 33,  # 82.5%
        "total_marks": 100,
        "obtained_marks": 44,    # 44.0%
        "last_assessment_date": "2026-11-21",
    },
    {
        "student_id": "STU-2026-019",
        "full_name": "Hamza Gillani",
        "student_email": "hamza.gillani@academy-demo.edu",
        "parent_name": "Syed Abid Gillani",
        "parent_email": "abid.gillani@family-demo.example",
        "phone_number": "+92-300-5550119",
        "department": "Artificial Intelligence",
        "program_class": "BSAI-A",
        "semester": "Semester 3",
        "course": "AI-304 Neural Networks Intro",
        "instructor_name": "Dr. Ayesha Siddiqui",
        "instructor_email": "a.siddiqui@academy-demo.edu",
        "hod_name": "Dr. Kamran Haider",
        "hod_email": "hod.ai@academy-demo.edu",
        "total_classes_held": 50,
        "classes_attended": 40,  # 80.0%
        "total_marks": 120,
        "obtained_marks": 54,    # 45.0%
        "last_assessment_date": "2026-11-24",
    },
    # --- LOW RISK: BOUNDARY & PROXIMITY CASES ---
    {
        "student_id": "STU-2026-020",
        "full_name": "Nadia Hussain",
        "student_email": "nadia.hussain@academy-demo.edu",
        "parent_name": "Akhtar Hussain",
        "parent_email": "akhtar.hussain@family-demo.example",
        "phone_number": "+92-300-5550120",
        "department": "Computer Science",
        "program_class": "BSCS-A",
        "semester": "Semester 3",
        "course": "CS-301 Data Structures & Algorithms",
        "instructor_name": "Dr. Sanaullah Malik",
        "instructor_email": "s.malik@academy-demo.edu",
        "hod_name": "Prof. Farhan Qureshi",
        "hod_email": "hod.cs@academy-demo.edu",
        "total_classes_held": 40,
        "classes_attended": 30,  # EXACTLY 75.0% -> Low Risk
        "total_marks": 100,
        "obtained_marks": 50,    # EXACTLY 50.0% -> Low Risk
        "last_assessment_date": "2026-11-24",
    },
    {
        "student_id": "STU-2026-021",
        "full_name": "Zoya Tariq",
        "student_email": "zoya.tariq@academy-demo.edu",
        "parent_name": "Tariq Mehmood",
        "parent_email": "tariq.mehmood@family-demo.example",
        "phone_number": "+92-300-5550121",
        "department": "Software Engineering",
        "program_class": "BSSE-A",
        "semester": "Semester 1",
        "course": "SE-104 Programming Fundamentals",
        "instructor_name": "Engr. Hamza Tariq",
        "instructor_email": "h.tariq@academy-demo.edu",
        "hod_name": "Dr. Nadia Javed",
        "hod_email": "hod.se@academy-demo.edu",
        "total_classes_held": 40,
        "classes_attended": 31,  # 77.5% (close to 75% threshold)
        "total_marks": 100,
        "obtained_marks": 53,    # 53.0% (close to 50% threshold)
        "last_assessment_date": "2026-11-22",
    },
    {
        "student_id": "STU-2026-022",
        "full_name": "Lucas Rossi",
        "student_email": "lucas.rossi@academy-demo.edu",
        "parent_name": "Marco Rossi",
        "parent_email": "marco.rossi@family-demo.example",
        "phone_number": "+92-300-5550122",
        "department": "Data Science",
        "program_class": "BSDS-A",
        "semester": "Semester 3",
        "course": "DS-305 Applied Statistics",
        "instructor_name": "Prof. Hina Yousuf",
        "instructor_email": "h.yousuf@academy-demo.edu",
        "hod_name": "Dr. Waqas Ahmed",
        "hod_email": "hod.ds@academy-demo.edu",
        "total_classes_held": 48,
        "classes_attended": 37,  # 77.08% (near threshold)
        "total_marks": 100,
        "obtained_marks": 64,    # 64.0%
        "last_assessment_date": "2026-11-24",
    },
    {
        "student_id": "STU-2026-023",
        "full_name": "Amna Sheikh",
        "student_email": "amna.sheikh@academy-demo.edu",
        "parent_name": "Waseem Sheikh",
        "parent_email": "waseem.sheikh@family-demo.example",
        "phone_number": "+92-300-5550123",
        "department": "Artificial Intelligence",
        "program_class": "BSAI-B",
        "semester": "Semester 5",
        "course": "AI-502 Machine Learning Foundations",
        "instructor_name": "Dr. Ayesha Siddiqui",
        "instructor_email": "a.siddiqui@academy-demo.edu",
        "hod_name": "Dr. Kamran Haider",
        "hod_email": "hod.ai@academy-demo.edu",
        "total_classes_held": 40,
        "classes_attended": 36,  # 90.0%
        "total_marks": 100,
        "obtained_marks": 52,    # 52.0% (close to 50% threshold)
        "last_assessment_date": "2026-11-23",
    },
    # --- LOW RISK: HEALTHY & HIGH PERFORMERS ---
    {
        "student_id": "STU-2026-024",
        "full_name": "Amina Khalid",
        "student_email": "amina.khalid@academy-demo.edu",
        "parent_name": "Khalid Mahmood",
        "parent_email": "khalid.mahmood@family-demo.example",
        "phone_number": "+92-300-5550124",
        "department": "Computer Science",
        "program_class": "BSCS-A",
        "semester": "Semester 3",
        "course": "CS-301 Data Structures & Algorithms",
        "instructor_name": "Dr. Sanaullah Malik",
        "instructor_email": "s.malik@academy-demo.edu",
        "hod_name": "Prof. Farhan Qureshi",
        "hod_email": "hod.cs@academy-demo.edu",
        "total_classes_held": 50,
        "classes_attended": 48,  # 96.0%
        "total_marks": 100,
        "obtained_marks": 91,    # 91.0%
        "last_assessment_date": "2026-11-24",
    },
    {
        "student_id": "STU-2026-025",
        "full_name": "Saad Rehman",
        "student_email": "saad.rehman@academy-demo.edu",
        "parent_name": "Abdul Rehman",
        "parent_email": "abdul.rehman@family-demo.example",
        "phone_number": "+92-300-5550125",
        "department": "Computer Science",
        "program_class": "BSCS-A",
        "semester": "Semester 3",
        "course": "CS-301 Data Structures & Algorithms",
        "instructor_name": "Dr. Sanaullah Malik",
        "instructor_email": "s.malik@academy-demo.edu",
        "hod_name": "Prof. Farhan Qureshi",
        "hod_email": "hod.cs@academy-demo.edu",
        "total_classes_held": 50,
        "classes_attended": 43,  # 86.0%
        "total_marks": 100,
        "obtained_marks": 78,    # 78.0%
        "last_assessment_date": "2026-11-24",
    },
    {
        "student_id": "STU-2026-026",
        "full_name": "Elena Petrova",
        "student_email": "elena.petrova@academy-demo.edu",
        "parent_name": "Sergei Petrov",
        "parent_email": "sergei.petrov@family-demo.example",
        "phone_number": "+92-300-5550126",
        "department": "Artificial Intelligence",
        "program_class": "BSAI-B",
        "semester": "Semester 5",
        "course": "AI-502 Machine Learning Foundations",
        "instructor_name": "Dr. Ayesha Siddiqui",
        "instructor_email": "a.siddiqui@academy-demo.edu",
        "hod_name": "Dr. Kamran Haider",
        "hod_email": "hod.ai@academy-demo.edu",
        "total_classes_held": 40,
        "classes_attended": 39,  # 97.5%
        "total_marks": 100,
        "obtained_marks": 94,    # 94.0%
        "last_assessment_date": "2026-11-23",
    },
    {
        "student_id": "STU-2026-027",
        "full_name": "Hassan Jamil",
        "student_email": "hassan.jamil@academy-demo.edu",
        "parent_name": "Jamil Ahmed",
        "parent_email": "jamil.ahmed@family-demo.example",
        "phone_number": "+92-300-5550127",
        "department": "Software Engineering",
        "program_class": "BSSE-A",
        "semester": "Semester 1",
        "course": "SE-104 Programming Fundamentals",
        "instructor_name": "Engr. Hamza Tariq",
        "instructor_email": "h.tariq@academy-demo.edu",
        "hod_name": "Dr. Nadia Javed",
        "hod_email": "hod.se@academy-demo.edu",
        "total_classes_held": 45,
        "classes_attended": 38,  # 84.44%
        "total_marks": 100,
        "obtained_marks": 73,    # 73.0%
        "last_assessment_date": "2026-11-22",
    },
    {
        "student_id": "STU-2026-028",
        "full_name": "Olivia Wright",
        "student_email": "olivia.wright@academy-demo.edu",
        "parent_name": "Thomas Wright",
        "parent_email": "thomas.wright@family-demo.example",
        "phone_number": "+92-300-5550128",
        "department": "Software Engineering",
        "program_class": "BSSE-A",
        "semester": "Semester 1",
        "course": "SE-104 Programming Fundamentals",
        "instructor_name": "Engr. Hamza Tariq",
        "instructor_email": "h.tariq@academy-demo.edu",
        "hod_name": "Dr. Nadia Javed",
        "hod_email": "hod.se@academy-demo.edu",
        "total_classes_held": 45,
        "classes_attended": 42,  # 93.33%
        "total_marks": 100,
        "obtained_marks": 85,    # 85.0%
        "last_assessment_date": "2026-11-22",
    },
    {
        "student_id": "STU-2026-029",
        "full_name": "Yusuf Demir",
        "student_email": "yusuf.demir@academy-demo.edu",
        "parent_name": "Ahmet Demir",
        "parent_email": "ahmet.demir@family-demo.example",
        "phone_number": "+92-300-5550129",
        "department": "Data Science",
        "program_class": "BSDS-A",
        "semester": "Semester 3",
        "course": "DS-305 Applied Statistics",
        "instructor_name": "Prof. Hina Yousuf",
        "instructor_email": "h.yousuf@academy-demo.edu",
        "hod_name": "Dr. Waqas Ahmed",
        "hod_email": "hod.ds@academy-demo.edu",
        "total_classes_held": 48,
        "classes_attended": 40,  # 83.33%
        "total_marks": 100,
        "obtained_marks": 69,    # 69.0%
        "last_assessment_date": "2026-11-24",
    },
    {
        "student_id": "STU-2026-030",
        "full_name": "Grace Chen",
        "student_email": "grace.chen@academy-demo.edu",
        "parent_name": "Wei Chen",
        "parent_email": "wei.chen@family-demo.example",
        "phone_number": "+92-300-5550130",
        "department": "Data Science",
        "program_class": "BSDS-A",
        "semester": "Semester 3",
        "course": "DS-305 Applied Statistics",
        "instructor_name": "Prof. Hina Yousuf",
        "instructor_email": "h.yousuf@academy-demo.edu",
        "hod_name": "Dr. Waqas Ahmed",
        "hod_email": "hod.ds@academy-demo.edu",
        "total_classes_held": 48,
        "classes_attended": 45,  # 93.75%
        "total_marks": 100,
        "obtained_marks": 88,    # 88.0%
        "last_assessment_date": "2026-11-24",
    },
    {
        "student_id": "STU-2026-031",
        "full_name": "Mahnoor Zahid",
        "student_email": "mahnoor.zahid@academy-demo.edu",
        "parent_name": "Zahid Anwar",
        "parent_email": "zahid.anwar@family-demo.example",
        "phone_number": "+92-300-5550131",
        "department": "Computer Science",
        "program_class": "BSCS-B",
        "semester": "Semester 7",
        "course": "CS-701 Compiler Construction",
        "instructor_name": "Dr. Sanaullah Malik",
        "instructor_email": "s.malik@academy-demo.edu",
        "hod_name": "Prof. Farhan Qureshi",
        "hod_email": "hod.cs@academy-demo.edu",
        "total_classes_held": 40,
        "classes_attended": 37,  # 92.5%
        "total_marks": 100,
        "obtained_marks": 81,    # 81.0%
        "last_assessment_date": "2026-11-21",
    },
    {
        "student_id": "STU-2026-032",
        "full_name": "Rayan Qazi",
        "student_email": "rayan.qazi@academy-demo.edu",
        "parent_name": "Nadeem Qazi",
        "parent_email": "nadeem.qazi@family-demo.example",
        "phone_number": "+92-300-5550132",
        "department": "Computer Science",
        "program_class": "BSCS-B",
        "semester": "Semester 7",
        "course": "CS-701 Compiler Construction",
        "instructor_name": "Dr. Sanaullah Malik",
        "instructor_email": "s.malik@academy-demo.edu",
        "hod_name": "Prof. Farhan Qureshi",
        "hod_email": "hod.cs@academy-demo.edu",
        "total_classes_held": 40,
        "classes_attended": 32,  # 80.0%
        "total_marks": 100,
        "obtained_marks": 66,    # 66.0%
        "last_assessment_date": "2026-11-21",
    },
    {
        "student_id": "STU-2026-033",
        "full_name": "Laiba Batool",
        "student_email": "laiba.batool@academy-demo.edu",
        "parent_name": "Mazhar Hussain",
        "parent_email": "mazhar.hussain@family-demo.example",
        "phone_number": "+92-300-5550133",
        "department": "Artificial Intelligence",
        "program_class": "BSAI-A",
        "semester": "Semester 3",
        "course": "AI-304 Neural Networks Intro",
        "instructor_name": "Dr. Ayesha Siddiqui",
        "instructor_email": "a.siddiqui@academy-demo.edu",
        "hod_name": "Dr. Kamran Haider",
        "hod_email": "hod.ai@academy-demo.edu",
        "total_classes_held": 50,
        "classes_attended": 46,  # 92.0%
        "total_marks": 100,
        "obtained_marks": 79,    # 79.0%
        "last_assessment_date": "2026-11-24",
    },
    {
        "student_id": "STU-2026-034",
        "full_name": "Jacob Alvarez",
        "student_email": "jacob.alvarez@academy-demo.edu",
        "parent_name": "Roberto Alvarez",
        "parent_email": "roberto.alvarez@family-demo.example",
        "phone_number": "+92-300-5550134",
        "department": "Artificial Intelligence",
        "program_class": "BSAI-A",
        "semester": "Semester 3",
        "course": "AI-304 Neural Networks Intro",
        "instructor_name": "Dr. Ayesha Siddiqui",
        "instructor_email": "a.siddiqui@academy-demo.edu",
        "hod_name": "Dr. Kamran Haider",
        "hod_email": "hod.ai@academy-demo.edu",
        "total_classes_held": 50,
        "classes_attended": 41,  # 82.0%
        "total_marks": 100,
        "obtained_marks": 72,    # 72.0%
        "last_assessment_date": "2026-11-24",
    },
    {
        "student_id": "STU-2026-035",
        "full_name": "Eman Waqar",
        "student_email": "eman.waqar@academy-demo.edu",
        "parent_name": "Waqar Younis",
        "parent_email": "waqar.younis@family-demo.example",
        "phone_number": "+92-300-5550135",
        "department": "Software Engineering",
        "program_class": "BSSE-A",
        "semester": "Semester 1",
        "course": "SE-104 Programming Fundamentals",
        "instructor_name": "Engr. Hamza Tariq",
        "instructor_email": "h.tariq@academy-demo.edu",
        "hod_name": "Dr. Nadia Javed",
        "hod_email": "hod.se@academy-demo.edu",
        "total_classes_held": 45,
        "classes_attended": 39,  # 86.67%
        "total_marks": 100,
        "obtained_marks": 61,    # 61.0%
        "last_assessment_date": "2026-11-22",
    },
    {
        "student_id": "STU-2026-036",
        "full_name": "Taimoor Bajwa",
        "student_email": "taimoor.bajwa@academy-demo.edu",
        "parent_name": "Safdar Bajwa",
        "parent_email": "safdar.bajwa@family-demo.example",
        "phone_number": "+92-300-5550136",
        "department": "Computer Science",
        "program_class": "BSCS-A",
        "semester": "Semester 3",
        "course": "CS-301 Data Structures & Algorithms",
        "instructor_name": "Dr. Sanaullah Malik",
        "instructor_email": "s.malik@academy-demo.edu",
        "hod_name": "Prof. Farhan Qureshi",
        "hod_email": "hod.cs@academy-demo.edu",
        "total_classes_held": 50,
        "classes_attended": 44,  # 88.0%
        "total_marks": 100,
        "obtained_marks": 84,    # 84.0%
        "last_assessment_date": "2026-11-24",
    },
]


HISTORICAL_WEEKS = [
    ("2026-10-27", 10.0, 7.0),   # Earlier in semester: slightly higher attendance/marks for deteriorating students
    ("2026-11-03", 7.0, 5.0),
    ("2026-11-10", 4.5, 3.0),
    ("2026-11-17", 2.0, 1.5),
]


def get_sample_csv_bytes() -> bytes:
    df = pd.DataFrame(SAMPLE_STUDENTS)
    return df.to_csv(index=False).encode("utf-8")


def get_sample_excel_bytes() -> bytes:
    df = pd.DataFrame(SAMPLE_STUDENTS)
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Sample Students")
    return buf.getvalue()


def load_sample_dataset(db: Session) -> dict:
    created = 0
    updated = 0
    loaded_students: list[Student] = []

    for row in SAMPLE_STUDENTS:
        payload = StudentCreate(**row)
        student, action = upsert_student(db, payload)
        loaded_students.append(student)
        if action == "created":
            created += 1
        else:
            updated += 1

    # Seed multi-week historical snapshots if none exist for earlier dates
    existing_early = (
        db.query(AssessmentSnapshot)
        .filter(AssessmentSnapshot.snapshot_date == HISTORICAL_WEEKS[0][0])
        .first()
    )
    if not existing_early:
        for student in loaded_students:
            is_flagged = student.risk_category != "Low Risk"
            for snap_date, att_delta, marks_delta in HISTORICAL_WEEKS:
                # Flagged students show gradual decline into their current state; low-risk stay steady
                hist_att = (
                    min(100.0, round(student.attendance_percentage + att_delta, 2))
                    if is_flagged
                    else min(100.0, round(student.attendance_percentage + 0.5, 2))
                )
                hist_marks = (
                    min(100.0, round(student.marks_percentage + marks_delta, 2))
                    if is_flagged
                    else min(100.0, round(student.marks_percentage + 0.5, 2))
                )
                xai = build_xai_explanation(
                    student_id=student.student_id,
                    full_name=student.full_name,
                    attendance_pct=hist_att,
                    marks_pct=hist_marks,
                )
                db.add(
                    AssessmentSnapshot(
                        student_pk=student.id,
                        snapshot_date=snap_date,
                        attendance_percentage=hist_att,
                        marks_percentage=hist_marks,
                        risk_category=xai.risk_category,
                        risk_score=xai.supplementary_risk_score,
                    )
                )
        db.commit()

    return {
        "total": len(SAMPLE_STUDENTS),
        "created": created,
        "updated": updated,
    }
