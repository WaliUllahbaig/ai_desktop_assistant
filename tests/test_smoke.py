from conftest import send_and_wait


def test_window_starts_with_empty_history(window):
    assert window.chat_history_list.count() == 0
    assert window.send_button.isEnabled()


def test_send_message_streams_reply(qtbot, window):
    send_and_wait(qtbot, window, "Hi")

    assert "Hello there!" in window.answer_output.toPlainText()
    assert window.chat_history_list.count() == 1
