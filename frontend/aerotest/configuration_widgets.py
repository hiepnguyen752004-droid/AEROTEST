"""Reusable numerical and environmental controls for independent synthetic inputs."""
from PySide6.QtWidgets import (QWidget, QHBoxLayout, QFormLayout, QVBoxLayout, QLabel,
                               QDoubleSpinBox, QComboBox, QCheckBox)
from aerotest.display_units import DisplayUnits, DisplaySpec
from aerotest.profiles import sync_environment


class MeasurementInput(QWidget):
    """Keep the original full-precision input unless the user actually edits it."""
    def __init__(self, kind, unit, parent=None):
        super().__init__(parent)
        self.metadata = dict(kind=kind, unit=unit)
        self.display = DisplayUnits()
        self.display.system = DisplayUnits.SYSTEMS[1]
        self.spec = self.display.spec(self.metadata)
        self.spin = QDoubleSpinBox()
        self.spin.setDecimals(9)
        self.spin.setRange(-1e15, 1e15)
        self.spin.setKeyboardTracking(False)
        self.unit_label = QLabel()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.spin, 1)
        layout.addWidget(self.unit_label)
        self.spin.valueChanged.connect(self._edited)
        self.raw = 0.
        self.dirty = False

    def _edited(self):
        self.dirty = True

    def set_value(self, value, *, spec=None):
        if spec is not None:
            self.spec = spec
        self.raw = value
        self.spin.blockSignals(True)
        decimals = self.spec.decimals if self.spec.decimals is not None else 3
        self.spin.setDecimals(decimals)
        self.spin.setSingleStep(10 ** -decimals)
        self.spin.setValue(self.spec.convert(value))
        self.spin.blockSignals(False)
        self.unit_label.setText(self.spec.unit)
        self.dirty = False

    def value(self):
        self.spin.interpretText()
        return self.spec.inverse(self.spin.value()) if self.dirty else self.raw


class EnvironmentPanel(QWidget):
    """Profile defaults, not an atmospheric solver or flight scenario engine."""
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        note = QLabel("Manually prescribed environmental defaults. Wind presets assign independent indications; "
                      "no heading/wind-vector or atmospheric solution is calculated. Gust speed is a fixed independent demonstration channel.")
        note.setWordWrap(True)
        layout.addWidget(note)
        form = QFormLayout()
        self.fields = {}
        for key, title, kind, unit in [
            ("wind_direction_deg", "Wind from direction", "wind_direction", "deg"),
            ("wind_speed_mps", "Wind speed", "wind_speed", "m/s"),
            ("temperature_k", "Outside air temperature", "outside_air_temperature", "K"),
            ("pressure_pa", "Atmospheric pressure (raw)", "pressure", "Pa"),
            ("altimeter", "Altimeter setting (separate)", "altimeter_setting", "inHg"),
            ("gust_speed_mps", "Gust speed (fixed demo)", "gust_speed", "m/s")]:
            field = MeasurementInput(kind, unit)
            field.spin.setAccessibleName(title)
            self.fields[key] = field
            form.addRow(title, field)
        self.setting_unit = QComboBox()
        self.setting_unit.addItems(["inHg", "hPa"])
        self.setting_unit.currentTextChanged.connect(self._setting_unit)
        form.addRow("Setting input unit", self.setting_unit)
        self.fields["altimeter"].spin.setSingleStep(.01)
        self.gust = QCheckBox("Enable independent fixed gust indication")
        form.addRow(self.gust)
        self.scenario = QComboBox()
        self.scenario.addItems(["custom", "headwind", "tailwind", "crosswind"])
        form.addRow("Independent indication preset", self.scenario)
        layout.addLayout(form)
        layout.addStretch()

    def _setting_unit(self, unit):
        field = self.fields["altimeter"]
        raw = field.value()
        field.set_value(raw, spec=DisplayUnits.setting_spec(unit))
        field.spin.setSingleStep(.3386389 if unit == "hPa" else .01)

    def load(self, profile):
        e = profile["environment"]
        for key, field in self.fields.items():
            field.set_value(e["altimeter_centi_inhg"] / 100 if key == "altimeter" else e[key])
        self.gust.setChecked(e["gust_enabled"])
        self.scenario.setCurrentText(e["demonstration"])

    def collect(self, profile):
        e = profile["environment"]
        for key, field in self.fields.items():
            if key == "altimeter":
                e["altimeter_centi_inhg"] = round(field.value() * 100)
            else:
                e[key] = field.value()
        e["gust_enabled"] = self.gust.isChecked()
        e["demonstration"] = self.scenario.currentText()
        sync_environment(profile)
        if e["demonstration"] != "custom":
            for sensor in profile["sensors"]:
                if sensor["kind"] in ("headwind", "tailwind", "crosswind"):
                    sensor["baseline"] = e["wind_speed_mps"] if sensor["kind"] == e["demonstration"] else 0.
