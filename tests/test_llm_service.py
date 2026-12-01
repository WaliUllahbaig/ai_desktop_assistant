import pytest

from ai.llm_service import LLMService


def run(service, message, thinking_mode=False, **kwargs):
    """Consume generate_stream; return (raw pieces, complete result)."""
    raw, result = [], None
    for kind, data in service.generate_stream(
        message, thinking_mode=thinking_mode, **kwargs
    ):
        if kind == "raw":
            raw.append(data)
        elif kind == "complete":
            result = data
    return raw, result


def last_call(fake_llama):
    return fake_llama.calls[-1]


def test_no_think_switch_sent_but_history_stays_clean(llm_service, fake_llama):
    run(llm_service, "Hi", thinking_mode=False)

    sent_user = last_call(fake_llama)["messages"][-1]
    assert sent_user == {"role": "user", "content": "Hi /no_think"}
    assert llm_service.conversation_history[0] == {"role": "user", "content": "Hi"}


def test_think_switch_and_sampling_per_mode(llm_service, fake_llama):
    run(llm_service, "Hi", thinking_mode=True)
    call = last_call(fake_llama)
    assert call["messages"][-1]["content"] == "Hi /think"
    assert call["temperature"] == 0.6
    assert call["top_p"] == 0.95
    assert call["top_k"] == 20

    run(llm_service, "Again", thinking_mode=False)
    call = last_call(fake_llama)
    assert call["temperature"] == 0.7
    assert call["top_p"] == 0.8


def test_temperature_override(llm_service, fake_llama):
    run(llm_service, "Hi", temperature=0.1)
    assert last_call(fake_llama)["temperature"] == 0.1


def test_system_prompt_does_not_ask_for_reasoning(llm_service, fake_llama):
    run(llm_service, "Hi")
    system = last_call(fake_llama)["messages"][0]["content"].lower()
    assert "reasoning" not in system
    assert "think" not in system


def test_thinking_and_answer_are_separated(llm_service, fake_llama):
    fake_llama.chunks = ["<think>", "two plus two", "</think>", "\n\nIt is 4."]

    raw, result = run(llm_service, "2+2?", thinking_mode=True)

    assert "".join(raw).startswith("<think>")
    assert result["thinking"] == "two plus two"
    assert result["answer"] == "It is 4."
    assert result["thinking_tokens"] == 3  # FakeLlama: one token per word
    assert result["answer_tokens"] == 3
    assert result["stopped"] is False
    # Only the answer is remembered, never the reasoning.
    assert llm_service.conversation_history[-1]["content"] == "It is 4."


def test_empty_answer_is_not_added_to_history(llm_service, fake_llama):
    fake_llama.chunks = ["<think>", "hmm"]  # stopped while thinking

    _, result = run(llm_service, "Hi")

    assert result["answer"] == ""
    assert result["thinking"] == "hmm"
    assert llm_service.conversation_history == []


def test_stop_flag_ends_stream(llm_service, fake_llama):
    fake_llama.chunks = ["one ", "two ", "three"]

    def stop_after_first(index):
        if index == 1:
            llm_service.stop_generation()

    fake_llama.on_chunk = stop_after_first

    raw, result = run(llm_service, "count")

    assert raw == ["one "]
    assert result["stopped"] is True
    assert result["answer"] == "one"


def test_stop_flag_is_reset_for_next_message(llm_service, fake_llama):
    llm_service.stop_generation()
    _, result = run(llm_service, "Hi")
    assert result["stopped"] is False
    assert result["answer"] == "Hello there!"


def test_model_error_propagates(llm_service, fake_llama):
    fake_llama.error = RuntimeError("boom")
    with pytest.raises(RuntimeError, match="boom"):
        run(llm_service, "Hi")


def test_not_loaded_raises():
    service = LLMService("missing.gguf", n_threads=1)
    with pytest.raises(RuntimeError, match="not loaded"):
        run(service, "Hi")


def test_load_model_missing_file_raises(tmp_path):
    service = LLMService(str(tmp_path / "missing.gguf"), n_threads=1)
    with pytest.raises(FileNotFoundError):
        service.load_model()


def test_too_long_message_raises(llm_service):
    huge = "word " * 5000  # n_ctx is 2048 in the fixture
    with pytest.raises(ValueError, match="too long"):
        run(llm_service, huge)


def test_old_history_is_trimmed_to_fit(llm_service, fake_llama):
    # 10 exchanges of ~300 words each cannot fit in 2048 tokens.
    for i in range(10):
        llm_service.conversation_history += [
            {"role": "user", "content": f"question {i} " + "x " * 300},
            {"role": "assistant", "content": f"answer {i} " + "y " * 300},
        ]

    _, result = run(llm_service, "latest")

    history = llm_service.conversation_history
    sent = last_call(fake_llama)["messages"]
    # Oldest exchanges were dropped, newest kept, pairs intact.
    assert len(history) < 22
    assert history[-1]["content"] == "Hello there!"
    assert sent[1]["role"] == "user"
    assert "question 9" in sent[-3]["content"]
    assert "answer 9" in sent[-2]["content"]
    assert result["input_tokens"] + last_call(fake_llama)["max_tokens"] <= 2048
