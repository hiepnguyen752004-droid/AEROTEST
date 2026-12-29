"""Executable isolated Qt acceptance harness; not an application feature."""
import json
import os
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
            assert window.navigation.modules.item(1).flags().value
            assert not window.navigation.modules.item(2).flags().value
            assert window.devicePixelRatioF() >= 1.5
        elif mode == "refinement":
            from aerotest.display_units import DisplayUnits
            fixtures = []
            for index, (kind, unit, value) in enumerate([
                ("altitude", "m", 304.8), ("airspeed", "m/s", 50.),
                ("engine_rpm", "rad/s", 251.32741228718345), ("temperature", "K", 300.),
                ("pressure", "Pa", 101325.), ("fuel_level", "1", .8),
                ("accelerometer", "m/s^2", [1., 2., 9.80665]),
                ("gyroscope", "rad/s", [0., .1, .2]), ("gps_status", "1", False)]):
                item = sample(value, "vector3" if isinstance(value, list) else "boolean" if type(value) is bool else "scalar", kind)
                item["channel"].update(sensor_id=kind, name=kind, unit=unit)
                item.update(sequence=index, sim_time_ns=0)
                fixtures.append(item)
            model.catalog([s["channel"] for s in fixtures])
            model.connection = "connected"
            model.begin_session("fixture")
            model.acquisition = "paused"
            model.ingest("fixture", fixtures)
            window.refresh()
            before = list(model.channels["altitude"].history)
            for system, unit, text in [(1, "ft", "1000"), (0, "m", "305")]:
                work.units.setCurrentIndex(system)
                window.refresh()
                assert work.cards["altitude"].value.text() == text
                assert work.cards["altitude"].unit.text() == unit
                assert work.sensors.item(0, 2).text() == unit
                assert work.graph.plot.getAxis("left").labelUnits == unit
                assert work.graph.curves[0].getData()[1][0] == model.display.spec(fixtures[0]["channel"]).convert(304.8)
                assert "Held" in work.graph.freshness.text()
            assert before == list(model.channels["altitude"].history)
            work.graph.channel.setCurrentIndex(6)
            work.graph.component.setCurrentIndex(3)
            window.refresh()
            assert work.graph.curves[2].isVisible() and not work.graph.curves[0].isVisible()
            assert work.cards["accelerometer"].value.text() == "X  1.000\nY  2.000\nZ  9.807"
            work.precision.setCurrentIndex(2)  # One decimal.
            assert work.cards["accelerometer"].value.text() == "X  1.0\nY  2.0\nZ  9.8"
            for width, height in [(960, 640), (1380, 920), (1100, 740), (960, 640)]:
                window.resize(width, height)
                QTest.qWait(150)
                work.card_area.verticalScrollBar().setValue(work.card_area.verticalScrollBar().maximum())
                QTest.qWait(30)
                assert work.cards["gps_status"].visibleRegion().isEmpty() is False
                assert work.card_area.horizontalScrollBar().maximum() == 0
                assert window.workspace_scroll.horizontalScrollBar().maximum() == 0
                assert work.graph.height() >= 280
                window.workspace_scroll.ensureWidgetVisible(work.tabs)
                QTest.qWait(20)
                assert not work.tabs.visibleRegion().isEmpty()
                for card in work.cards.values():
                    assert card.width() >= card.minimumSizeHint().width()
                    assert card.height() >= card.minimumSizeHint().height()
                assert work.sensors.rowCount() == 9
            model.connection = "disconnected"
            window.refresh()
            assert "Stale" in work.graph.freshness.text()
            assert work.sensors.item(0, 5).text() == "valid"
            assert work.sensors.item(0, 6).text().startswith("Stale")
            model.catalog([fixtures[0]["channel"]])
            window.refresh()
            assert len(work.cards) == work.sensors.rowCount() == 1
            model.begin_session("new")
            window.refresh()
            assert "Awaiting data" in work.cards["altitude"].toolTip()
            assert "Raw:" not in work.cards["altitude"].toolTip()
            model.catalog([])
            window.refresh()
            assert "Awaiting data" in work.graph.freshness.text()
            assert work.graph.curves[0].getData()[0] is None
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
            assert model.duration_ns is not None
            work.buttons["start"].click()
            assert not work.buttons["pause"].isEnabled()  # Pending command is not confirmation.
            until(lambda: model.samples >= 20 and work.buttons["pause"].isEnabled())
            until(lambda: bool(model.statistics) and work.buttons["pause"].isEnabled())
            if mode == "visual":
                window.refresh()
                QTest.qWait(150)
                folder = Path(__file__).resolve().parents[2] / "build"
                assert window.grab().save(str(folder / "phase5-dashboard-live.png"))
                work.units.setCurrentIndex(1)
                work.graph.channel.setCurrentIndex(work.graph.channel.findData("gyroscope-1"))
                work.graph.component.setCurrentIndex(3)
                window.refresh()
                QTest.qWait(150)
                assert window.grab().save(str(folder / "phase51-dashboard-aviation.png"))
                work.card_area.verticalScrollBar().setValue(work.card_area.verticalScrollBar().maximum())
                QTest.qWait(100)
                assert window.grab().save(str(folder / "phase51-dashboard-vectors.png"))
                if os.environ.get("AEROTEST_INSPECT_MS"):
                    QTest.qWait(min(45000, int(os.environ["AEROTEST_INSPECT_MS"])))
                window.resize(960, 640)
                QTest.qWait(150)
                assert window.grab().save(str(folder / "phase5-dashboard-compact.png"))
                window.workspace_scroll.verticalScrollBar().setValue(window.workspace_scroll.verticalScrollBar().maximum())
                QTest.qWait(150)
                assert window.grab().save(str(folder / "phase51-dashboard-compact-lower.png"))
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
    if sys.argv[1] == "owned-visual":
        from aerotest.launcher import local_backend
        from test_communication import BACKEND, PROFILE
        with local_backend(BACKEND, PROFILE, 0, 300000) as (port, process):
            sys.argv[1:] = ["visual", str(port)]
            result = main()
        assert process.returncode == 0
        raise SystemExit(result)
    raise SystemExit(main())
