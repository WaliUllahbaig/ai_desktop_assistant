from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ai.llm_service import LLMService


class ModelLoaderWorker(QObject):
    finished = Signal()
    error = Signal(str)
    status = Signal(str)

    def __init__(self, llm_service: LLMService):
        super().__init__()
        self.llm_service = llm_service

    def run(self):
        try:
            self.llm_service.load_model(
                status_callback=self.status.emit
            )
            self.finished.emit()
        except Exception as e:
            self.error.emit(str(e))


class GenerationWorker(QObject):
    token = Signal(str, str)
    finished = Signal()
    error = Signal(str)

    def __init__(
        self,
        llm_service: LLMService,
        user_message: str,
        thinking_mode: bool,
    ):
        super().__init__()
        self.llm_service = llm_service
        self.user_message = user_message
        self.thinking_mode = thinking_mode

    def run(self):
        try:
            for output_type, token in self.llm_service.generate_stream(
                user_message=self.user_message,
                thinking_mode=self.thinking_mode,
                max_tokens=2048,
                temperature=0.7,
            ):
                self.token.emit(
                    output_type,
                    token
                )

            self.finished.emit()
        except Exception as e:
            self.error.emit(str(e))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle(
            "AI Desktop Assistant"
        )

        self.setMinimumSize(
            900,
            700
        )

        self.model_path = (
            Path(__file__).resolve().parent.parent
            / "models"
            / "Qwen3-8B-Q4_K_M.gguf"
        )

        self.llm_service = LLMService(
            model_path=str(
                self.model_path
            ),
            n_ctx=8192,
            n_threads=10,
        )

        self.model_thread = None
        self.model_worker = None
        self.generation_thread = None
        self.generation_worker = None

        self.setup_ui()

    def setup_ui(self):
        central_widget = QWidget()
        main_layout = QVBoxLayout(
            central_widget
        )

        main_layout.setContentsMargins(
            25,
            25,
            25,
            25
        )

        main_layout.setSpacing(
            12
        )

        self.setCentralWidget(
            central_widget
        )

        title = QLabel(
            "AI Desktop Assistant"
        )

        title.setStyleSheet(
            "font-size: 26px; font-weight: bold;"
        )

        main_layout.addWidget(
            title
        )

        status_layout = QHBoxLayout()

        self.model_status = QLabel(
            "Model Status: Not Loaded"
        )

        self.load_model_button = QPushButton(
            "Load Model"
        )

        status_layout.addWidget(
            self.model_status
        )

        status_layout.addStretch()

        status_layout.addWidget(
            self.load_model_button
        )

        main_layout.addLayout(
            status_layout
        )

        self.loading_bar = QProgressBar()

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

        mode_layout = QHBoxLayout()

        mode_label = QLabel(
            "Mode:"
        )

        self.normal_mode = QRadioButton(
            "Normal"
        )

        self.thinking_mode = QRadioButton(
            "Thinking"
        )

        self.normal_mode.setChecked(
            True
        )

        mode_group = QButtonGroup(
            self
        )

        mode_group.addButton(
            self.normal_mode
        )

        mode_group.addButton(
            self.thinking_mode
        )

        mode_layout.addWidget(
            mode_label
        )

        mode_layout.addWidget(
            self.normal_mode
        )

        mode_layout.addWidget(
            self.thinking_mode
        )

        mode_layout.addStretch()

        main_layout.addLayout(
            mode_layout
        )

        thinking_label = QLabel(
            "Thinking"
        )

        thinking_label.setStyleSheet(
            "font-size: 16px; font-weight: bold;"
        )

        main_layout.addWidget(
            thinking_label
        )

        self.thinking_output = QTextEdit()

        self.thinking_output.setReadOnly(
            True
        )

        self.thinking_output.setPlaceholderText(
            "The model's thinking will appear here..."
        )

        main_layout.addWidget(
            self.thinking_output
        )

        answer_label = QLabel(
            "Answer"
        )

        answer_label.setStyleSheet(
            "font-size: 16px; font-weight: bold;"
        )

        main_layout.addWidget(
            answer_label
        )

        self.answer_output = QTextEdit()

        self.answer_output.setReadOnly(
            True
        )

        self.answer_output.setPlaceholderText(
            "The AI answer will appear here..."
        )

        main_layout.addWidget(
            self.answer_output
        )

        self.user_input = QTextEdit()

        self.user_input.setPlaceholderText(
            "Type your question here..."
        )

        self.user_input.setMaximumHeight(
            100
        )

        main_layout.addWidget(
            self.user_input
        )

        button_layout = QHBoxLayout()

        self.send_button = QPushButton(
            "Send"
        )

        self.stop_button = QPushButton(
            "Stop Generation"
        )

        self.clear_button = QPushButton(
            "Clear"
        )

        button_layout.addWidget(
            self.send_button
        )

        button_layout.addWidget(
            self.stop_button
        )

        button_layout.addWidget(
            self.clear_button
        )

        main_layout.addLayout(
            button_layout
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
            self.clear_chat
        )

        self.send_button.setEnabled(
            False
        )

        self.stop_button.setEnabled(
            False
        )

    def load_model(self):
        self.model_status.setText(
            "Model Status: Loading..."
        )

        self.load_model_button.setEnabled(
            False
        )

        self.loading_bar.setVisible(
            True
        )

        self.model_thread = QThread()

        self.model_worker = ModelLoaderWorker(
            self.llm_service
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

    def model_loaded(self):
        self.loading_bar.setVisible(
            False
        )

        self.model_status.setText(
            "Model Status: Ready"
        )

        self.send_button.setEnabled(
            True
        )

    def update_model_status(
        self,
        message: str,
    ):
        self.model_status.setText(
            f"Model Status: {message}"
        )

    def model_load_error(
        self,
        error: str,
    ):
        self.loading_bar.setVisible(
            False
        )

        self.load_model_button.setEnabled(
            True
        )

        self.model_status.setText(
            "Model Status: Error"
        )

        self.answer_output.append(
            f"<b>Model Error:</b><br>{error}"
        )

    def send_message(self):
        if not self.llm_service.is_loaded():
            return

        user_message = (
            self.user_input
            .toPlainText()
            .strip()
        )

        if not user_message:
            return

        self.thinking_output.clear()
        self.answer_output.clear()

        self.answer_output.append(
            f"<b>You:</b> {user_message}"
        )

        self.user_input.clear()

        self.answer_output.append(
            "<br><b>AI:</b>"
        )

        self.send_button.setEnabled(
            False
        )

        self.stop_button.setEnabled(
            True
        )

        thinking_enabled = (
            self.thinking_mode.isChecked()
        )

        self.generation_thread = QThread()

        self.generation_worker = GenerationWorker(
            llm_service=self.llm_service,
            user_message=user_message,
            thinking_mode=thinking_enabled,
        )

        self.generation_worker.moveToThread(
            self.generation_thread
        )

        self.generation_thread.started.connect(
            self.generation_worker.run
        )

        self.generation_worker.token.connect(
            self.receive_token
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

    def receive_token(
        self,
        output_type: str,
        token: str,
    ):
        if output_type == "thinking":
            self.thinking_output.insertPlainText(
                token
            )

            self.thinking_output.ensureCursorVisible()

        elif output_type == "answer":
            self.answer_output.insertPlainText(
                token
            )

            self.answer_output.ensureCursorVisible()

    def generation_finished(self):
        self.send_button.setEnabled(
            True
        )

        self.stop_button.setEnabled(
            False
        )

    def generation_error(
        self,
        error: str,
    ):
        self.answer_output.append(
            f"<br><b>Generation Error:</b><br>{error}"
        )

        self.send_button.setEnabled(
            True
        )

        self.stop_button.setEnabled(
            False
        )

    def stop_generation(self):
        self.llm_service.stop_generation()

        self.stop_button.setEnabled(
            False
        )

        self.send_button.setEnabled(
            True
        )

    def clear_chat(self):
        self.thinking_output.clear()
        self.answer_output.clear()

        self.llm_service.clear_conversation()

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