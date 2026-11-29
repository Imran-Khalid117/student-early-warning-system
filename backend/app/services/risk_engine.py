"""Deterministic Risk Engine and Rule-Based Explainable AI (XAI) Module.

Design Principles:
1. Risk classification is 100% deterministic and rule-based; an LLM never decides risk status.
2. Attendance percentage and academic marks percentage are always computed from raw counts
   when raw counts are supplied, with strict validation against division by zero or invalid ranges.
3. Explainability is transparent and explicitly rule-based (no false claims of SHAP or ML).
4. Supplementary risk score (0-100) provides prioritization granularity using a documented
   linear deficit formula, clearly separated from the deterministic category.
"""

from dataclasses import dataclass

from app.schemas import (
    FeatureContribution,
    RiskCategory,
    RuleEvaluation,
    XAIExplanation,
)

ATTENDANCE_THRESHOLD = 75.0
MARKS_THRESHOLD = 50.0
PROXIMITY_BUFFER = 5.0


@dataclass(frozen=True)
class ComputedMetrics:
    attendance_percentage: float
    marks_percentage: float


def compute_raw_percentages(
    total_classes_held: int,
    classes_attended: int,
    total_marks: float,
    obtained_marks: float,
) -> ComputedMetrics:
    """Compute attendance and marks percentages from raw counts with validation."""
    if total_classes_held is None or total_classes_held <= 0:
        raise ValueError("total_classes_held must be a positive integer (> 0)")
    if classes_attended is None or classes_attended < 0:
        raise ValueError("classes_attended must be >= 0")
    if classes_attended > total_classes_held:
        raise ValueError(
            f"classes_attended ({classes_attended}) cannot exceed total_classes_held ({total_classes_held})"
        )

    if total_marks is None or total_marks <= 0:
        raise ValueError("total_marks must be a positive number (> 0)")
    if obtained_marks is None or obtained_marks < 0:
        raise ValueError("obtained_marks must be >= 0")
    if obtained_marks > total_marks:
        raise ValueError(
            f"obtained_marks ({obtained_marks}) cannot exceed total_marks ({total_marks})"
        )

    attendance_pct = round((classes_attended / total_classes_held) * 100.0, 2)
    marks_pct = round((obtained_marks / total_marks) * 100.0, 2)
    return ComputedMetrics(
        attendance_percentage=attendance_pct,
        marks_percentage=marks_pct,
    )


def classify_risk(attendance_pct: float, marks_pct: float) -> RiskCategory:
    """Deterministic threshold classifier.

    - Critical Risk: attendance < 75% AND marks < 50%
    - High Risk: exactly one of attendance < 75% OR marks < 50%
    - Low Risk: attendance >= 75% AND marks >= 50%
    """
    att_below = attendance_pct < ATTENDANCE_THRESHOLD
    marks_below = marks_pct < MARKS_THRESHOLD

    if att_below and marks_below:
        return "Critical Risk"
    if att_below or marks_below:
        return "High Risk"
    return "Low Risk"


