"""Provider-independent Generative AI Communication Service.

Supports:
- Gemini API (Google Generative Language REST API)
- OpenAI-compatible APIs (OpenAI, OpenRouter, vLLM, LM Studio, Azure OpenAI)
- Local Ollama API
- Deterministic Template Fallback (always succeeds, even offline or without API keys)

Anti-Hallucination & Grounding Guardrails:
1. Only structured student facts and deterministic XAI analysis are supplied to the LLM.
2. Explicit system instructions prohibit inventing grades, attendance, medical/family reasons,
   behavioral claims, causes of absenteeism, or student intentions.
3. Any runtime/network/API error falls back cleanly to the deterministic template provider,
   recording provider_used='template_fallback' and never crashing the application.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
import json
import re
import httpx

from app.models import Student
from app.schemas import StakeholderType, XAIExplanation
from app.services.settings_service import RuntimeConfig


@dataclass
class GeneratedCommunication:
    subject: str
    body: str
    provider_used: str
    model_used: str
    fallback_reason: str | None = None


SYSTEM_GUARDRAIL_PROMPT = """You are an academic communication assistant for an Academy Student Early Warning System.

STRICT FACTUAL GROUNDING RULES:
1. Use ONLY the structured student facts and deterministic risk analysis provided in the user prompt.
2. NEVER invent or assume:
   - Additional student records, attendance counts, or marks
   - Behavioral issues, disciplinary history, or attitude problems
   - Medical conditions, mental health details, or family circumstances
   - Specific causes of absenteeism or low marks
   - Student intentions or motivation
