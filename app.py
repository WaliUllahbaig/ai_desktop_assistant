import sys

from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
)


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("AI Desktop Assistant")

        self.setGeometry(
            100,
            100,
            800,
            500
        )

        label = QLabel("Hello Desktop AI!")

        self.setCentralWidget(label)


def main():

    app = QApplication(sys.argv)

    window = MainWindow()

    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()