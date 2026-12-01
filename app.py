import sys
import traceback

from PySide6.QtWidgets import QApplication, QMessageBox

from core.config import APP_NAME


def main():
    app = QApplication(sys.argv)

    try:
        from ui.main_window import MainWindow

        window = MainWindow()

    except Exception as error:
        # The packaged app has no console, so show startup
        # problems (e.g. the data folder can't be written)
        # instead of silently exiting.
        traceback.print_exc()
        QMessageBox.critical(
            None,
            f"{APP_NAME} could not start",
            f"{type(error).__name__}: {error}",
        )
        sys.exit(1)

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
