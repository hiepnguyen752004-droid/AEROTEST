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

    def set_system(self, system):
        raw = self.value()
        self.display.system = system
        self.set_value(raw, spec=self.display.spec(self.metadata))


class TestConditionsPanel(QWidget):
    """Configured static test inputs, separate from aircraft specifications."""
    def __init__(self):
        super().__init__()
        form = QFormLayout(self)
        self.fields = {}
        for key, title, kind, unit in [
            ("altitude_m", "Test altitude", "altitude", "m"),
            ("engine_rpm", "Test engine RPM", "configured_rpm", "RPM"),
            ("heading_deg", "Aircraft heading (true north, clockwise)", "heading", "deg"),
            ("altimeter", "Altimeter pressure setting", "altimeter_setting", "inHg")]:
            field = MeasurementInput(kind, unit)
            field.spin.setAccessibleName(title)
            self.fields[key] = field
            form.addRow(title, field)
        self.heading_available = QCheckBox("Heading supplied (required for relative wind)")
        self.heading_available.toggled.connect(self.fields["heading_deg"].setEnabled)
        form.addRow(self.heading_available)
        self.setting_unit = QComboBox()
        self.setting_unit.addItems(["inHg", "hPa"])
        self.setting_unit.currentTextChanged.connect(self._setting_unit)
        form.addRow("Setting input unit", self.setting_unit)

    def _setting_unit(self, unit):
        field = self.fields["altimeter"]
        field.set_value(field.value(), spec=DisplayUnits.setting_spec(unit))

    def load(self, profile):
        t = profile["test_conditions"]
        for key, field in self.fields.items():
            field.set_value(t["altimeter_centi_inhg"] / 100 if key == "altimeter" else t[key] or 0.)
        self.heading_available.setChecked(t["heading_deg"] is not None)
        self.fields["heading_deg"].setEnabled(t["heading_deg"] is not None)

    def collect(self, profile):
        t = profile["test_conditions"]
        for key, field in self.fields.items():
            if key == "altimeter":
                t["altimeter_centi_inhg"] = round(field.value() * 100)
            else:
                t[key] = field.value()
        if not self.heading_available.isChecked():
            t["heading_deg"] = None
        sync_environment(profile)


class EnvironmentPanel(QWidget):
    """Profile defaults, not an atmospheric solver or flight scenario engine."""
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        note = QLabel("Configured environment. Heading and wind direction use clockwise degrees from true north. "
                      "Wind direction is meteorological FROM. Relative wind is calculated by C++ only when heading is supplied. "
                      "Gust is a separate fixed diagnostic channel and is excluded from the steady wind projection.")
        note.setWordWrap(True)
        layout.addWidget(note)
        form = QFormLayout()
        self.fields = {}
        for key, title, kind, unit in [
            ("wind_direction_deg", "Wind from direction", "wind_direction", "deg"),
            ("wind_speed_mps", "Wind speed", "wind_speed", "m/s"),
            ("temperature_k", "Outside air temperature", "outside_air_temperature", "K"),
            ("pressure_pa", "Atmospheric pressure (raw)", "pressure", "Pa"),
            ("gust_speed_mps", "Gust speed (fixed demo)", "gust_speed", "m/s")]:
            field = MeasurementInput(kind, unit)
            field.spin.setAccessibleName(title)
            self.fields[key] = field
            form.addRow(title, field)
        self.gust = QCheckBox("Enable independent fixed gust indication")
        form.addRow(self.gust)
        layout.addLayout(form)
        layout.addStretch()

    def load(self, profile):
        e = profile["environment"]
        for key, field in self.fields.items():
            field.set_value(e[key])
        self.gust.setChecked(e["gust_enabled"])

    def collect(self, profile):
        e = profile["environment"]
        for key, field in self.fields.items():
            e[key] = field.value()
        e["gust_enabled"] = self.gust.isChecked()
        sync_environment(profile)
