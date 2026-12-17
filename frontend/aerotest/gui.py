"""Minimal application shell. Functional instrumentation is a later phase."""

from PySide6.QtWidgets import QLabel, QMainWindow, QVBoxLayout, QWidget

from aerotest import __version__


class InitializationWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("AeroTest | Project Initialization")
        self.resize(900, 560)
        self.setMinimumSize(520, 320)
        self.setStyleSheet(
            "QMainWindow, QWidget { background: #111b2b; color: #e3ebf5; }"
            "QLabel { font-family: 'Segoe UI'; font-size: 15px; }"
            "QLabel#title { font-size: 30px; font-weight: 600; color: #79c9e8; }"
            "QStatusBar { background: #1c2b40; color: #b6c6db; }"
        )
        content = QWidget(self)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(36, 36, 36, 36)
        title = QLabel("AeroTest")
        title.setObjectName("title")
        layout.addWidget(title)
        layout.addWidget(QLabel("Synthetic telemetry and offline engineering analysis"))
        layout.addSpacing(24)
        message = QLabel(
            "Phase 1: Project initialization\n\n"
            "The Python desktop application is ready.\n"
            "No telemetry session is running.\n"
            "Sensor acquisition, backend communication, and engineering pages "
            "will be added in later development phases."
        )
        message.setWordWrap(True)
        layout.addWidget(message)
        layout.addStretch()
        self.setCentralWidget(content)
        self.statusBar().showMessage(f"AeroTest {__version__} | Initialization only")
