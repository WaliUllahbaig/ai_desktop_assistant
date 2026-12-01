import time

from PySide6.QtCore import Qt

import ui.main_window as main_window_module
from conftest import send_and_wait
from ui.main_window import stream_interval


def count_rows(window, table):
    return window.database.connection.execute(
        f"SELECT COUNT(*) FROM {table}"
    ).fetchone()[0]


def sidebar_ids(window):
    lst = window.chat_history_list
    return [lst.item(i).data(Qt.ItemDataRole.UserRole) for i in range(lst.count())]


def sidebar_item(window, chat_id):
    lst = window.chat_history_list
    for i in range(lst.count()):
        if lst.item(i).data(Qt.ItemDataRole.UserRole) == chat_id:
            return lst.item(i)
    raise AssertionError(f"chat {chat_id} not in sidebar")


# ---- #4: save only completed exchanges ------------------------------------


def test_successful_reply_saves_both_messages_together(qtbot, window):
    send_and_wait(qtbot, window, "Hi")

    assert count_rows(window, "chats") == 1
    assert count_rows(window, "messages") == 2
    chat_id = window.chat_manager.current_chat_id
    assert sidebar_ids(window) == [chat_id]
    assert window.chat_history_list.currentItem().text() == "💬 Hi"


def test_error_saves_nothing_and_returns_question(qtbot, window, fake_llama):
    fake_llama.error = RuntimeError("model exploded")

    send_and_wait(qtbot, window, "Will this fail?")

    assert count_rows(window, "chats") == 0
    assert count_rows(window, "messages") == 0
    assert window.user_input.toPlainText() == "Will this fail?"
    text = window.answer_output.toPlainText()
    assert "model exploded" in text
    assert "Will this fail?" not in text  # the unanswered question is removed
    assert "Error" in window.stats_label.text()
    assert window.send_button.isEnabled()


def test_stop_before_first_token_saves_nothing(qtbot, window, llm_service, fake_llama):
    fake_llama.on_chunk = lambda index: llm_service.stop_generation()

    send_and_wait(qtbot, window, "Never mind")

    assert count_rows(window, "messages") == 0
    assert window.stats_label.text() == "⛔ Stopped, nothing saved"
    assert window.user_input.toPlainText() == "Never mind"
    assert llm_service.conversation_history == []


# ---- #8: stopped status survives ------------------------------------------


def test_stop_mid_answer_saves_partial_and_says_stopped(
    qtbot, window, llm_service, fake_llama
):
    fake_llama.chunks = ["Partial", " answer", " never finished"]
    fake_llama.on_chunk = (
        lambda index: llm_service.stop_generation() if index == 2 else None
    )

    send_and_wait(qtbot, window, "Long question")

    assert window.stats_label.text().startswith("⛔ Stopped · Input:")
    saved = window.database.get_messages(window.chat_manager.current_chat_id)
    assert saved[1]["content"] == "Partial answer"


# ---- #5: a real transcript ------------------------------------------------


def test_second_message_keeps_first_exchange_visible(qtbot, window, fake_llama):
    send_and_wait(qtbot, window, "First question")
    fake_llama.chunks = ["Second", " reply"]
    send_and_wait(qtbot, window, "Second question")

    text = window.answer_output.toPlainText()
    for expected in ("First question", "Hello there!", "Second question", "Second reply"):
        assert expected in text

    # Both exchanges went into the same chat.
    assert count_rows(window, "chats") == 1
    assert count_rows(window, "messages") == 4


def test_loading_a_chat_shows_everything_and_restores_memory(
    qtbot, window, llm_service, fake_llama
):
    send_and_wait(qtbot, window, "Question one")
    chat_id = window.chat_manager.current_chat_id
    window.new_chat()
    assert window.answer_output.toPlainText().strip() == ""

    window.load_chat_session(sidebar_item(window, chat_id))

    assert "Question one" in window.answer_output.toPlainText()
    assert "Hello there!" in window.answer_output.toPlainText()
    assert llm_service.conversation_history == [
        {"role": "user", "content": "Question one"},
        {"role": "assistant", "content": "Hello there!"},
    ]
    assert window.stats_label.text().startswith("Input:")