def build_xai_explanation(
    student_id: str,
    full_name: str,
    attendance_pct: float,
    marks_pct: float,
    classes_attended: int | None = None,
    total_classes_held: int | None = None,
    obtained_marks: float | None = None,
    total_marks: float | None = None,
) -> XAIExplanation:
    """Generate full deterministic XAI analysis, rule trace, deficit contributions, and interventions."""
    att_violated = attendance_pct < ATTENDANCE_THRESHOLD
    marks_violated = marks_pct < MARKS_THRESHOLD
    risk_category = classify_risk(attendance_pct, marks_pct)

    att_deficit = round(max(0.0, ATTENDANCE_THRESHOLD - attendance_pct), 2)
    att_margin = round(max(0.0, attendance_pct - ATTENDANCE_THRESHOLD), 2)
    marks_deficit = round(max(0.0, MARKS_THRESHOLD - marks_pct), 2)
    marks_margin = round(max(0.0, marks_pct - MARKS_THRESHOLD), 2)

    violated_criteria: list[str] = []
    human_reasons: list[str] = []

    if att_violated:
        violated_criteria.append(f"Attendance Below {ATTENDANCE_THRESHOLD:.0f}%")
        human_reasons.append(
            f"Attendance is {attendance_pct:.1f}%, which is {att_deficit:.1f} percentage points below the required {ATTENDANCE_THRESHOLD:.0f}% threshold."
        )

    if marks_violated:
        violated_criteria.append(f"Academic Marks Below {MARKS_THRESHOLD:.0f}%")
        human_reasons.append(
            f"Academic performance is {marks_pct:.1f}%, which is {marks_deficit:.1f} percentage points below the minimum target of {MARKS_THRESHOLD:.0f}%."
        )

    if risk_category == "Critical Risk":
        human_reasons.append(
            "The student is experiencing both attendance and academic performance concerns and has been classified as Critical Risk."
        )
        urgency_level = "Immediate Escalation (Instructor + HOD + Guardian Coordination)"
    elif risk_category == "High Risk":
        single_label = "attendance" if att_violated else "academic performance"
        human_reasons.append(
            f"The student has breached the {single_label} threshold and has been classified as High Risk."
        )
        urgency_level = "Prompt Intervention (Instructor Follow-up + Departmental Alert)"
    else:
        human_reasons.append(
            f"Attendance ({attendance_pct:.1f}% >= {ATTENDANCE_THRESHOLD:.0f}%) and academic marks ({marks_pct:.1f}% >= {MARKS_THRESHOLD:.0f}%) meet all institutional requirements; classified as Low Risk."
        )
        urgency_level = "Routine Monitoring"

    # Proximity warning for Low Risk students close to thresholds
    proximity_notes: list[str] = []
    if not att_violated and attendance_pct < ATTENDANCE_THRESHOLD + PROXIMITY_BUFFER:
        proximity_notes.append(
            f"attendance is within {att_margin:.1f} pp of the {ATTENDANCE_THRESHOLD:.0f}% floor"
        )
    if not marks_violated and marks_pct < MARKS_THRESHOLD + PROXIMITY_BUFFER:
        proximity_notes.append(
            f"academic marks are within {marks_margin:.1f} pp of the {MARKS_THRESHOLD:.0f}% floor"
        )
    proximity_warning = risk_category == "Low Risk" and len(proximity_notes) > 0
    proximity_note = (
        "Early watch advisory: " + " and ".join(proximity_notes) + "."
        if proximity_warning
        else None
    )

    # Supplementary Explainable Risk Score (0-100):
    # RiskScore = (20 if Att < 75 else 0) + (20 if Marks < 50 else 0)
    #           + 30 * (AttDeficit / 75) + 30 * (MarksDeficit / 50)
    att_violation_pts = 20.0 if att_violated else 0.0
    marks_violation_pts = 20.0 if marks_violated else 0.0
    att_deficit_pts = round(30.0 * (att_deficit / ATTENDANCE_THRESHOLD), 2)
    marks_deficit_pts = round(30.0 * (marks_deficit / MARKS_THRESHOLD), 2)

    att_total_pts = round(att_violation_pts + att_deficit_pts, 2)
    marks_total_pts = round(marks_violation_pts + marks_deficit_pts, 2)
    supplementary_risk_score = round(min(100.0, att_total_pts + marks_total_pts), 1)

    total_pts = att_total_pts + marks_total_pts
    att_share = round((att_total_pts / total_pts) * 100.0, 1) if total_pts > 0 else 0.0
    marks_share = round((marks_total_pts / total_pts) * 100.0, 1) if total_pts > 0 else 0.0

    att_raw_note = (
        f" ({classes_attended}/{total_classes_held} classes)"
        if classes_attended is not None and total_classes_held is not None
        else ""
    )
    marks_raw_note = (
        f" ({obtained_marks:g}/{total_marks:g} marks)"
        if obtained_marks is not None and total_marks is not None
        else ""
    )

    rule_trace = [
        RuleEvaluation(
            rule_id="R1_ATTENDANCE_THRESHOLD",
            condition=f"attendance_percentage < {ATTENDANCE_THRESHOLD:.0f}%",
            triggered=att_violated,
            detail=(
                f"TRIGGERED: {attendance_pct:.2f}%{att_raw_note} < {ATTENDANCE_THRESHOLD:.0f}% "
                f"(Deficit: {att_deficit:.2f} percentage points)"
                if att_violated
                else f"PASSED: {attendance_pct:.2f}%{att_raw_note} >= {ATTENDANCE_THRESHOLD:.0f}% "
                f"(Margin: +{att_margin:.2f} percentage points)"
            ),
        ),
        RuleEvaluation(
            rule_id="R2_ACADEMIC_MARKS_THRESHOLD",
            condition=f"marks_percentage < {MARKS_THRESHOLD:.0f}%",
            triggered=marks_violated,
            detail=(
                f"TRIGGERED: {marks_pct:.2f}%{marks_raw_note} < {MARKS_THRESHOLD:.0f}% "
                f"(Deficit: {marks_deficit:.2f} percentage points)"
                if marks_violated
                else f"PASSED: {marks_pct:.2f}%{marks_raw_note} >= {MARKS_THRESHOLD:.0f}% "
                f"(Margin: +{marks_margin:.2f} percentage points)"
            ),
        ),
        RuleEvaluation(
            rule_id="R3_DETERMINISTIC_RISK_TIER",
            condition="Both triggered -> Critical Risk | One triggered -> High Risk | None -> Low Risk",
            triggered=risk_category != "Low Risk",
            detail=f"RESULT: {risk_category} ({len(violated_criteria)} of 2 threshold rules violated)",
        ),
    ]

    feature_contributions = [
        FeatureContribution(
            feature="Attendance Rate",
            actual_value=attendance_pct,
            threshold_value=ATTENDANCE_THRESHOLD,
            deficit=att_deficit,
            margin=att_margin,
            violated=att_violated,
            violation_points=att_violation_pts,
            deficit_points=att_deficit_pts,
            total_points=att_total_pts,
            share_percentage=att_share,
            description=(
                f"Threshold breach (+20.0 pts) + proportional deficit 30 * ({att_deficit:.1f}/75) (+{att_deficit_pts:.1f} pts)"
                if att_violated
                else f"Within threshold (+{att_margin:.1f} pp safety margin; 0.0 risk points)"
            ),
        ),
        FeatureContribution(
            feature="Academic Marks",
            actual_value=marks_pct,
            threshold_value=MARKS_THRESHOLD,
            deficit=marks_deficit,
            margin=marks_margin,
            violated=marks_violated,
            violation_points=marks_violation_pts,
            deficit_points=marks_deficit_pts,
            total_points=marks_total_pts,
            share_percentage=marks_share,
            description=(
                f"Threshold breach (+20.0 pts) + proportional deficit 30 * ({marks_deficit:.1f}/50) (+{marks_deficit_pts:.1f} pts)"
                if marks_violated
                else f"Within threshold (+{marks_margin:.1f} pp safety margin; 0.0 risk points)"
            ),
        ),
    ]

    suggested_interventions = _generate_suggested_interventions(
        risk_category=risk_category,
        att_violated=att_violated,
        marks_violated=marks_violated,
        att_deficit=att_deficit,
        marks_deficit=marks_deficit,
        proximity_warning=proximity_warning,
    )

    return XAIExplanation(
        student_id=student_id,
        full_name=full_name,
        method="Transparent Rule-Based Threshold & Deficit Attribution (Deterministic; No ML/SHAP)",
        formula_description=(
            "RiskScore = 20*I(Att<75) + 20*I(Marks<50) + 30*(max(0, 75-Att)/75) + 30*(max(0, 50-Marks)/50). "
            "Note: RiskScore (0-100) is a supplementary prioritization index; the official Risk Category is governed strictly by the 75% attendance and 50% marks rules."
        ),
        risk_category=risk_category,
        supplementary_risk_score=supplementary_risk_score,
        proximity_warning=proximity_warning,
        proximity_note=proximity_note,
        actual_attendance=attendance_pct,
        required_attendance=ATTENDANCE_THRESHOLD,
        attendance_deficit=att_deficit,
        attendance_margin=att_margin,
        actual_marks=marks_pct,
        required_marks=MARKS_THRESHOLD,
        marks_deficit=marks_deficit,
        marks_margin=marks_margin,
        violated_criteria=violated_criteria,
        human_reasons=human_reasons,
        summary_explanation=" ".join(human_reasons),
        rule_trace=rule_trace,
        feature_contributions=feature_contributions,
        suggested_interventions=suggested_interventions,
        urgency_level=urgency_level,
    )


