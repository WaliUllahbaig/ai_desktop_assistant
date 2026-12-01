from conftest import send_and_wait


def test_window_starts_with_empty_history(window):
    assert window.chat_history_list.count() == 0
    assert window.send_button.isEnabled()


def test_send_message_streams_reply(qtbot, window):
    send_and_wait(qtbot, window, "Hi")

    assert "Hello there!" in window.answer_output.toPlainText()
    assert window.chat_history_list.count() == 1


def test_default_thread_count_is_half_the_logical_cores(monkeypatch):
    from ai import llm_service

    monkeypatch.setattr(llm_service.os, "cpu_count", lambda: 12)
    assert llm_service.default_thread_count() == 6

    monkeypatch.setattr(llm_service.os, "cpu_count", lambda: None)
    assert llm_service.default_thread_count() == 2

    monkeypatch.setattr(llm_service.os, "cpu_count", lambda: 1)
    assert llm_service.default_thread_count() == 1
