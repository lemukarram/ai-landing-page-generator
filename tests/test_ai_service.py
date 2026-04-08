import pytest
from ai_service import AIResponse

def test_ai_response_validation():
    # Test valid response
    valid_data = {
        "thought": "I will build a hero section.",
        "html_artifact": "<div>Hero</div>",
        "needs_interrupt": False,
        "is_review_phase": True,
        "critical_score": 85,
        "analysis_feedback": "Good but could use more contrast."
    }
    response = AIResponse(**valid_data)
    assert response.critical_score == 85
    assert response.needs_interrupt is False

def test_ai_response_missing_fields():
    # Test missing mandatory fields
    invalid_data = {
        "thought": "Missing stuff"
    }
    with pytest.raises(ValueError):
        AIResponse(**invalid_data)

def test_ai_response_types():
    # Test type coercion/validation
    data = {
        "thought": "Testing types",
        "needs_interrupt": "False", # Should be coerced to bool by pydantic
        "is_review_phase": 0,       # Should be coerced to bool
        "critical_score": "90",     # Should be coerced to int
    }
    response = AIResponse(**data)
    assert response.needs_interrupt is False
    assert response.is_review_phase is False
    assert response.critical_score == 90