def _generate_suggested_interventions(
    risk_category: RiskCategory,
    att_violated: bool,
    marks_violated: bool,
    att_deficit: float,
    marks_deficit: float,
    proximity_warning: bool,
) -> list[str]:
    actions: list[str] = []

    if risk_category == "Critical Risk":
        actions.append(
            "Schedule an immediate joint academic counseling check-in with the course instructor and departmental advisor."
        )
        actions.append(
            "Coordinate formal departmental oversight (HOD notification) and initiate supportive parent/guardian outreach."
        )

    if att_violated:
        actions.append(
            "Review recent class attendance logs and reach out empathetically to identify any logistical or scheduling barriers."
        )
        if att_deficit >= 20.0:
            actions.append(
                "Establish a structured weekly attendance recovery plan with verified check-ins for upcoming lectures and labs."
            )

    if marks_violated:
        actions.append(
            "Provide targeted academic support such as instructor office hours, peer tutoring, or foundational concept review."
        )
        actions.append(
            "Break down upcoming assessments into milestone check-ins and offer formative feedback before final grading."
        )
        if marks_deficit >= 15.0:
            actions.append(
                "Recommend an individualized study plan and remedial problem-solving sessions."
            )

    if risk_category == "Low Risk":
        if proximity_warning:
            actions.append(
                "Student currently meets all thresholds but is close to a cutoff; maintain supportive check-ins during upcoming assessments."
            )
        else:
            actions.append(
                "Maintain regular academic engagement and positive reinforcement; no intervention alert required."
            )

    return actions
