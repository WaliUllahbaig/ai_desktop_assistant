import sys
from pathlib import Path

import markdown
from PySide6.QtCore import QTimer
from PySide6.QtCore import (
    QObject,
    QThread,
    QTimer,
    Signal,
)

from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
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
from core.chat_manager import ChatManager
from ui.styles import APP_STYLE


class ModelLoaderWorker(
    QObject
):

    finished = Signal()

    error = Signal(
        str
    )

    status = Signal(
        str
    )

    def __init__(
        self,
        llm_service
    ):

        super().__init__()

        self.llm_service = (
            llm_service
        )

    def run(
        self
    ):

        try:

            self.llm_service.load_model(
                status_callback=(
                    self.status.emit
                )
            )

            self.finished.emit()

        except Exception as error:

            self.error.emit(
                str(
                    error
                )
            )


class GenerationWorker(
    QObject
):

    finished = Signal(
        dict
    )

    error = Signal(
        str
    )

    token_received = Signal(
        str
    )

    def __init__(
        self,
        llm_service,
        user_message,
        thinking_mode
    ):

        super().__init__()

        self.llm_service = (
            llm_service
        )

        self.user_message = (
            user_message
        )

        self.thinking_mode = (
            thinking_mode
        )

    def run(
        self
    ):

        try:

            result = None

            for output_type, data in (
                self.llm_service
                .generate_stream(
                    user_message=(
                        self.user_message
                    ),
                    thinking_mode=(
                        self.thinking_mode
                    ),
                    max_tokens=4096,
                    temperature=0.7
                )
            ):

                if (
                    output_type
                    == "raw"
                ):

                    self.token_received.emit(
                        data
                    )

                    continue

                if (
                    output_type
                    == "complete"
                ):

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
                    "stopped": True
                }

            self.finished.emit(
                result
            )

        except Exception as error:

            self.error.emit(
                str(
                    error
                )
            )


