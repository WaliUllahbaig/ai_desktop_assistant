from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class MainWindow(QMainWindow):
    """
    Main application window for the AI Desktop Assistant.
    """

    def __init__(self):
        super().__init__()

        self.setWindowTitle(
            "AI Desktop Assistant"
        )

        self.setMinimumSize(
            900,
            600
        )

        self.setup_ui()

    def setup_ui(self):
        """
        Build the application user interface.
        """

        # ============================================
        # Central Widget
        # ============================================

        central_widget = QWidget()

        self.setCentralWidget(
            central_widget
        )

        # ============================================
        # Main Layout
        # ============================================

        main_layout = QVBoxLayout()

        main_layout.setContentsMargins(
            30,
            30,
            30,
            30
        )

        main_layout.setSpacing(
            15
        )

        central_widget.setLayout(
            main_layout
        )

        # ============================================
        # Application Title
        # ============================================

        title_label = QLabel(
            "AI Desktop Assistant"
        )

        title_label.setAlignment(
            Qt.AlignCenter
        )

        title_label.setStyleSheet(
            """
            font-size: 28px;
            font-weight: bold;
            """
        )

        main_layout.addWidget(
            title_label
        )

        # ============================================
        # Subtitle
        # ============================================

        subtitle_label = QLabel(
            "Your local AI-powered desktop assistant"
        )

        subtitle_label.setAlignment(
            Qt.AlignCenter
        )

        subtitle_label.setStyleSheet(
            """
            font-size: 15px;
            """
        )

        main_layout.addWidget(
            subtitle_label
        )

        # ============================================
        # Chat Output
        # ============================================

        chat_label = QLabel(
            "Conversation"
        )

        chat_label.setStyleSheet(
            """
            font-size: 16px;
            font-weight: bold;
            """
        )

        main_layout.addWidget(
            chat_label
        )

        self.chat_output = QTextEdit()

        self.chat_output.setReadOnly(
            True
        )

        self.chat_output.setPlaceholderText(
            "AI responses will appear here..."
        )

        main_layout.addWidget(
            self.chat_output
        )

        # ============================================
        # User Input Label
        # ============================================

        input_label = QLabel(
            "Ask the AI"
        )

        input_label.setStyleSheet(
            """
            font-size: 16px;
            font-weight: bold;
            """
        )

        main_layout.addWidget(
            input_label
        )

        # ============================================
        # User Input
        # ============================================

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

        # ============================================
        # Buttons
        # ============================================

        button_layout = QHBoxLayout()

        self.send_button = QPushButton(
            "Send"
        )

        self.clear_button = QPushButton(
            "Clear"
        )

        button_layout.addWidget(
            self.send_button
        )

        button_layout.addWidget(
            self.clear_button
        )

        main_layout.addLayout(
            button_layout
        )

        # ============================================
        # Status
        # ============================================

        status_layout = QHBoxLayout()

        status_title = QLabel(
            "AI Engine:"
        )

        self.status_label = QLabel(
            "Not Connected"
        )

        self.status_label.setStyleSheet(
            """
            font-weight: bold;
            """
        )

        status_layout.addWidget(
            status_title
        )

        status_layout.addWidget(
            self.status_label
        )

        status_layout.addStretch()

        main_layout.addLayout(
            status_layout
        )

        # ============================================
        # Connect Buttons
        # ============================================

        self.send_button.clicked.connect(
            self.send_message
        )

        self.clear_button.clicked.connect(
            self.clear_chat
        )

    def send_message(self):
        """
        Handle the Send button.
        """

        user_message = (
            self.user_input
            .toPlainText()
            .strip()
        )

        if not user_message:
            return

        # Display user's message

        self.chat_output.append(
            f"<b>You:</b> {user_message}"
        )

        # Mock AI response

        ai_response = (
            "Hello! I am your future local AI assistant. "
            "The real LLM engine will be connected in the next step."
        )

        self.chat_output.append(
            f"<b>AI:</b> {ai_response}"
        )

        # Clear input

        self.user_input.clear()

        # Update status

        self.status_label.setText(
            "Mock AI Working"
        )

    def clear_chat(self):
        """
        Clear the conversation.
        """

        self.chat_output.clear()

        self.status_label.setText(
            "Not Connected"
        )