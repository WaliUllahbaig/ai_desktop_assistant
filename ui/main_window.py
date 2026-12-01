import html
import sqlite3
from pathlib import Path

import markdown
from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ai.database import ChatDatabase
from ai.llm_service import LLMService
from ai.thinking import split_thinking
from core import paths
from core.chat_manager import ChatManager
from core.config import APP_NAME, CONTEXT_SIZE
from ui.styles import APP_STYLE

MARKDOWN_EXTENSIONS = ["extra", "fenced_code", "tables"]

# While a reply streams, it is re-rendered on a timer. Long replies
# cost more to render, so they are refreshed less often.
# (minimum answer length in characters, refresh interval in ms)
STREAM_INTERVALS = ((12000, 300), (4000, 150), (0, 75))


def render_markdown(text: str) -> str:
    return markdown.markdown(text, extensions=MARKDOWN_EXTENSIONS)


def user_block(question: str) -> str:
    return f"<h3>👤 You</h3>{render_markdown(question)}"


def assistant_block(body_html: str) -> str:
    return f"<h3>✨ AI</h3>{body_html}"


def stream_interval(answer_length: int) -> int:
    for min_length, interval in STREAM_INTERVALS:
        if answer_length >= min_length:
            return interval
    return STREAM_INTERVALS[-1][1]


def format_stats(
    input_tokens=0,
    thinking_tokens=0,
    answer_tokens=0,
    total_tokens=0,
    seconds=0.0,
    speed=0.0,
) -> str:
    return (
        f"Input: {input_tokens}  |  "
        f"Thinking: {thinking_tokens}  |  "
        f"Answer: {answer_tokens}  |  "
        f"Total: {total_tokens}  |  "
        f"Time: {seconds:.2f}s  |  "
        f"Speed: {speed:.2f} tok/s"
    )


def set_html_keep_scroll(widget: QTextBrowser, content: str, plain=False):
    """
    Replace the widget's content. If the user was at the bottom,
    stay at the bottom (follow new text); if they had scrolled up
    to read, leave them where they were.
    """
    bar = widget.verticalScrollBar()
    at_bottom = bar.value() >= bar.maximum() - 4
    position = bar.value()

    if plain:
        widget.setPlainText(content)
    else:
        widget.setHtml(content)

    bar.setValue(bar.maximum() if at_bottom else position)


class ModelLoaderWorker(QObject):

    finished = Signal()
    error = Signal(str)
    status = Signal(str)

    def __init__(self, llm_service):
        super().__init__()
        self.llm_service = llm_service

    def run(self):
        try:
            self.llm_service.load_model(status_callback=self.status.emit)
            self.finished.emit()
        except Exception as error:
            self.error.emit(str(error))


class GenerationWorker(QObject):

    finished = Signal(dict)
    error = Signal(str)
    token_received = Signal(str)

    def __init__(self, llm_service, user_message, thinking_mode):
        super().__init__()
        self.llm_service = llm_service
        self.user_message = user_message
        self.thinking_mode = thinking_mode

    def run(self):
        try:
            result = None

            for output_type, data in self.llm_service.generate_stream(
                user_message=self.user_message,
                thinking_mode=self.thinking_mode,
                max_tokens=4096,
            ):
                if output_type == "raw":
                    self.token_received.emit(data)
                elif output_type == "complete":
                    result = data

            if result is None:
                result = {
                    "thinking": "",
                    "answer": "",
                    "input_tokens": 0,
                    "thinking_tokens": 0,
                    "answer_tokens": 0,
                    "total_tokens": 0,
                    "time": 0,
                    "tokens_per_second": 0,
                    "stopped": True,
                }

            self.finished.emit(result)

        except Exception as error:
            self.error.emit(str(error))


