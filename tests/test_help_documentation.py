from PySide6.QtWidgets import QApplication, QScrollArea, QLabel

from app.main_window import MainWindow
from app.config.version import APP_DISPLAY_NAME


def test_help_documentation_replaces_settings_placeholder() -> None:
    _application = QApplication.instance() or QApplication([])
    window = MainWindow()
    tabs = window.centralWidget()

    tab_names = [tabs.tabText(index) for index in range(tabs.count())]
    assert "Settings" not in tab_names
    assert "Help & Documentation" in tab_names
    assert window.windowTitle() == APP_DISPLAY_NAME

    help_page = tabs.widget(tab_names.index("Help & Documentation"))
    assert isinstance(help_page.scroll_area, QScrollArea)
    assert help_page.scroll_area.widgetResizable()

    headings = [
        label.text()
        for label in help_page.document.findChildren(QLabel)
        if label.text() in {
            "About File Master Pro",
            "Module Guides",
            "Frequently Asked Questions",
            "Contact the Developer",
        }
    ]
    assert headings == [
        "About File Master Pro",
        "Module Guides",
        "Frequently Asked Questions",
        "Contact the Developer",
    ]

    assert len(help_page.document.findChildren(QLabel)) >= 8
    assert not hasattr(help_page, "navigation")

    window.close()
