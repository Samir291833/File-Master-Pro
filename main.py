import sys

from PySide6.QtWidgets import QApplication

from app.main_window import MainWindow
from app.config.version import APP_DISPLAY_NAME, APP_NAME, APP_VERSION


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("MUFIM")

    window = MainWindow()
    window.setWindowTitle(APP_DISPLAY_NAME)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
