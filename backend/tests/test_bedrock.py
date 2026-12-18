import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.genai_service import BedrockProvider, resolve_provider, test_provider_connection as provider_connection_test
from app.services.settings_service import RuntimeConfig


def cfg(**overrides):
    values = dict(llm_provider='bedrock', gemini_api_key='', gemini_model='gemini', openai_api_key='', openai_base_url='', openai_model='', ollama_base_url='', ollama_model='', bedrock_region='eu-west-1', bedrock_model='amazon.test-model', smtp_enabled=False, smtp_host='', smtp_port=587, smtp_username='', smtp_password='', smtp_use_tls=True, smtp_from_email='', smtp_from_name='')
    values.update(overrides)
    return RuntimeConfig(**values)


class FakeClient:
    def converse(self, **kwargs):
        assert kwargs['modelId'] == 'amazon.test-model'
        return {'output': {'message': {'content': [{'text': '{"subject":"S","body":"B"}'}]}}}


def test_bedrock_provider_selection_and_mocked_generation(monkeypatch):
    provider = resolve_provider(cfg())
    assert isinstance(provider, BedrockProvider)
    monkeypatch.setattr(BedrockProvider, '_client', lambda self: FakeClient())
    result = provider.generate_email('instructor', {'full_name': 'Test', 'student_id': 'T1', 'attendance_percentage': 80, 'required_attendance_percentage': 75, 'marks_percentage': 80, 'required_marks_percentage': 50, 'risk_category': 'Low Risk', 'course': 'C', 'program_class': 'P', 'semester': '1', 'department': 'D', 'deterministic_reasons': [], 'suggested_supportive_interventions': [], 'urgency_level': 'Routine', 'instructor_name': 'I', 'total_classes_held': 1, 'classes_attended': 1, 'obtained_marks': 1, 'total_marks': 1, 'last_assessment_date': '2026-01-01', 'violated_criteria': [], 'hod_name': 'H', 'parent_name': 'P'})
    assert result.provider_used == 'bedrock'


def test_bedrock_connection_uses_region_and_model(monkeypatch):
    monkeypatch.setattr(BedrockProvider, '_client', lambda self: FakeClient())
    result = provider_connection_test(cfg())
    assert result['ok'] is True
    assert result['provider'] == 'bedrock'


def test_bedrock_missing_model_is_safe():
    try:
        provider_connection_test(cfg(bedrock_model=''))
    except ValueError as exc:
        assert 'model ID' in str(exc)
    else:
        raise AssertionError('missing model should fail safely')