def test_thinking_goes_to_its_own_panel(qtbot, window, fake_llama):
    window.thinking_mode.setChecked(True)
    fake_llama.chunks = ["<think>", "Let me think.", "</think>", "\n\nDone."]

    send_and_wait(qtbot, window, "Think about it")

    assert window.thinking_output.toPlainText() == "Let me think."
    answer = window.answer_output.toPlainText()
    assert "Done." in answer
    assert "think" not in answer.replace("Think about it", "")
    assert fake_llama.calls[-1]["messages"][-1]["content"].endswith("/think")


# ---- #6: sidebar order ----------------------------------------------------


def test_continued_chat_moves_to_top_of_sidebar(qtbot, window):
    send_and_wait(qtbot, window, "Older chat")
    older = window.chat_manager.current_chat_id
    window.new_chat()
    send_and_wait(qtbot, window, "Newer chat")
    newer = window.chat_manager.current_chat_id
    assert sidebar_ids(window) == [newer, older]

    # Make the timestamps differ so the order isn't decided by id.
    window.database.connection.execute(
        "UPDATE chats SET updated_at = '2020-01-01 00:00:00'"
    )
    window.load_chat_session(sidebar_item(window, older))
    send_and_wait(qtbot, window, "Back to the older chat")

    assert sidebar_ids(window) == [older, newer]
    assert window.chat_history_list.currentItem().data(Qt.ItemDataRole.UserRole) == older


# ---- #7 and #14c: confirmations and delete --------------------------------


def test_clear_history_asks_first(qtbot, window, monkeypatch):
    send_and_wait(qtbot, window, "Keep me")

    monkeypatch.setattr(window, "confirm", lambda *args: False)
    window.clear_all_history()
    assert count_rows(window, "chats") == 1

    monkeypatch.setattr(window, "confirm", lambda *args: True)
    window.clear_all_history()
    assert count_rows(window, "chats") == 0
    assert window.chat_history_list.count() == 0
    assert window.answer_output.toPlainText().strip() == ""


def test_delete_current_chat(qtbot, window, monkeypatch):
    send_and_wait(qtbot, window, "Delete me")
    chat_id = window.chat_manager.current_chat_id

    monkeypatch.setattr(window, "confirm", lambda *args: True)
    window.delete_chat_item(sidebar_item(window, chat_id))

    assert count_rows(window, "messages") == 0
    assert window.chat_history_list.count() == 0
    assert window.chat_manager.current_chat_id is None
    assert window.answer_output.toPlainText().strip() == ""


def test_clear_button_is_gone(window):
    assert not hasattr(window, "clear_button")


def test_controls_locked_while_generating(qtbot, window, fake_llama):
    states = []
    fake_llama.on_chunk = lambda index: states.append(
        (window.new_chat_button.isEnabled(), window.chat_history_list.isEnabled())
    )

    send_and_wait(qtbot, window, "Hi")

    assert states and all(state == (False, False) for state in states)
    assert window.new_chat_button.isEnabled()
    assert window.stop_button.isEnabled() is False


# ---- #12: streaming performance -------------------------------------------


def test_stream_interval_grows_with_answer_length():
    assert stream_interval(0) == 75
    assert stream_interval(5000) == 150
    assert stream_interval(20000) == 300


def test_long_stream_only_renders_the_new_reply(qtbot, window, fake_llama, monkeypatch):
    fake_llama.chunks = ["OLDMESSAGE earlier reply"]
    send_and_wait(qtbot, window, "first")

    rendered = []
    real_render = main_window_module.render_markdown

    def recording_render(text):
        rendered.append(text)
        return real_render(text)

    monkeypatch.setattr(main_window_module, "render_markdown", recording_render)

    # ~20,000 characters of Markdown, streamed slowly enough that
    # the timer redraws many times.
    line = "- item with **bold** and `code` text in a list\n"
    fake_llama.chunks = [line] * 420
    fake_llama.on_chunk = lambda index: time.sleep(0.003)

    started = time.perf_counter()
    send_and_wait(qtbot, window, "second", timeout=20000)
    elapsed = time.perf_counter() - started

    assert len(rendered) > 3  # it really did redraw while streaming
    assert not any("OLDMESSAGE" in text for text in rendered)
    assert elapsed < 10
    assert window.markdown_timer.interval() == 300
