"""Argument parsing and Qt lifecycle; no acquisition or networking in Phase 1."""

import argparse
import logging

from aerotest import __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AeroTest engineering workstation")
    parser.add_argument("--version", action="version", version=f"AeroTest {__version__}")
    parser.add_argument(
        "--smoke-test", action="store_true",
        help="Show the initialization window, exercise Qt events, and exit automatically.",
    )
    arguments = parser.parse_args(argv)

    # Parse CLI-only requests before loading GUI libraries.
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from aerotest.gui import InitializationWindow

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logger = logging.getLogger("aerotest")
    application = QApplication(["aerotest"])
    application.setApplicationName("AeroTest")
    application.setApplicationVersion(__version__)
    window = InitializationWindow()
    window.show()
    logger.info("event=gui_started version=%s phase=1", __version__)

    if arguments.smoke_test:
        def finish_smoke_test() -> None:
            visible = window.isVisible()
            logger.info("event=gui_smoke_completed window_visible=%s", visible)
            application.exit(0 if visible else 1)

        QTimer.singleShot(250, finish_smoke_test)

    result = application.exec()
    logger.info("event=gui_stopped exit_code=%s", result)
    return result