3. Clearly frame recommendations as general supportive academic steps, never accusations or punitive threats.
4. Keep the exact numeric attendance percentage, marks percentage, thresholds (75% attendance, 50% marks), and risk classification consistent with the supplied JSON facts.
5. Output ONLY a valid JSON object with two string keys: "subject" and "body". Do not wrap in markdown fences or add extra commentary."""


STAKEHOLDER_INSTRUCTIONS: dict[StakeholderType, str] = {
    "instructor": (
        "Stakeholder: Course Instructor.\n"
        "Tone: Professional, actionable, academic, collaborative.\n"
        "Purpose: Alert the instructor about the student's academic risk, explain the exact deterministic risk factors "
        "using the supplied attendance and marks metrics, suggest appropriate supportive academic interventions, "
        "recommend scheduling a supportive 1-on-1 check-in, and ask the instructor to monitor upcoming attendance and assessments."
    ),
    "hod": (
        "Stakeholder: Head of Department (HOD).\n"
        "Tone: Formal, concise, analytical, administrative.\n"
        "Purpose: Report the student academic risk case for formal departmental records, summarize the deterministic risk "
        "classification and violated criteria, include student/course/instructor details, attendance %, marks %, intervention urgency, "
        "and recommend departmental intervention. For Critical Risk students, explicitly recommend coordinated action between the "
        "course instructor and department."
    ),
    "parent": (
        "Stakeholder: Father / Parent / Guardian.\n"
        "Tone: Respectful, empathetic, supportive, clear, non-technical, and non-accusatory.\n"
        "Purpose: Inform the parent/guardian gently about the student's current attendance and academic progress compared to "
        "the academy's 75% attendance and 50% academic targets, avoid technical jargon or blame, encourage constructive conversation "
        "at home about study routine and attendance, and warmly invite a supportive discussion with the instructor/academy."
    ),
}


def build_fact_snapshot(student: Student, xai: XAIExplanation) -> dict:
    """Minimal, strictly verified factual payload passed to the LLM."""
    return {
        "student_id": student.student_id,
        "full_name": student.full_name,
        "department": student.department,
        "program_class": student.program_class,
        "semester": student.semester,
        "course": student.course,
        "last_assessment_date": student.last_assessment_date,
        "instructor_name": student.instructor_name,
        "hod_name": student.hod_name,
        "parent_name": student.parent_name,
        "classes_attended": student.classes_attended,
        "total_classes_held": student.total_classes_held,
        "attendance_percentage": round(student.attendance_percentage, 1),
        "required_attendance_percentage": xai.required_attendance,
        "attendance_deficit_percentage_points": xai.attendance_deficit,
        "obtained_marks": student.obtained_marks,
        "total_marks": student.total_marks,
        "marks_percentage": round(student.marks_percentage, 1),
        "required_marks_percentage": xai.required_marks,
        "marks_deficit_percentage_points": xai.marks_deficit,
        "risk_category": xai.risk_category,
        "supplementary_risk_score_out_of_100": xai.supplementary_risk_score,
        "violated_criteria": xai.violated_criteria,
        "deterministic_reasons": xai.human_reasons,
        "urgency_level": xai.urgency_level,
        "suggested_supportive_interventions": xai.suggested_interventions,
    }


def _build_user_prompt(stakeholder_type: StakeholderType, facts: dict) -> str:
    return (
        f"{STAKEHOLDER_INSTRUCTIONS[stakeholder_type]}\n\n"
        "VERIFIED STUDENT & XAI FACTS (JSON):\n"
        f"{json.dumps(facts, indent=2)}\n\n"
        "Generate a complete, ready-to-send email JSON object with keys \"subject\" and \"body\"."
    )


def _extract_json_subject_body(raw_text: str) -> tuple[str, str]:
    cleaned = raw_text.strip()
    # Strip optional markdown code fences
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"(\{.*\})", cleaned, flags=re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(1)

    parsed = json.loads(cleaned)
    subject = str(parsed.get("subject", "")).strip()
    body = str(parsed.get("body", "")).strip()
    if not subject or not body:
        raise ValueError("LLM response JSON missing non-empty 'subject' or 'body'")
    return subject, body


class LLMProvider(ABC):
    provider_name: str

    @abstractmethod
    def generate_email(
        self,
        stakeholder_type: StakeholderType,
        facts: dict,
    ) -> GeneratedCommunication:
        raise NotImplementedError


class TemplateFallbackProvider(LLMProvider):
    provider_name = "template_fallback"

    def __init__(self, fallback_reason: str | None = None):
        self.fallback_reason = fallback_reason

    def generate_email(
        self,
        stakeholder_type: StakeholderType,
        facts: dict,
    ) -> GeneratedCommunication:
        name = facts["full_name"]
        sid = facts["student_id"]
        att = facts["attendance_percentage"]
        req_att = facts["required_attendance_percentage"]
        marks = facts["marks_percentage"]
        req_marks = facts["required_marks_percentage"]
        risk = facts["risk_category"]
        course = facts["course"]
        program_class = facts["program_class"]
        semester = facts["semester"]
        department = facts["department"]
        reasons = facts["deterministic_reasons"]
        interventions = facts["suggested_supportive_interventions"]
        urgency = facts["urgency_level"]

        if stakeholder_type == "instructor":
            subject = f"Early Warning Alert – Student Academic Risk: {name} ({sid})"
            reason_lines = "\n".join(f"- {r}" for r in reasons)
            action_lines = "\n".join(f"- {a}" for a in interventions)
            body = (
                f"Dear {facts['instructor_name']},\n\n"
                f"The Early Warning System has identified {name} (Student ID: {sid}, {program_class} – {semester}, Course: {course}) "
                f"as requiring timely academic support.\n\n"
                f"Current Verified Indicators:\n"
                f"- Attendance: {att:.1f}% ({facts['classes_attended']}/{facts['total_classes_held']} classes; Required: {req_att:.0f}%)\n"
                f"- Academic Marks: {marks:.1f}% ({facts['obtained_marks']:g}/{facts['total_marks']:g}; Target: {req_marks:.0f}%)\n"
                f"- Risk Classification: {risk}\n"
                f"- Last Assessment Date: {facts['last_assessment_date']}\n\n"
                f"Risk Explanation:\n{reason_lines}\n\n"
                f"Recommended Supportive Actions:\n{action_lines}\n\n"
                f"Please consider scheduling a supportive check-in with {name} and monitoring attendance and upcoming coursework.\n\n"
                f"This alert is generated strictly from verified academic indicators to enable early, supportive intervention.\n\n"
                f"Regards,\n"
                f"Academy Early Warning System"
            )
        elif stakeholder_type == "hod":
            subject = f"Departmental Academic Risk Brief [{risk}] – {name} ({sid})"
            violated_str = ", ".join(facts["violated_criteria"]) if facts["violated_criteria"] else "None"
            reason_lines = "\n".join(f"- {r}" for r in reasons)
            escalation_note = (
                "Coordinated intervention between the Course Instructor and Department is recommended due to concurrent attendance and academic threshold breaches."
                if risk == "Critical Risk"
                else "Course-level intervention has been initiated with departmental visibility for timely follow-up."
            )
            action_lines = "\n".join(f"- {a}" for a in interventions)
            body = (
                f"Dear {facts['hod_name']},\n\n"
                f"Please find below an official Early Warning System case summary for departmental review and record-keeping.\n\n"
                f"Student & Course Details:\n"
                f"- Student: {name} ({sid})\n"
                f"- Department / Program: {department} | {program_class} ({semester})\n"
                f"- Course: {course}\n"
                f"- Course Instructor: {facts['instructor_name']}\n"
                f"- Assessment Date: {facts['last_assessment_date']}\n\n"
                f"Quantitative Risk Summary:\n"
                f"- Attendance Percentage: {att:.1f}% (Minimum Required: {req_att:.0f}%)\n"
                f"- Academic Marks Percentage: {marks:.1f}% (Minimum Target: {req_marks:.0f}%)\n"
                f"- Deterministic Risk Category: {risk}\n"
                f"- Violated Criteria: {violated_str}\n"
                f"- Intervention Urgency: {urgency}\n\n"
                f"Analytical Explanation:\n{reason_lines}\n\n"
                f"Departmental Recommendation:\n"
                f"{escalation_note}\n"
                f"{action_lines}\n\n"
                f"Respectfully,\n"
                f"Academy Early Warning System"
            )
        else:  # parent
            subject = f"Academic Progress Update – {name}"
            att_sentence = (
                f"{name}'s current attendance is {att:.1f}%, while the academy expects at least {req_att:.0f}% attendance."
                if att < req_att
                else f"{name}'s current attendance is {att:.1f}%, which meets the academy's {req_att:.0f}% requirement."
            )
            marks_sentence = (
                f"Recent academic marks are {marks:.1f}%, compared to our minimum target of {req_marks:.0f}%."
                if marks < req_marks
                else f"Recent academic marks are {marks:.1f}%, which meets our {req_marks:.0f}% target."
            )
            body = (
                f"Dear {facts['parent_name']},\n\n"
                f"We hope this message finds you well.\n\n"
                f"We are writing to share a proactive update on {name}'s progress in {course} ({program_class}, {semester}) "
                f"as of {facts['last_assessment_date']}. {att_sentence} {marks_sentence}\n\n"
                f"We are reaching out early because we value working together as partners in {name}'s education. "
                f"There are no assumptions being made about why these numbers are below our target, and our goal is solely "
                f"to offer timely academic guidance and encouragement.\n\n"
                f"We kindly encourage you to have a supportive conversation with {name} regarding daily attendance and study routine, "
                f"and to encourage connecting with {facts['instructor_name']} during office hours for extra academic support.\n\n"
                f"If you would like to arrange a brief conversation with the instructor or department advisor to discuss how we can best "
                f"support {name}, please reply to this message or contact the department office.\n\n"
                f"Warm regards,\n"
                f"Academy Early Warning System\n"
                f"{department}"
            )

        return GeneratedCommunication(
            subject=subject,
            body=body,
            provider_used="template_fallback",
            model_used="deterministic-template-v1",
            fallback_reason=self.fallback_reason,
        )


class GeminiProvider(LLMProvider):
    provider_name = "gemini"

    def __init__(self, api_key: str, model: str):
        self.api_key = api_key.strip()
        self.model = model.strip() or "gemini-2.0-flash"

    def generate_email(
        self,
        stakeholder_type: StakeholderType,
        facts: dict,
    ) -> GeneratedCommunication:
        if not self.api_key:
            raise ValueError("Gemini API key is not configured")

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        payload = {
            "systemInstruction": {"parts": [{"text": SYSTEM_GUARDRAIL_PROMPT}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": _build_user_prompt(stakeholder_type, facts)}],
                }
            ],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()

        candidates = data.get("candidates") or []
        if not candidates:
            raise ValueError("Gemini API returned no candidates")
        text = candidates[0]["content"]["parts"][0]["text"]
        subject, body = _extract_json_subject_body(text)
        return GeneratedCommunication(
            subject=subject,
            body=body,
            provider_used=self.provider_name,
            model_used=self.model,
        )


class OpenAICompatibleProvider(LLMProvider):
    provider_name = "openai"

    def __init__(self, api_key: str, base_url: str, model: str):
        self.api_key = api_key.strip()
        self.base_url = (base_url.strip() or "https://api.openai.com/v1").rstrip("/")
        self.model = model.strip() or "gpt-4o-mini"

    def generate_email(
        self,
        stakeholder_type: StakeholderType,
        facts: dict,
    ) -> GeneratedCommunication:
        if not self.api_key:
            raise ValueError("OpenAI-compatible API key is not configured")

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": SYSTEM_GUARDRAIL_PROMPT},
                {"role": "user", "content": _build_user_prompt(stakeholder_type, facts)},
            ],
        }
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

        text = data["choices"][0]["message"]["content"]
        subject, body = _extract_json_subject_body(text)
        return GeneratedCommunication(
            subject=subject,
            body=body,
            provider_used=self.provider_name,
            model_used=self.model,
        )


class OllamaProvider(LLMProvider):
    provider_name = "ollama"

    def __init__(self, base_url: str, model: str):
        self.base_url = (base_url.strip() or "http://localhost:11434").rstrip("/")
        self.model = model.strip() or "llama3.1"

    def generate_email(
        self,
        stakeholder_type: StakeholderType,
        facts: dict,
    ) -> GeneratedCommunication:
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.2},
            "messages": [
                {"role": "system", "content": SYSTEM_GUARDRAIL_PROMPT},
                {"role": "user", "content": _build_user_prompt(stakeholder_type, facts)},
            ],
        }
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()

        text = data["message"]["content"]
        subject, body = _extract_json_subject_body(text)
        return GeneratedCommunication(
            subject=subject,
            body=body,
            provider_used=self.provider_name,
            model_used=self.model,
        )


class BedrockProvider(LLMProvider):
    provider_name = "bedrock"

    def __init__(self, region: str, model: str):
        self.region = region.strip() or "us-east-1"
        self.model = model.strip()

    def _client(self):
        try:
            import boto3
        except ImportError as exc:
            raise ValueError("AWS Bedrock support is not installed") from exc
        return boto3.client("bedrock-runtime", region_name=self.region)

    def generate_email(self, stakeholder_type: StakeholderType, facts: dict) -> GeneratedCommunication:
        if not self.model:
            raise ValueError("Bedrock model ID is not configured")
        response = self._client().converse(
            modelId=self.model,
            system=[{"text": SYSTEM_GUARDRAIL_PROMPT}],
            messages=[{"role": "user", "content": [{"text": _build_user_prompt(stakeholder_type, facts)}]}],
            inferenceConfig={"temperature": 0.2, "maxTokens": 1200},
        )
        text = response["output"]["message"]["content"][0]["text"]
        subject, body = _extract_json_subject_body(text)
        return GeneratedCommunication(subject=subject, body=body, provider_used=self.provider_name, model_used=self.model)


def resolve_provider(cfg: RuntimeConfig) -> LLMProvider:
    if cfg.llm_provider == "gemini" and cfg.gemini_api_key.strip():
        return GeminiProvider(api_key=cfg.gemini_api_key, model=cfg.gemini_model)
    if cfg.llm_provider == "openai" and cfg.openai_api_key.strip():
        return OpenAICompatibleProvider(
            api_key=cfg.openai_api_key,
            base_url=cfg.openai_base_url,
            model=cfg.openai_model,
        )
    if cfg.llm_provider == "ollama":
        return OllamaProvider(base_url=cfg.ollama_base_url, model=cfg.ollama_model)
    if cfg.llm_provider == "bedrock":
        return BedrockProvider(region=cfg.bedrock_region, model=cfg.bedrock_model)
    reason = (
        None
        if cfg.llm_provider == "template"
        else f"{cfg.llm_provider} API key/endpoint not configured; used deterministic template fallback"
    )
    return TemplateFallbackProvider(fallback_reason=reason)


def test_provider_connection(cfg: RuntimeConfig) -> dict[str, str | bool | None]:
    """Perform a small server-side connectivity check without exposing secrets."""
    provider = cfg.llm_provider
    if provider == "template":
        return {"ok": True, "provider": "template", "model": "deterministic-template-v1", "message": "Deterministic template provider is available."}
    if provider == "openai":
        if not cfg.openai_api_key.strip():
            raise ValueError("OpenAI-compatible API key is not configured")
        url = f"{cfg.openai_base_url.rstrip('/')}/chat/completions"
        payload = {"model": cfg.openai_model, "messages": [{"role": "user", "content": "Reply with exactly: CONNECTION_OK"}], "max_tokens": 8, "temperature": 0}
        with httpx.Client(timeout=10.0) as client:
            response = client.post(url, headers={"Authorization": f"Bearer {cfg.openai_api_key}", "Content-Type": "application/json"}, json=payload)
            response.raise_for_status()
        return {"ok": True, "provider": "openai", "model": cfg.openai_model, "message": "OpenAI-compatible provider connection successful."}
    if provider == "gemini":
        if not cfg.gemini_api_key.strip():
            raise ValueError("Gemini API key is not configured")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{cfg.gemini_model}:generateContent"
        with httpx.Client(timeout=10.0) as client:
            response = client.post(url, params={"key": cfg.gemini_api_key}, json={"contents": [{"parts": [{"text": "Reply with exactly: CONNECTION_OK"}]}], "generationConfig": {"maxOutputTokens": 8}})
            response.raise_for_status()
        return {"ok": True, "provider": "gemini", "model": cfg.gemini_model, "message": "Gemini provider connection successful."}
    if provider == "bedrock":
        if not cfg.bedrock_model.strip():
            raise ValueError("Bedrock model ID is not configured")
        response = BedrockProvider(cfg.bedrock_region, cfg.bedrock_model)._client().converse(
            modelId=cfg.bedrock_model,
            messages=[{"role": "user", "content": [{"text": "Reply with exactly: CONNECTION_OK"}]}],
            inferenceConfig={"maxTokens": 8, "temperature": 0},
        )
        if not response.get("output", {}).get("message", {}).get("content"):
            raise ValueError("Bedrock returned an invalid response")
        return {"ok": True, "provider": "bedrock", "model": cfg.bedrock_model, "message": "Amazon Bedrock connection successful."}
    with httpx.Client(timeout=10.0) as client:
        response = client.post(f"{cfg.ollama_base_url.rstrip('/')}/api/chat", json={"model": cfg.ollama_model, "stream": False, "messages": [{"role": "user", "content": "Reply with exactly: CONNECTION_OK"}]})
        response.raise_for_status()
    return {"ok": True, "provider": "ollama", "model": cfg.ollama_model, "message": "Ollama provider connection successful."}


def generate_stakeholder_communication(
    student: Student,
    xai: XAIExplanation,
    stakeholder_type: StakeholderType,
    cfg: RuntimeConfig,
) -> tuple[GeneratedCommunication, dict]:
    """Generate a single stakeholder communication with safe fallback on any LLM failure."""
    facts = build_fact_snapshot(student, xai)
    provider = resolve_provider(cfg)

    try:
        result = provider.generate_email(stakeholder_type, facts)
        return result, facts
    except Exception as exc:
        fallback = TemplateFallbackProvider(
            fallback_reason=f"{provider.provider_name} unavailable ({exc}); safely fell back to deterministic template"
        )
        return fallback.generate_email(stakeholder_type, facts), facts
