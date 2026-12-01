"""
Tests against the real model. Skipped by default; run with:

    pytest -m model
"""

from pathlib import Path

import pytest

from ai.llm_service import LLMService
from core.config import CONTEXT_SIZE, MODEL_FILENAME

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / MODEL_FILENAME

pytestmark = [
    pytest.mark.model,
    pytest.mark.skipif(
        not MODEL_PATH.exists(), reason=f"{MODEL_PATH} not downloaded"
    ),
]


@pytest.fixture(scope="module")
def service():
    svc = LLMService(str(MODEL_PATH), n_ctx=CONTEXT_SIZE)
    svc.load_model()
    return svc


def ask(service, question, thinking_mode):
    service.clear_conversation()
    for kind, data in service.generate_stream(
        question, thinking_mode=thinking_mode, max_tokens=1536
    ):
        if kind == "complete":
            return data


def test_normal_mode_answers_without_thinking(service):
    result = ask(service, "What is 17 * 23? Reply with just the number.", False)

    assert result["thinking"] == ""
    assert "<think>" not in result["answer"]
    assert "391" in result["answer"]


def test_thinking_mode_produces_reasoning(service):
    result = ask(service, "What is 17 * 23? Reply with just the number.", True)

    assert result["thinking"] != ""
    assert result["thinking_tokens"] > 0
    assert "<think>" not in result["answer"]
    assert "391" in result["answer"]