class MainWindow(QMainWindow):

    def __init__(self, llm_service=None, database_path=None, model_path=None):
        # The arguments are normally left as None; tests pass a
        # fake model and a temporary database.
        super().__init__()

        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(1250, 800)
        self.setStyleSheet(APP_STYLE)

        self.model_path = Path(model_path) if model_path else paths.model_path()

        if database_path is None:
            database_path = paths.database_path()

        self.database = ChatDatabase(str(database_path))
        self.chat_manager = ChatManager(self.database)

        if llm_service is None:
            llm_service = LLMService(
                model_path=str(self.model_path), n_ctx=CONTEXT_SIZE
            )

        self.llm_service = llm_service

        self.model_thread = None
        self.model_worker = None
        self.generation_thread = None
        self.generation_worker = None
        self.generation_chat_id = None
        self.is_closing = False

        # The conversation shown in the answer panel. Each finished
        # message is rendered to HTML once and cached here, so
        # streaming only has to render the reply being written.
        self.transcript_blocks = []
        self.transcript_html = ""

        # The question being answered right now. It is saved only
        # once the reply finishes with some answer text.
        self.pending_question = None

        self.stream_buffer = ""
        self.stream_dirty = False
        self.raw_thinking = ""
        self.raw_answer = ""

        self.markdown_timer = QTimer(self)
        self.markdown_timer.setInterval(STREAM_INTERVALS[-1][1])
        self.markdown_timer.timeout.connect(self.render_streaming_content)

        self.setup_ui()
        self.load_chat_history()

    # ------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.create_sidebar(main_layout)
        self.create_main_panel(main_layout)

    def create_sidebar(self, parent_layout):
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(280)

        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(18, 20, 18, 20)
        sidebar_layout.setSpacing(12)

        title = QLabel("💬 Chat History")
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        sidebar_layout.addWidget(title)

        self.new_chat_button = QPushButton("＋ New Chat")
        self.new_chat_button.setObjectName("new_chat_button")
        sidebar_layout.addWidget(self.new_chat_button)

        self.chat_history_list = QListWidget()
        self.chat_history_list.setToolTip("Right-click a chat to delete it")
        self.chat_history_list.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        sidebar_layout.addWidget(self.chat_history_list)

        self.clear_history_button = QPushButton("🗑 Clear History")
        self.clear_history_button.setObjectName("clear_button")
        sidebar_layout.addWidget(self.clear_history_button)

        parent_layout.addWidget(sidebar)

        self.new_chat_button.clicked.connect(self.new_chat)
        self.clear_history_button.clicked.connect(self.clear_all_history)
        self.chat_history_list.itemClicked.connect(self.load_chat_session)
        self.chat_history_list.customContextMenuRequested.connect(
            self.show_chat_menu
        )

    def create_main_panel(self, parent_layout):
        main_panel = QFrame()
        main_panel.setObjectName("main_panel")

        main_layout = QVBoxLayout(main_panel)
        main_layout.setContentsMargins(25, 20, 25, 20)
        main_layout.setSpacing(12)

        header_layout = QHBoxLayout()
        title = QLabel(f"🤖 {APP_NAME}")
        title.setObjectName("app_title")
        header_layout.addWidget(title)
        header_layout.addStretch()

        self.model_badge = QLabel("● Model Not Loaded")
        self.model_badge.setObjectName("model_badge")
        header_layout.addWidget(self.model_badge)
        main_layout.addLayout(header_layout)

        question_title = QLabel("💬 Your Question")
        question_title.setObjectName("section_title")
        main_layout.addWidget(question_title)

        self.user_input = QTextEdit()
        self.user_input.setPlaceholderText("Ask your local AI assistant...")
        self.user_input.setMaximumHeight(100)
        main_layout.addWidget(self.user_input)

        control_layout = QHBoxLayout()

        self.load_model_button = QPushButton("⚡ Load Model")
        self.load_model_button.setObjectName("load_button")

        self.send_button = QPushButton("🚀 Send")

        self.stop_button = QPushButton("⛔ Stop Generation")
        self.stop_button.setObjectName("stop_button")

        control_layout.addWidget(self.load_model_button)
        control_layout.addWidget(self.send_button)
        control_layout.addWidget(self.stop_button)
        control_layout.addStretch()

        self.normal_mode = QRadioButton("⚡ Normal")
        self.thinking_mode = QRadioButton("🧠 Thinking")
        self.normal_mode.setChecked(True)

        mode_group = QButtonGroup(self)
        mode_group.addButton(self.normal_mode)
        mode_group.addButton(self.thinking_mode)

        control_layout.addWidget(self.normal_mode)
        control_layout.addWidget(self.thinking_mode)
        main_layout.addLayout(control_layout)

        self.loading_bar = QProgressBar()
        self.loading_bar.setRange(0, 0)
        self.loading_bar.setVisible(False)
        main_layout.addWidget(self.loading_bar)

        answer_title = QLabel("✨ Conversation")
        answer_title.setObjectName("answer_title")
        main_layout.addWidget(answer_title)

        self.answer_output = QTextBrowser()
        main_layout.addWidget(self.answer_output)

        stats_title = QLabel("📊 Generation Statistics")
        stats_title.setObjectName("section_title")
        main_layout.addWidget(stats_title)

        self.stats_label = QLabel(format_stats())
        self.stats_label.setObjectName("stats_label")
        main_layout.addWidget(self.stats_label)

        thinking_title = QLabel("🧠 Thinking")
        thinking_title.setObjectName("thinking_title")
        main_layout.addWidget(thinking_title)

        self.thinking_output = QTextBrowser()
        self.thinking_output.setMinimumHeight(130)
        main_layout.addWidget(self.thinking_output)

        parent_layout.addWidget(main_panel)

        self.load_model_button.clicked.connect(self.load_model)
        self.send_button.clicked.connect(self.send_message)
        self.stop_button.clicked.connect(self.stop_generation)

        self.send_button.setEnabled(False)
        self.stop_button.setEnabled(False)

    # ------------------------------------------------------------
    # Model loading
    # ------------------------------------------------------------

    def load_model(self):
        self.load_model_button.setEnabled(False)
        self.loading_bar.setVisible(True)
        self.model_badge.setText("● Loading Model...")

        self.model_thread = QThread()
        self.model_worker = ModelLoaderWorker(self.llm_service)
        self.model_worker.moveToThread(self.model_thread)

        self.model_thread.started.connect(self.model_worker.run)
        self.model_worker.status.connect(self.update_model_status)
        self.model_worker.finished.connect(self.model_loaded)
        self.model_worker.error.connect(self.model_load_error)
        self.model_worker.finished.connect(self.model_thread.quit)
        self.model_worker.error.connect(self.model_thread.quit)
        self.model_thread.finished.connect(self.cleanup_model_thread)

        self.model_thread.start()

    def update_model_status(self, message):
        self.model_badge.setText(message)

    def model_loaded(self):
        self.loading_bar.setVisible(False)
        self.model_badge.setText("● Model Ready")
        self.send_button.setEnabled(self.generation_thread is None)

    def model_load_error(self, error):
        self.loading_bar.setVisible(False)
        self.load_model_button.setEnabled(True)
        self.model_badge.setText("● Model Error")
        QMessageBox.critical(self, "Model Loading Error", error)

    # ------------------------------------------------------------
    # Conversation display
    # ------------------------------------------------------------

    def append_transcript(self, block_html):
        self.transcript_blocks.append(block_html)
        self.transcript_html += block_html

    def remove_last_transcript_block(self):
        if self.transcript_blocks:
            self.transcript_blocks.pop()
            self.transcript_html = "".join(self.transcript_blocks)

    def reset_transcript(self):
        self.transcript_blocks = []
        self.transcript_html = ""

    def render_transcript(self, extra_html="", scroll_to_end=False):
        set_html_keep_scroll(self.answer_output, self.transcript_html + extra_html)

        if scroll_to_end:
            bar = self.answer_output.verticalScrollBar()
            bar.setValue(bar.maximum())

    # ------------------------------------------------------------
    # Sending and streaming
    # ------------------------------------------------------------

    def send_message(self):
        if not self.llm_service.is_loaded() or self.generation_thread is not None:
            return

        question = self.user_input.toPlainText().strip()

        if not question:
            return

        self.pending_question = question
        # Remember which chat this reply belongs to (None = a new
        # chat that is created when the reply is saved).
        self.generation_chat_id = self.chat_manager.current_chat_id

        self.append_transcript(user_block(question))

        self.stream_buffer = ""
        self.raw_thinking = ""
        self.raw_answer = ""
        self.stream_dirty = True

        self.thinking_output.clear()
        self.user_input.clear()
        self.stats_label.setText("Generating...")
        self.set_generating(True)

        self.markdown_timer.setInterval(STREAM_INTERVALS[-1][1])
        self.markdown_timer.start()
        self.render_streaming_content()

        self.generation_thread = QThread()
        self.generation_worker = GenerationWorker(
            self.llm_service, question, self.thinking_mode.isChecked()
        )
        self.generation_worker.moveToThread(self.generation_thread)

        self.generation_thread.started.connect(self.generation_worker.run)
        self.generation_worker.token_received.connect(self.on_token_received)
        self.generation_worker.finished.connect(self.generation_finished)
        self.generation_worker.error.connect(self.generation_error)
        self.generation_worker.finished.connect(self.generation_thread.quit)
        self.generation_worker.error.connect(self.generation_thread.quit)
        self.generation_thread.finished.connect(self.cleanup_generation_thread)

        self.generation_thread.start()

    def on_token_received(self, token):
        # Only collect text here; the timer redraws at most a few
        # times per second instead of once per token.
        self.stream_buffer += token
        self.stream_dirty = True

    def render_streaming_content(self):
        if not self.stream_dirty:
            return

        self.stream_dirty = False

        thinking, answer, still_thinking = split_thinking(
            self.stream_buffer, streaming=True
        )

        if answer:
            body = render_markdown(answer)
        elif still_thinking:
            body = "<p><i>🧠 Thinking…</i></p>"
        else:
            body = "<p><i>✍️ Writing…</i></p>"

        self.render_transcript(assistant_block(body))

        if thinking != self.raw_thinking:
            set_html_keep_scroll(self.thinking_output, thinking, plain=True)

        self.raw_thinking = thinking
        self.raw_answer = answer
        self.markdown_timer.setInterval(stream_interval(len(answer)))

    def generation_finished(self, result):
        self.markdown_timer.stop()

        if self.is_closing:
            # The database is already closed; nothing to save.
            return

        self.set_generating(False)

        question = self.pending_question
        self.pending_question = None

        self.raw_thinking = result["thinking"]
        self.raw_answer = result["answer"]
        self.thinking_output.setPlainText(result["thinking"])

        if not result["answer"]:
            # Stopped before any answer text, or the model gave
            # none: save nothing and give the question back.
            self.discard_pending_question(question)
            self.render_transcript()
            self.stats_label.setText(
                "⛔ Stopped, nothing saved"
                if result["stopped"]
                else "⚠️ The model gave no answer, nothing saved"
            )
            return

        self.append_transcript(assistant_block(render_markdown(result["answer"])))
        self.render_transcript()

        try:
            self.chat_manager.add_exchange(
                question, result, chat_id=self.generation_chat_id
            )
        except sqlite3.Error as error:
            QMessageBox.warning(
                self, "Could not save", f"This reply could not be saved:\n{error}"
            )

        self.load_chat_history()

        stats = format_stats(
            result["input_tokens"],
            result["thinking_tokens"],
            result["answer_tokens"],
            result["total_tokens"],
            result["time"],
            result["tokens_per_second"],
        )
        prefix = "⛔ Stopped · " if result["stopped"] else ""
        self.stats_label.setText(prefix + stats)

    def generation_error(self, error):
        self.markdown_timer.stop()

        if self.is_closing:
            return

        self.set_generating(False)

        question = self.pending_question
        self.pending_question = None
        self.discard_pending_question(question)

        self.render_transcript(
            "<h3>❌ Generation Error</h3>"
            f"<pre>{html.escape(error)}</pre>",
            scroll_to_end=True,
        )
        self.stats_label.setText("❌ Error, nothing saved")

    def discard_pending_question(self, question):
        """Remove an unanswered question from the display and put it
        back in the input box so the user can edit or resend it."""
        self.remove_last_transcript_block()

        if question and not self.user_input.toPlainText().strip():
            self.user_input.setPlainText(question)

    def set_generating(self, generating):
        # While a reply is being written, block every action that
        # changes the current chat or deletes history; otherwise
        # the reply could be saved to the wrong chat.
        idle = not generating

        self.new_chat_button.setEnabled(idle)
        self.clear_history_button.setEnabled(idle)
        self.chat_history_list.setEnabled(idle)
        self.normal_mode.setEnabled(idle)
        self.thinking_mode.setEnabled(idle)
        self.send_button.setEnabled(idle and self.llm_service.is_loaded())
        self.stop_button.setEnabled(generating)

    def stop_generation(self):
        self.llm_service.stop_generation()
        self.stop_button.setEnabled(False)
        self.stats_label.setText("⛔ Stopping...")

    # ------------------------------------------------------------
    # Chats
    # ------------------------------------------------------------

    def confirm(self, title, text) -> bool:
        answer = QMessageBox.question(
            self,
            title,
            text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def new_chat(self):
        if self.generation_thread is not None:
            return

        self.chat_manager.current_chat_id = None
        self.llm_service.clear_conversation()

        self.reset_transcript()
        self.render_transcript()

        self.stream_buffer = ""
        self.raw_thinking = ""
        self.raw_answer = ""
        self.thinking_output.clear()
        self.chat_history_list.clearSelection()
        self.stats_label.setText(format_stats())

    def clear_all_history(self):
        count = self.chat_history_list.count()

        if count == 0:
            return

        if not self.confirm(
            "Clear History",
            f"Delete all {count} chats? This cannot be undone.",
        ):
            return

        self.chat_manager.clear_all_chats()
        self.load_chat_history()
        self.new_chat()

    def show_chat_menu(self, position):
        if self.generation_thread is not None:
            return

        item = self.chat_history_list.itemAt(position)

        if item is None:
            return

        menu = QMenu(self)
        delete_action = menu.addAction("🗑 Delete chat")
        chosen = menu.exec(self.chat_history_list.mapToGlobal(position))

        if chosen == delete_action:
            self.delete_chat_item(item)

    def delete_chat_item(self, item):
        chat_id = item.data(Qt.ItemDataRole.UserRole)

        if chat_id is None:
            return

        title = item.text().removeprefix("💬 ")

        if not self.confirm(
            "Delete chat", f"Delete “{title}”? This cannot be undone."
        ):
            return

        was_current = self.chat_manager.current_chat_id == chat_id
        self.chat_manager.delete_chat(chat_id)

        if was_current:
            self.new_chat()

        self.load_chat_history()

    def load_chat_history(self):
        """Fill the sidebar, newest chat first, and highlight the
        current chat."""
        self.chat_history_list.clear()
        current = self.chat_manager.current_chat_id

        for chat in self.chat_manager.get_chats():
            item = QListWidgetItem(f"💬 {chat['title']}")
            item.setData(Qt.ItemDataRole.UserRole, chat["id"])
            self.chat_history_list.addItem(item)

            if chat["id"] == current:
                self.chat_history_list.setCurrentItem(item)

    def load_chat_session(self, item):
        chat_id = item.data(Qt.ItemDataRole.UserRole)

        if chat_id is None or self.generation_thread is not None:
            return

        self.chat_manager.select_chat(chat_id)
        messages = self.chat_manager.get_messages(chat_id)

        self.llm_service.clear_conversation()
        self.reset_transcript()
        last_reply = None

        for message in messages:
            role = message["role"]
            content = message["content"]

            # Older versions could save empty replies; skip them.
            if role not in ("user", "assistant") or not content:
                continue

            if role == "user":
                self.append_transcript(user_block(content))
            else:
                self.append_transcript(assistant_block(render_markdown(content)))
                last_reply = message

            # Rebuild the model's memory of this conversation.
            self.llm_service.conversation_history.append(
                {"role": role, "content": content}
            )

        self.render_transcript(scroll_to_end=True)

        if last_reply is None:
            self.thinking_output.clear()
            self.stats_label.setText(format_stats())
        else:
            self.thinking_output.setPlainText(last_reply["thinking"] or "")
            self.stats_label.setText(
                format_stats(
                    last_reply["input_tokens"],
                    last_reply["thinking_tokens"],
                    last_reply["answer_tokens"],
                    last_reply["total_tokens"],
                    last_reply["generation_time"],
                    last_reply["tokens_per_second"],
                )
            )

    # ------------------------------------------------------------
    # Threads and shutdown
    # ------------------------------------------------------------

    def cleanup_model_thread(self):
        if self.model_worker:
            self.model_worker.deleteLater()
        if self.model_thread:
            self.model_thread.deleteLater()
        self.model_worker = None
        self.model_thread = None

    def cleanup_generation_thread(self):
        if self.generation_worker:
            self.generation_worker.deleteLater()
        if self.generation_thread:
            self.generation_thread.deleteLater()
        self.generation_worker = None
        self.generation_thread = None

    def closeEvent(self, event):
        self.is_closing = True
        self.markdown_timer.stop()

        # Let background threads finish before closing the
        # database; destroying a running QThread crashes Qt.
        if self.generation_thread is not None:
            self.llm_service.stop_generation()
            self.generation_thread.quit()
            self.generation_thread.wait()

        if self.model_thread is not None:
            # Model loading can't be interrupted, so wait for it.
            self.model_thread.quit()
            self.model_thread.wait()

        self.database.close()
        event.accept()
