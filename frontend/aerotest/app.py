"""Argument parsing and lifecycle for the Phase 5 desktop workstation."""

import argparse
import logging

from aerotest import __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AeroTest engineering workstation")
    parser.add_argument("--version", action="version", version=f"AeroTest {__version__}")
    parser.add_argument("--port", type=int, default=45454, help="Loopback backend port (1..65535).")
    parser.add_argument("--connect", action="store_true", help="Connect automatically; never start acquisition automatically.")
    parser.add_argument(
        "--smoke-test", action="store_true",
        help="Show the initialization window, exercise Qt events, and exit automatically.",
    )
    arguments = parser.parse_args(argv)
    if not 1 <= arguments.port <= 65535:
        parser.error("--port must be 1..65535")

    # Parse CLI-only requests before loading GUI libraries.
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from aerotest.gui import MainWindow

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logger = logging.getLogger("aerotest")
    application = QApplication(["aerotest"])
    application.setApplicationName("AeroTest")
    application.setApplicationVersion(__version__)
    window = MainWindow(arguments.port)
    window.show()
    logger.info("event=gui_started version=%s phase=5", __version__)
    application.aboutToQuit.connect(window.controller.shutdown)
    if arguments.connect:
        QTimer.singleShot(0, lambda: window.controller.connect_backend(arguments.port))

    if arguments.smoke_test:
        def finish_smoke_test() -> None:
            visible = window.isVisible()
            logger.info("event=gui_smoke_completed window_visible=%s", visible)
            window.close()
            application.exit(0 if visible else 1)

        QTimer.singleShot(250, finish_smoke_test)

    result = application.exec()
    logger.info("event=gui_stopped exit_code=%s", result)
    return result
