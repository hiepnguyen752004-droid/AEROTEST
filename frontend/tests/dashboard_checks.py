"""Executable isolated Qt acceptance harness; not an application feature."""
import json
import sys
import time
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from aerotest.gui import MainWindow
from test_protocol import sample


def main():
    app = QApplication(["dashboard-acceptance"])
    mode, port = sys.argv[1], int(sys.argv[2])
    window = MainWindow(port)
    window.show()
    exceptions = []
    def report_exception(*info):
        exceptions.append(str(info[1]))
        sys.__excepthook__(*info)
    sys.excepthook = report_exception
    def until(predicate, timeout=7):
        deadline = time.monotonic() + timeout
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(10)
        assert not exceptions, exceptions
        assert predicate(), f"Qt deadline: {window.model.connection}/{window.model.acquisition}"
    ticks = []
    timer = QTimer()
    timer.setInterval(10)
    timer.timeout.connect(lambda: ticks.append(1))
    timer.start()
    try:
        work, model = window.workspace, window.model
        assert work.connect_button.isEnabled()
        assert not any(button.isEnabled() for button in work.buttons.values())
        if mode == "widgets":
            a = sample()
            a.update(sequence=0, sim_time_ns=0)
            b = sample([1., 2., 3.], "vector3", "accelerometer")
            b["channel"]["sensor_id"] = "axes"
            b.update(sequence=1, sim_time_ns=100000000)
            model.catalog([a["channel"], b["channel"]])
            model.begin_session("fixture")
            model.connection = "connected"
            model.acquisition = "running"
            model.ingest("fixture", [a, b])
            window.refresh()
            assert len(work.cards) == 2 and work.sensors.rowCount() == 2
            assert work.cards["future"].value.text() == "29.92"
            work.graph.channel.setCurrentIndex(1)
            window.refresh()
            assert len(work.graph.curves[2].getData()[0]) == 1
            work.graph.history.setCurrentIndex(0)
            assert model.history_seconds == 10
            work.graph.follow.setChecked(False)
            work.graph.plot.setXRange(-5, 5, padding=0)
            work.graph.plot.setYRange(-2, 5, padding=0)
            window.refresh()
            assert abs(work.graph.plot.viewRange()[0][0] + 5) < .01
            work.graph.auto.click()
            window.refresh()
            assert work.graph.follow.isChecked()
            window.resize(960, 640)
            QTest.qWait(120)
            assert work.graph.width() <= work.width()
            assert work._columns <= 3
            assert window.navigation.modules.count() == 11
            assert not window.navigation.modules.item(1).flags().value
            assert window.devicePixelRatioF() >= 1.5
        elif mode == "unavailable":
            window.controller.client.timeout_ms = 200
            work.connect_button.click()
            until(lambda: model.connection == "retrying")
            assert not work.buttons["start"].isEnabled()
            work.disconnect_button.click()
            assert model.connection == "disconnected"
            assert work.connect_button.isEnabled()
            assert any(e[2] == "ERROR" for e in model.events)
        else:
            work.connect_button.click()
            until(lambda: work.buttons["start"].isEnabled() and len(work.cards) == 9)
            work.buttons["start"].click()
            assert not work.buttons["pause"].isEnabled()  # Pending command is not confirmation.
            until(lambda: model.samples >= 20 and work.buttons["pause"].isEnabled())
            until(lambda: bool(model.statistics) and work.buttons["pause"].isEnabled())
            if mode == "visual":
                window.refresh()
                QTest.qWait(150)
                folder = Path(__file__).resolve().parents[2] / "build"
                assert window.grab().save(str(folder / "phase5-dashboard-live.png"))
                window.resize(960, 640)
                QTest.qWait(150)
                assert window.grab().save(str(folder / "phase5-dashboard-compact.png"))
                work.tabs.setCurrentIndex(1)
                QTest.qWait(100)
                assert window.grab().save(str(folder / "phase5-dashboard-statistics.png"))
                work.tabs.setCurrentIndex(2)
                QTest.qWait(100)
                assert window.grab().save(str(folder / "phase5-dashboard-events.png"))
                work.tabs.setCurrentIndex(0)
                until(lambda: work.buttons["pause"].isEnabled())
            work.buttons["pause"].click()
            until(lambda: model.acquisition == "paused" and not window.controller.pending)
            QTest.qWait(120)
            count = model.samples
            QTest.qWait(120)
            assert model.samples == count
            until(lambda: work.buttons["resume"].isEnabled())
            assert "held" in model.quality("altitude-1")
            work.buttons["resume"].click()
            until(lambda: model.samples > count and work.buttons["stop"].isEnabled())
            window.client.socket.abort()
            window.refresh()
            assert model.quality("altitude-1").startswith("stale")
            until(lambda: work.buttons["start"].isEnabled() and model.session_id is None)
            work.buttons["start"].click()
            until(lambda: model.samples > 0 and work.buttons["stop"].isEnabled())
            work.buttons["stop"].click()
            until(lambda: model.acquisition == "stopped")
            until(lambda: not window.controller.pending)
            until(lambda: work.buttons["start"].isEnabled())
            count = model.samples
            assert count > 0 and window.client.bytes_received > 0
            work.disconnect_button.click()
            window.refresh()
            assert model.connection == "disconnected"
            assert not work.buttons["start"].isEnabled()
            assert model.quality("altitude-1").startswith("stale")
            assert work.cards["altitude-1"].value.text() != "—"
            assert any(e[2] == "ACQUISITION" for e in model.events)
            if mode == "visual":
                QTest.qWait(150)
                assert window.grab().save(str(folder / "phase5-dashboard-disconnected.png"))
        assert ticks
        assert not exceptions, exceptions
        print(json.dumps({"result": "passed", "samples": model.samples, "cards": len(work.cards), "ticks": len(ticks)}))
    finally:
        window.close()
        timer.stop()
        assert not window.refresh_timer.isActive() and not window.client.watchdog.isActive()
        app.processEvents()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
