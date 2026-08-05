APP_STYLE = """
QMainWindow {
    background-color: #0f172a;
}

QWidget {
    color: #ffffff;
    font-family: "Segoe UI";
    font-size: 14px;
}

QFrame#sidebar {
    background-color: #111827;
    border-right: 1px solid #1e293b;
}

QFrame#main_panel {
    background-color: #0f172a;
}

QLabel#app_title {
    color: #f8fafc;
    font-size: 24px;
    font-weight: bold;
}

QLabel#section_title {
    color: #94a3b8;
    font-size: 13px;
    font-weight: bold;
}

QLabel#thinking_title {
    color: #a78bfa;
    font-size: 15px;
    font-weight: bold;
}

QLabel#answer_title {
    color: #22d3ee;
    font-size: 15px;
    font-weight: bold;
}

QLabel#stats_label {
    color: #94a3b8;
    font-size: 12px;
}

QListWidget {
    background-color: #111827;
    border: none;
    border-radius: 8px;
    padding: 5px;
    outline: none;
}

QListWidget::item {
    padding: 12px;
    margin: 2px;
    border-radius: 8px;
}

QListWidget::item:hover {
    background-color: #1e293b;
}

QListWidget::item:selected {
    background-color: #312e81;
    color: white;
}

QTextBrowser {
    background-color: #111827;
    border: 1px solid #1e293b;
    border-radius: 12px;
    padding: 14px;
    color: #ffffff;
}

QTextEdit {
    background-color: #111827;
    border: 1px solid #334155;
    border-radius: 12px;
    padding: 12px;
    color: #ffffff;
}

QTextEdit:focus {
    border: 1px solid #6366f1;
}

QPushButton {
    background-color: #4f46e5;
    color: white;
    border: none;
    border-radius: 8px;
    padding: 10px 18px;
    font-weight: bold;
}

QPushButton:hover {
    background-color: #6366f1;
}

QPushButton:pressed {
    background-color: #4338ca;
}

QPushButton:disabled {
    background-color: #334155;
    color: #ffffff;
}

QPushButton#stop_button {
    background-color: #dc2626;
}

QPushButton#stop_button:hover {
    background-color: #ef4444;
}

QPushButton#clear_button {
    background-color: #334155;
}

QPushButton#load_button {
    background-color: #0891b2;
}

QPushButton#load_button:hover {
    background-color: #06b6d4;
}

QPushButton#new_chat_button {
    background-color: #059669;
}

QPushButton#new_chat_button:hover {
    background-color: #10b981;
}

QRadioButton {
    spacing: 8px;
}

QRadioButton::indicator {
    width: 16px;
    height: 16px;
}

QRadioButton::indicator:unchecked {
    border: 2px solid #64748b;
    border-radius: 8px;
}

QRadioButton::indicator:checked {
    background-color: #6366f1;
    border: 2px solid #818cf8;
    border-radius: 8px;
}

QProgressBar {
    background-color: #1e293b;
    border: none;
    border-radius: 5px;
    height: 8px;
}

QProgressBar::chunk {
    background-color: #6366f1;
    border-radius: 5px;
}

QLabel#model_badge {
    background-color: #064e3b;
    color: #6ee7b7;
    border-radius: 12px;
    padding: 6px 12px;
    font-weight: bold;
}
"""