class MainWindow(
    QMainWindow
):

    def __init__(
        self,
        llm_service=None,
        database_path=None
    ):
        # llm_service and database_path are normally left as
        # None; tests pass a fake model and a temp database.

        super().__init__()

        self.setWindowTitle(
            "AI Desktop Assistant"
        )

        self.setMinimumSize(
            1250,
            800
        )

        self.setStyleSheet(
            APP_STYLE
        )

        if getattr(
            sys,
            "frozen",
            False
        ):

            # Running as a packaged .exe: models/ and data/
            # must live next to the .exe on disk, not inside
            # the bundled/read-only PyInstaller payload.
            project_root = (
                Path(
                    sys.executable
                )
                .resolve()
                .parent
            )

        else:

            project_root = (
                Path(__file__)
                .resolve()
                .parent
                .parent
            )

        self.model_path = (
            project_root
            / "models"
            / "qwen2.5-3b-instruct-q4_k_m.gguf"
        )

        if database_path is None:

            database_path = (
                project_root
                / "data"
                / "chat_history.db"
            )

        self.database = (
            ChatDatabase(
                str(
                    database_path
                )
            )
        )

        self.chat_manager = (
            ChatManager(
                self.database
            )
        )

        if llm_service is None:

            llm_service = LLMService(
                model_path=(
                    str(
                        self.model_path
                    )
                ),
                n_ctx=8192,
                n_threads=10
            )

        self.llm_service = llm_service

        self.model_thread = None

        self.model_worker = None

        self.generation_thread = None

        self.generation_worker = None

        self.generation_chat_id = None

        self.is_closing = False

        self.raw_answer = ""

        self.raw_thinking = ""

        self.stream_buffer = ""

        self.markdown_timer = (
            QTimer(
                self
            )
        )

        self.markdown_timer.setInterval(
            75
        )

        self.markdown_timer.timeout.connect(
            self.render_streaming_content
        )

        self.setup_ui()

        self.load_chat_history()

    def setup_ui(
        self
    ):

        central_widget = (
            QWidget()
        )

        self.setCentralWidget(
            central_widget
        )

        main_layout = (
            QHBoxLayout(
                central_widget
            )
        )

        main_layout.setContentsMargins(
            0,
            0,
            0,
            0
        )

        main_layout.setSpacing(
            0
        )

        self.create_sidebar(
            main_layout
        )

        self.create_main_panel(
            main_layout
        )

    def create_sidebar(
        self,
        parent_layout
    ):

        sidebar = (
            QFrame()
        )

        sidebar.setObjectName(
            "sidebar"
        )

        sidebar.setFixedWidth(
            280
        )

        sidebar_layout = (
            QVBoxLayout(
                sidebar
            )
        )

        sidebar_layout.setContentsMargins(
            18,
            20,
            18,
            20
        )

        sidebar_layout.setSpacing(
            12
        )

        title = (
            QLabel(
                "💬 Chat History"
            )
        )

        title.setStyleSheet(
            "font-size: 18px; "
            "font-weight: bold;"
        )

        sidebar_layout.addWidget(
            title
        )

        self.new_chat_button = (
            QPushButton(
                "＋ New Chat"
            )
        )

        self.new_chat_button.setObjectName(
            "new_chat_button"
        )

        sidebar_layout.addWidget(
            self.new_chat_button
        )

        self.chat_history_list = (
            QListWidget()
        )

        sidebar_layout.addWidget(
            self.chat_history_list
        )

        self.clear_history_button = (
            QPushButton(
                "🗑 Clear History"
            )
        )

        self.clear_history_button.setObjectName(
            "clear_button"
        )

        sidebar_layout.addWidget(
            self.clear_history_button
        )

        parent_layout.addWidget(
            sidebar
        )

        self.new_chat_button.clicked.connect(
            self.new_chat
        )

        self.clear_history_button.clicked.connect(
            self.clear_all_history
        )

        self.chat_history_list.itemClicked.connect(
            self.load_chat_session
        )

    def create_main_panel(
        self,
        parent_layout
    ):

        main_panel = (
            QFrame()
        )

        main_panel.setObjectName(
            "main_panel"
        )

        main_layout = (
            QVBoxLayout(
                main_panel
            )
        )

        main_layout.setContentsMargins(
            25,
            20,
            25,
            20
        )

        main_layout.setSpacing(
            12
        )

        header_layout = (
            QHBoxLayout()
        )

        title = (
            QLabel(
                "🤖 AI Desktop Assistant"
            )
        )

        title.setObjectName(
            "app_title"
        )

        header_layout.addWidget(
            title
        )

        header_layout.addStretch()

        self.model_badge = (
            QLabel(
                "● Model Not Loaded"
            )
        )

        self.model_badge.setObjectName(
            "model_badge"
        )

        header_layout.addWidget(
            self.model_badge
        )

        main_layout.addLayout(
            header_layout
        )

        question_title = (
            QLabel(
                "💬 Your Question"
            )
        )

        question_title.setObjectName(
            "section_title"
        )

        main_layout.addWidget(
            question_title
        )

        self.user_input = (
            QTextEdit()
        )

        self.user_input.setPlaceholderText(
            "Ask your local AI assistant..."
        )

        self.user_input.setMaximumHeight(
            100
        )

        main_layout.addWidget(
            self.user_input
        )

        control_layout = (
            QHBoxLayout()
        )

        self.load_model_button = (
            QPushButton(
                "⚡ Load Model"
            )
        )

        self.load_model_button.setObjectName(
            "load_button"
        )

        self.send_button = (
            QPushButton(
                "🚀 Send"
            )
        )

        self.stop_button = (
            QPushButton(
                "⛔ Stop Generation"
            )
        )

        self.stop_button.setObjectName(
            "stop_button"
        )

        self.clear_button = (
            QPushButton(
                "🧹 Clear"
            )
        )

        self.clear_button.setObjectName(
            "clear_button"
        )

        control_layout.addWidget(
            self.load_model_button
        )

        control_layout.addWidget(
            self.send_button
        )

        control_layout.addWidget(
            self.stop_button
        )

        control_layout.addWidget(
            self.clear_button
        )

        control_layout.addStretch()

        self.normal_mode = (
            QRadioButton(
                "⚡ Normal"
            )
        )

        self.thinking_mode = (
            QRadioButton(
                "🧠 Thinking"
            )
        )

        self.normal_mode.setChecked(
            True
        )

        mode_group = (
            QButtonGroup(
                self
            )
        )

        mode_group.addButton(
            self.normal_mode
        )

        mode_group.addButton(
            self.thinking_mode
        )

        control_layout.addWidget(
            self.normal_mode
        )

        control_layout.addWidget(
            self.thinking_mode
        )

        main_layout.addLayout(
            control_layout
        )

        self.loading_bar = (
            QProgressBar()
        )

        self.loading_bar.setRange(
            0,
            0
        )

        self.loading_bar.setVisible(
            False
        )

        main_layout.addWidget(
            self.loading_bar
        )

        answer_title = (
            QLabel(
                "✨ Answer"
            )
        )

        answer_title.setObjectName(
            "answer_title"
        )

        main_layout.addWidget(
            answer_title
        )

        self.answer_output = (
            QTextBrowser()
        )

        main_layout.addWidget(
            self.answer_output
        )

        stats_title = (
            QLabel(
                "📊 Generation Statistics"
            )
        )

        stats_title.setObjectName(
            "section_title"
        )

        main_layout.addWidget(
            stats_title
        )

        self.stats_label = (
            QLabel(
                "Input: 0  |  "
                "Thinking: 0  |  "
                "Answer: 0  |  "
                "Total: 0  |  "
                "Time: 0.00s  |  "
                "Speed: 0.00 tok/s"
            )
        )

        self.stats_label.setObjectName(
            "stats_label"
        )

        main_layout.addWidget(
            self.stats_label
        )

        thinking_title = (
            QLabel(
                "🧠 Thinking"
            )
        )

        thinking_title.setObjectName(
            "thinking_title"
        )

        main_layout.addWidget(
            thinking_title
        )

        self.thinking_output = (
            QTextBrowser()
        )

        self.thinking_output.setMinimumHeight(
            130
        )

        main_layout.addWidget(
            self.thinking_output
        )

        parent_layout.addWidget(
            main_panel
        )

        self.load_model_button.clicked.connect(
            self.load_model
        )

        self.send_button.clicked.connect(
            self.send_message
        )

        self.stop_button.clicked.connect(
            self.stop_generation
        )

        self.clear_button.clicked.connect(
            self.clear_current_chat
        )

        self.send_button.setEnabled(
            False
        )

        self.stop_button.setEnabled(
            False
        )

    def load_model(
        self
    ):

        self.load_model_button.setEnabled(
            False
        )

        self.loading_bar.setVisible(
            True
        )

        self.model_badge.setText(
            "● Loading Model..."
        )

        self.model_thread = (
            QThread()
        )

        self.model_worker = (
            ModelLoaderWorker(
                self.llm_service
            )
        )

        self.model_worker.moveToThread(
            self.model_thread
        )

        self.model_thread.started.connect(
            self.model_worker.run
        )

        self.model_worker.status.connect(
            self.update_model_status
        )

        self.model_worker.finished.connect(
            self.model_loaded
        )

        self.model_worker.error.connect(
            self.model_load_error
        )

        self.model_worker.finished.connect(
            self.model_thread.quit
        )

        self.model_worker.error.connect(
            self.model_thread.quit
        )

        self.model_thread.finished.connect(
            self.cleanup_model_thread
        )

        self.model_thread.start()

    def update_model_status(
        self,
        message
    ):

        self.model_badge.setText(
            message
        )

    def model_loaded(
        self
    ):

        self.loading_bar.setVisible(
            False
        )

        self.model_badge.setText(
            "● Model Ready"
        )

        self.send_button.setEnabled(
            True
        )

    def model_load_error(
        self,
        error
    ):

        self.loading_bar.setVisible(
            False
        )

        self.load_model_button.setEnabled(
            True
        )

        self.model_badge.setText(
            "● Model Error"
        )

        QMessageBox.critical(
            self,
            "Model Loading Error",
            error
        )

    def send_message(
        self
    ):

        if not self.llm_service.is_loaded():

            return

        user_message = (
            self.user_input
            .toPlainText()
            .strip()
        )

        if not user_message:

            return

        if (
            self.chat_manager
            .current_chat_id
            is None
        ):

            title = (
                user_message[:50]
            )

            chat_id = (
                self.chat_manager
                .create_chat(
                    title
                )
            )

            self.add_chat_to_sidebar(
                chat_id,
                title
            )

        self.chat_manager.add_user_message(
            user_message
        )

        # Remember which chat this reply belongs to, so it is
        # saved there even if the selection changes.
        self.generation_chat_id = (
            self.chat_manager
            .current_chat_id
        )

        self.set_generating(
            True
        )

        self.raw_answer = ""

        self.raw_thinking = ""

        self.stream_buffer = ""

        self.answer_output.clear()

        self.thinking_output.clear()

        self.user_input.clear()

        self.stats_label.setText(
            "Generating..."
        )

        self.send_button.setEnabled(
            False
        )

        self.stop_button.setEnabled(
            True
        )

        self.markdown_timer.start()

        thinking_mode = (
            self.thinking_mode.isChecked()
        )

        self.generation_thread = (
            QThread()
        )

        self.generation_worker = (
            GenerationWorker(
                self.llm_service,
                user_message,
                thinking_mode
            )
        )

        self.generation_worker.moveToThread(
            self.generation_thread
        )

        self.generation_thread.started.connect(
            self.generation_worker.run
        )

        self.generation_worker.token_received.connect(
            self.on_token_received
        )

        self.generation_worker.finished.connect(
            self.generation_finished
        )

        self.generation_worker.error.connect(
            self.generation_error
        )

        self.generation_worker.finished.connect(
            self.generation_thread.quit
        )

        self.generation_worker.error.connect(
            self.generation_thread.quit
        )

        self.generation_thread.finished.connect(
            self.cleanup_generation_thread
        )

        self.generation_thread.start()

    def on_token_received(
        self,
        token
    ):

        self.stream_buffer += token

        self.split_stream_buffer()

    def split_stream_buffer(
        self
    ):

        text = self.stream_buffer

        if "<think>" in text:

            after_open = (
                text.split(
                    "<think>",
                    1
                )[1]
            )

            if "</think>" in after_open:

                thinking, answer = (
                    after_open.split(
                        "</think>",
                        1
                    )
                )

                self.raw_thinking = (
                    thinking.strip()
                )

                self.raw_answer = (
                    answer.strip()
                )

            else:

                self.raw_thinking = (
                    after_open
                )

                self.raw_answer = ""

        else:

            self.raw_thinking = ""

            self.raw_answer = text

    def render_streaming_content(
        self
    ):

        if self.raw_answer:

            html = markdown.markdown(
                self.raw_answer,
                extensions=[
                    "extra",
                    "fenced_code",
                    "tables"
                ]
            )

            self.answer_output.setHtml(
                html
            )

            scrollbar = (
                self.answer_output
                .verticalScrollBar()
            )

            scrollbar.setValue(
                scrollbar.maximum()
            )

        if self.raw_thinking:

            self.thinking_output.setPlainText(
                self.raw_thinking
            )

            scrollbar = (
                self.thinking_output
                .verticalScrollBar()
            )

            scrollbar.setValue(
                scrollbar.maximum()
            )

    def generation_finished(
        self,
        result
    ):

        self.markdown_timer.stop()

        self.raw_thinking = (
            result["thinking"]
        )

        self.raw_answer = (
            result["answer"]
        )

        self.render_streaming_content()

        self.set_generating(
            False
        )

        if self.is_closing:

            # The window is closing and the database is
            # already closed; nothing more to save or show.
            return

        self.chat_manager.add_assistant_message(
            chat_id=(
                self.generation_chat_id
            ),
            content=(
                result["answer"]
            ),
            thinking=(
                result["thinking"]
            ),
            input_tokens=(
                result["input_tokens"]
            ),
            thinking_tokens=(
                result["thinking_tokens"]
            ),
            answer_tokens=(
                result["answer_tokens"]
            ),
            total_tokens=(
                result["total_tokens"]
            ),
            generation_time=(
                result["time"]
            ),
            tokens_per_second=(
                result[
                    "tokens_per_second"
                ]
            )
        )

        self.stats_label.setText(
            f"Input: "
            f"{result['input_tokens']}  |  "
            f"Thinking: "
            f"{result['thinking_tokens']}  |  "
            f"Answer: "
            f"{result['answer_tokens']}  |  "
            f"Total: "
            f"{result['total_tokens']}  |  "
            f"Time: "
            f"{result['time']:.2f}s  |  "
            f"Speed: "
            f"{result['tokens_per_second']:.2f} tok/s"
        )

        self.send_button.setEnabled(
            True
        )

        self.stop_button.setEnabled(
            False
        )

    def generation_error(
        self,
        error
    ):

        self.markdown_timer.stop()

        self.set_generating(
            False
        )

        self.answer_output.setMarkdown(
            "### ❌ Generation Error\n\n"
            f"```text\n"
            f"{error}"
            f"\n```"
        )

        self.send_button.setEnabled(
            True
        )

        self.stop_button.setEnabled(
            False
        )

    def set_generating(
        self,
        generating
    ):

        # While a reply is being written, block every action
        # that changes the current chat or deletes history.
        # Otherwise the reply could be saved to the wrong chat.
        enabled = not generating

        self.new_chat_button.setEnabled(
            enabled
        )

        self.clear_button.setEnabled(
            enabled
        )

        self.clear_history_button.setEnabled(
            enabled
        )

        self.chat_history_list.setEnabled(
            enabled
        )

    def stop_generation(
        self
    ):

        self.llm_service.stop_generation()

        self.stop_button.setEnabled(
            False
        )

        self.stats_label.setText(
            "⛔ Generation stopped"
        )

    def new_chat(
        self
    ):

        self.chat_manager.current_chat_id = (
            None
        )

        self.llm_service.clear_conversation()

        self.raw_answer = ""

        self.raw_thinking = ""

        self.stream_buffer = ""

        self.answer_output.clear()

        self.thinking_output.clear()

        self.user_input.clear()

        self.stats_label.setText(
            "Input: 0  |  "
            "Thinking: 0  |  "
            "Answer: 0  |  "
            "Total: 0  |  "
            "Time: 0.00s  |  "
            "Speed: 0.00 tok/s"
        )

    def clear_current_chat(
        self
    ):

        self.chat_manager.current_chat_id = (
            None
        )

        self.llm_service.clear_conversation()

        self.raw_answer = ""

        self.raw_thinking = ""

        self.stream_buffer = ""

        self.answer_output.clear()

        self.thinking_output.clear()

        self.user_input.clear()

    def clear_all_history(
        self
    ):

        self.chat_manager.clear_all_chats()

        self.chat_history_list.clear()

        self.raw_answer = ""

        self.raw_thinking = ""

        self.stream_buffer = ""

        self.answer_output.clear()

        self.thinking_output.clear()

        self.llm_service.clear_conversation()

    def add_chat_to_sidebar(
        self,
        chat_id,
        title
    ):

        self.chat_history_list.addItem(
            f"💬 {title}"
        )

        item = (
            self.chat_history_list
            .item(
                self.chat_history_list.count()
                - 1
            )
        )

        item.setData(
            32,
            chat_id
        )

    def load_chat_history(
        self
    ):

        self.chat_history_list.clear()

        chats = (
            self.chat_manager
            .get_chats()
        )

        for chat in chats:

            self.add_chat_to_sidebar(
                chat["id"],
                chat["title"]
            )

    def load_chat_session(
        self,
        item
    ):

        chat_id = item.data(
            32
        )

        if chat_id is None:

            return

        self.chat_manager.select_chat(
            chat_id
        )

        messages = (
            self.chat_manager
            .get_messages(
                chat_id
            )
        )

        self.llm_service.clear_conversation()

        self.answer_output.clear()

        self.thinking_output.clear()

        for message in messages:

            if (
                message["role"]
                == "user"
            ):

                html = markdown.markdown(
                    message["content"],
                    extensions=[
                        "extra",
                        "fenced_code",
                        "tables"
                    ]
                )

                self.answer_output.append(
                    f"<h3>👤 You</h3>"
                    f"{html}"
                )

            elif (
                message["role"]
                == "assistant"
            ):

                html = markdown.markdown(
                    message["content"],
                    extensions=[
                        "extra",
                        "fenced_code",
                        "tables"
                    ]
                )

                self.answer_output.append(
                    f"<h3>✨ AI</h3>"
                    f"{html}"
                )

                if message["thinking"]:

                    self.thinking_output.append(
                        message[
                            "thinking"
                        ]
                    )

            # Rebuild the model's memory with BOTH sides of the
            # conversation (previously only assistant replies
            # were restored). Skip empty replies, e.g. ones that
            # were stopped before any text arrived.
            if (
                message["role"]
                in ("user", "assistant")
                and message["content"]
            ):

                self.llm_service.conversation_history.append(
                    {
                        "role": message[
                            "role"
                        ],
                        "content": message[
                            "content"
                        ]
                    }
                )

    def cleanup_model_thread(
        self
    ):

        if self.model_worker:

            self.model_worker.deleteLater()

        if self.model_thread:

            self.model_thread.deleteLater()

        self.model_worker = None

        self.model_thread = None

    def cleanup_generation_thread(
        self
    ):

        if self.generation_worker:

            self.generation_worker.deleteLater()

        if self.generation_thread:

            self.generation_thread.deleteLater()

        self.generation_worker = None

        self.generation_thread = None

    def closeEvent(
        self,
        event
    ):

        self.is_closing = True

        self.markdown_timer.stop()

        # Let background threads finish before closing the
        # database; destroying a running QThread crashes Qt.
        if self.generation_thread is not None:

            self.llm_service.stop_generation()

            self.generation_thread.quit()

            self.generation_thread.wait()

        if self.model_thread is not None:

            # Model loading can't be interrupted, so wait
            # for it to finish.
            self.model_thread.quit()

            self.model_thread.wait()

        self.database.close()

        event.accept()