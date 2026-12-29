"""Isolated QApplication acceptance against the actual Phase 6 backend."""
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import time
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from aerotest.gui import MainWindow


def main(port, visual=False):
    app = QApplication(["phase6-acceptance"])
    errors = []
    sys.excepthook = lambda *info: (errors.append(str(info[1])), sys.__excepthook__(*info))
    with tempfile.TemporaryDirectory() as folder:
        os.environ["AEROTEST_PROFILE_DIR"] = folder
        window = MainWindow(port)
        window.show()
        def until(predicate, timeout=7):
            deadline = time.monotonic() + timeout
            while not predicate() and time.monotonic() < deadline:
                QTest.qWait(10)
            assert not errors, errors
            assert predicate(), f"Deadline: {window.model.connection}/{window.model.acquisition} {window.aircraft_page.feedback.text()}"
        def capture(name):
            if visual:
                QTest.qWait(100)
                assert window.grab().save(str(Path(__file__).resolve().parents[2] / "build" / f"phase6-{name}.png"))
        try:
            model, work, aircraft, sensors = window.model, window.workspace, window.aircraft_page, window.sensor_page
            window.controller.connect_backend(port)
            until(lambda: window.controller.can_configure() and model.active_profile is not None)
            assert len(window.draft.profile["sensors"]) == 9  # Existing schema 1 backend is manageable immediately.
            work.buttons["start"].click()
            until(lambda: model.samples >= 9 and work.buttons["stop"].isEnabled())
            window.navigation.modules.setCurrentRow(4)
            sensors.refresh()
            assert sensors.table.rowCount() == 9
            assert sensors.table.item(0, 2).text() != "—"
            work.buttons["stop"].click()
            until(window.controller.can_configure)
            window.navigation.modules.setCurrentRow(1)
            aircraft.category.setCurrentIndex(aircraft.category.findData("helicopter"))
            aircraft.create()
            assert aircraft.collect()["sensors"][2]["baseline"] == window.draft.profile["sensors"][2]["baseline"]
            aircraft.name.setText("Educational rotorcraft fixture")
            aircraft.identification.setText("TEST-6")
            aircraft.manual_inputs["altitude-1"].spin.setValue(5000)
            aircraft.environment.fields["wind_speed_mps"].spin.setValue(10)
            aircraft.environment.fields["altimeter"].spin.setValue(30.05)
            aircraft.environment.scenario.setCurrentText("crosswind")
            aircraft.save()
            assert len(window.profiles.list()) == 1
            aircraft.environment.setting_unit.setCurrentText("hPa")
            assert aircraft.environment.fields["altimeter"].value() == 30.05
            aircraft.environment.setting_unit.setCurrentText("inHg")
            capture("aircraft")
            aircraft.tabs.setCurrentIndex(1)
            capture("environment")
            aircraft.tabs.setCurrentIndex(2)
            capture("prescribed")
            until(window.controller.can_configure)
            aircraft.apply()
            until(lambda: model.config_revision == 1 and len(work.cards) == 20)
            assert "acknowledged" in aircraft.feedback.text()
            assert "Educational rotorcraft" in work.active_profile.text()
            assert model.channels["gust_speed-1"].metadata["enabled"] is False
            assert model.quality("gust_speed-1") == "disabled"
            window.navigation.modules.setCurrentRow(0)
            until(lambda: work.buttons["start"].isEnabled())
            work.buttons["start"].click()
            until(lambda: model.samples >= 20 and work.buttons["stop"].isEnabled())
            altitude = model.channels["altitude-1"].sample["value"]
            assert math.isclose(altitude, 1524., rel_tol=1e-12), repr(altitude)
            assert model.channels["altimeter_setting-1"].sample["value"] == 30.05
            assert work.cards["ias-1"].unit.text() == "kt"
            assert model.channels["gust_speed-1"].sample is None
            work.graph.channel.setCurrentIndex(work.graph.channel.findData("groundspeed-1"))
            window.refresh()
            capture("dashboard")
            work.buttons["stop"].click()
            until(window.controller.can_configure)
            window.navigation.modules.setCurrentRow(4)
            sensors.sensor.setCurrentIndex(sensors.sensor.findData("accelerometer-1"))
            sensors.components[1].spin.setValue(3.25)
            sensors.stage()
            sensors.sensor.setCurrentIndex(sensors.sensor.findData("gps_status-1"))
            sensors.boolean.setChecked(False)
            sensors.stage()
            sensors.sensor.setCurrentIndex(sensors.sensor.findData("ias-1"))
            sensors.enabled.setChecked(False)
            sensors.stage()
            sensors.apply()
            until(lambda: model.config_revision == 2 and len(model.channels) == 20 and work._catalog_revision == model.catalog_revision)
            assert model.samples == 0
            assert model.quality("ias-1") == "disabled"
            assert work.graph.channel.findData("ias-1") == -1
            until(lambda: work.buttons["start"].isEnabled())
            work.buttons["start"].click()
            until(lambda: model.samples >= 20 and work.buttons["stop"].isEnabled())
            assert model.channels["ias-1"].sample is None
            assert model.channels["gps_status-1"].sample["value"] is False
            assert model.channels["accelerometer-1"].sample["value"][1] == 3.25
            sensors.refresh()
            capture("sensors")
            window.resize(960, 640)
            QTest.qWait(100)
            capture("sensors-compact")
            sensors.table.horizontalScrollBar().setValue(sensors.table.horizontalScrollBar().maximum())
            sensors.editor_scroll.verticalScrollBar().setValue(sensors.editor_scroll.verticalScrollBar().maximum())
            capture("sensors-compact-detail")
            work.buttons["stop"].click()
            until(window.controller.can_configure)
            bad = json.loads(json.dumps(window.draft.profile))
            bad["sensors"][0]["baseline"] = 999999
            assert window.controller.configure_profile(bad)
            until(lambda: not window.controller.pending)
            assert model.config_revision == 2
            assert "rejected" in aircraft.feedback.text()
            window.navigation.modules.setCurrentRow(1)
            aircraft.tabs.setCurrentIndex(0)
            aircraft.restore()
            assert aircraft.environment.fields["altimeter"].value() == 29.92
            aircraft.cancel()
            assert aircraft.environment.fields["altimeter"].value() == 30.05
            second = __import__("aerotest.profiles", fromlist=["default_profile"]).default_profile("business_jet")
            second["sensors"] = second["sensors"][:2]
            window.draft.replace(second)
            until(window.controller.can_configure)
            aircraft.apply()
            until(lambda: model.config_revision == 3 and len(work.cards) == 2)
            assert not model.samples
            assert window.pages.currentWidget() is aircraft
            assert not errors
            print(json.dumps(dict(result="passed", revision=model.config_revision, channels=len(work.cards))))
        finally:
            window.close()
            app.processEvents()
    return 0


if __name__ == "__main__":
    if sys.argv[1] == "visual":
        from aerotest.launcher import local_backend
        from test_communication import BACKEND, PROFILE
        with local_backend(BACKEND, PROFILE, 0, 300000) as (port, process):
            result = main(port, visual=True)
        assert process.returncode == 0
        raise SystemExit(result)
    raise SystemExit(main(int(sys.argv[1])))
