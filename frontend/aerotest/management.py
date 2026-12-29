"""Aircraft library/draft editing and sensor management; acquisition stays in C++."""
import copy
from pathlib import Path
import uuid
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
    QLineEdit, QComboBox, QSpinBox, QCheckBox, QPushButton, QTabWidget, QScrollArea,
    QFileDialog, QMessageBox, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView)
from aerotest.configuration_widgets import EnvironmentPanel, MeasurementInput
from aerotest.display_units import DisplayUnits, DisplaySpec
from aerotest.profiles import (CATEGORIES, CHANNELS, ProfileRepository, default_profile,
                              validate_profile, upgrade_profile, sensor_template, set_baseline)


def scroll(widget):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(widget)
    return area


class ProfileDraft(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.profile = default_profile()
        self.clean = copy.deepcopy(self.profile)
        self.touched = False
        self.backend_origin = None

    def replace(self, profile, *, checkpoint=False):
        validate_profile(profile)
        if profile["profile_id"] != self.profile["profile_id"]:
            self.backend_origin = None
        self.profile = copy.deepcopy(profile)
        self.touched = True
        if checkpoint:
            self.clean = copy.deepcopy(profile)
        self.changed.emit()


class AircraftManagement(QWidget):
    def __init__(self, controller, model, draft, repository):
        super().__init__()
        self.controller, self.model, self.draft, self.repository = controller, model, draft, repository
        layout = QVBoxLayout(self)
        title = QLabel("Aircraft Management")
        title.setObjectName("title")
        layout.addWidget(title)
        self.active = QLabel("Active backend aircraft: awaiting connection")
        self.active.setWordWrap(True)
        layout.addWidget(self.active)
        self.feedback = QLabel("Saved defaults, current draft and acknowledged backend configuration are separate. Apply after Stop/drain.")
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)
        row = QHBoxLayout()
        self.library = QComboBox()
        self.library.setMinimumContentsLength(10)
        self.library.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        row.addWidget(self.library, 1)
        for title, action in [("Load saved", self.load_saved), ("Load active", self.load_active),
                              ("Import JSON", self.import_profile), ("Export JSON", self.export_profile)]:
            button = QPushButton(title)
            button.clicked.connect(lambda checked=False, operation=action: self.perform(operation))
            row.addWidget(button)
        layout.addLayout(row)
        self.tabs = QTabWidget()
        form_page = QWidget()
        form = QFormLayout(form_page)
        self.name, self.identification, self.engine = QLineEdit(), QLineEdit(), QLineEdit()
        self.category = QComboBox()
        for key, (name, *_) in CATEGORIES.items():
            self.category.addItem(name, key)
        self.engines = QSpinBox()
        self.engines.setRange(0, 16)
        self.units = QComboBox()
        self.units.addItems(DisplayUnits.SYSTEMS)
        for title, widget in [("Aircraft name", self.name), ("Identification", self.identification),
            ("Category / new preset", self.category), ("Engine type", self.engine), ("Number of engines", self.engines),
            ("Default dashboard units", self.units)]:
            widget.setAccessibleName(title)
            form.addRow(title, widget)
        self.tabs.addTab(scroll(form_page), "Aircraft")
        self.environment = EnvironmentPanel()
        self.tabs.addTab(scroll(self.environment), "Environment")
        self.manual_page = QWidget()
        self.manual_form = QFormLayout(self.manual_page)
        self.manual_inputs = {}
        self.tabs.addTab(scroll(self.manual_page), "Prescribed instruments")
        layout.addWidget(self.tabs, 1)
        row = QHBoxLayout()
        for title, action in [("Create", self.create), ("Duplicate", self.duplicate),
                              ("Delete saved", self.delete), ("Restore factory", self.restore)]:
            button = QPushButton(title)
            button.clicked.connect(lambda checked=False, operation=action: self.perform(operation))
            row.addWidget(button)
        layout.addLayout(row)
        row = QHBoxLayout()
        for title, action in [("Save defaults locally", self.save), ("Cancel draft edits", self.cancel)]:
            button = QPushButton(title)
            button.clicked.connect(lambda checked=False, operation=action: self.perform(operation))
            row.addWidget(button)
        self.apply_button = QPushButton("Apply to backend")
        self.apply_button.setObjectName("primary")
        self.apply_button.clicked.connect(lambda: self.perform(self.apply))
        row.addWidget(self.apply_button)
        layout.addLayout(row)
        draft.changed.connect(self.reload)
        controller.configuration_finished.connect(self._configured)
        self.perform(self.refresh_library)
        self.reload()

    def perform(self, operation):
        try:
            operation()
        except (ValueError, OSError, KeyError, TypeError) as error:
            self.feedback.setText(f"Rejected: {error}")

    def refresh_library(self, selected=None):
        self.library.clear()
        self.library.addItem("Choose a saved profile…", None)
        for profile in self.repository.list():
            self.library.addItem(f"{profile['name']} · {profile['identification']}", profile["profile_id"])
        if selected:
            self.library.setCurrentIndex(max(0, self.library.findData(selected)))

    def reload(self):
        profile = self.draft.profile
        self.name.setText(profile["name"])
        self.identification.setText(profile["identification"])
        self.category.setCurrentIndex(self.category.findData(profile["category"]))
        self.engine.setText(profile["engine_type"])
        self.engines.setValue(profile["engine_count"])
        self.units.setCurrentText(profile["display_units"])
        self.environment.load(profile)
        while self.manual_form.rowCount():
            self.manual_form.removeRow(0)
        note = QLabel("Independent prescribed baselines; no air-data, atmosphere or engine coupling. "
                      "Availability, ranges, noise, XYZ and Boolean channels are edited on Sensor Management.")
        note.setWordWrap(True)
        self.manual_form.addRow(note)
        self.manual_inputs = {}
        for sensor in profile["sensors"]:
            if sensor["kind"] not in ("altitude", "airspeed", "ias", "tas", "groundspeed", "engine_rpm", "temperature", "fuel_level", "headwind", "tailwind", "crosswind"):
                continue
            field = MeasurementInput(sensor["kind"], sensor["unit"])
            field.set_value(sensor["baseline"])
            field.setEnabled(sensor["enabled"])
            field.spin.setAccessibleName(sensor["name"])
            self.manual_inputs[sensor["id"]] = field
            self.manual_form.addRow(f"{sensor['name']} [{sensor['id']}]", field)

    def collect(self):
        profile = copy.deepcopy(self.draft.profile)
        profile.update(name=self.name.text(), identification=self.identification.text(), category=self.category.currentData(),
                       engine_type=self.engine.text(), engine_count=self.engines.value(), display_units=self.units.currentText())
        for sensor in profile["sensors"]:
            if sensor["id"] in self.manual_inputs:
                set_baseline(profile, sensor, self.manual_inputs[sensor["id"]].value())
        self.environment.collect(profile)
        validate_profile(profile)
        return profile

    def stage(self):
        self.draft.replace(self.collect())

    def create(self):
        self.draft.replace(default_profile(self.category.currentData()), checkpoint=True)
        self.feedback.setText("Created an unsaved educational draft. Save defaults locally or apply to the backend.")

    def save(self):
        profile = self.collect()
        self.repository.save(profile)
        self.draft.replace(profile, checkpoint=True)
        self.refresh_library(profile["profile_id"])
        self.feedback.setText("Defaults saved locally. Active backend configuration is unchanged until Apply is acknowledged.")

    def load_saved(self):
        if self.library.currentData() is None:
            raise ValueError("Choose a saved profile")
        self.draft.replace(self.repository.load(self.library.currentData()), checkpoint=True)
        self.feedback.setText("Saved defaults loaded into the draft; Apply activates them.")

    def load_active(self):
        if not self.model.active_profile:
            raise ValueError("Connect to a backend reporting its profile first")
        self.draft.replace(upgrade_profile(self.model.active_profile), checkpoint=True)
        self.draft.backend_origin = copy.deepcopy(self.model.active_profile)
        self.feedback.setText("Acknowledged backend profile loaded as an editable draft; legacy schema 1 is explicitly migrated to schema 2.")

    def duplicate(self):
        profile = self.repository.duplicate(self.collect())
        self.draft.replace(profile, checkpoint=True)
        self.refresh_library(profile["profile_id"])
        self.feedback.setText("Duplicate saved with a new profile ID; active backend unchanged.")

    def delete(self):
        profile_id = self.library.currentData()
        if not profile_id:
            raise ValueError("Choose a saved profile to delete")
        if QMessageBox.question(self, "Delete saved profile", "Delete this local saved profile? The active backend snapshot is retained.") != QMessageBox.StandardButton.Yes:
            return
        self.repository.delete(profile_id)
        self.refresh_library()
        self.feedback.setText("Saved profile deleted. Existing draft and acknowledged backend snapshot are retained.")

    def restore(self):
        profile = default_profile(self.category.currentData(), profile_id=self.draft.profile["profile_id"])
        profile.update(name=self.name.text(), identification=self.identification.text())
        self.draft.replace(profile)
        self.feedback.setText("Factory defaults restored to the draft. Save/Apply is still required.")

    def cancel(self):
        self.draft.replace(self.draft.clean, checkpoint=True)
        self.feedback.setText("Unapplied edits cancelled; restored the last loaded, saved or backend-acknowledged snapshot.")

    def import_profile(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import educational profile", "", "JSON profiles (*.json)")
        if path:
            profile = self.repository.import_file(path)
            self.draft.replace(profile, checkpoint=True)
            self.refresh_library(profile["profile_id"])
            self.feedback.setText("JSON imported and saved under a new ID. Apply is required to activate it.")

    def export_profile(self):
        profile = self.collect()
        path, _ = QFileDialog.getSaveFileName(self, "Export educational profile", "profile.json", "JSON profiles (*.json)")
        if path:
            self.repository.export_file(profile, path)
            self.feedback.setText("Draft exported as profile schema 2 JSON.")

    def apply(self):
        profile = self.collect()
        self.draft.replace(profile)
        if self.controller.configure_profile(profile):
            self.feedback.setText("Configuration submitted; waiting for backend acknowledgment. Measurements have not been changed locally.")

    def _configured(self, accepted, payload):
        if accepted:
            self.draft.replace(upgrade_profile(payload["profile"]), checkpoint=True)
            self.feedback.setText(f"Backend acknowledged configuration revision {payload['config_revision']}. Ready for Start; save defaults separately.")
        else:
            self.feedback.setText(f"Backend rejected configuration: {payload.get('code')}: {payload.get('detail')}")

    def refresh(self):
        profile = self.model.active_profile
        self.active.setText(f"Active backend aircraft: {profile['name']} · {profile.get('identification', 'legacy')} · revision {self.model.config_revision}"
                            if profile else "Active backend aircraft: unavailable; connect from Live Dashboard")
        self.apply_button.setEnabled(self.controller.can_configure())


class SensorManagement(QWidget):
    def __init__(self, model, draft, aircraft):
        super().__init__()
        self.model, self.draft, self.aircraft = model, draft, aircraft
        layout = QVBoxLayout(self)
        title = QLabel("Sensor Management")
        title.setObjectName("title")
        layout.addWidget(title)
        self.feedback = QLabel("Edit draft sensors, then Update draft and Apply to backend. Stop/drain is required. Values below come only from the acknowledged active profile.")
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)
        self.table = QTableWidget(0, 12)
        self.table.setHorizontalHeaderLabels(["ID", "Name / type", "Current value", "Unit", "Hz", "Range (raw)", "Noise σ (raw)", "Warning thresholds (raw)", "Enabled", "Validity", "Freshness", "Range finding"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.setMinimumHeight(160)
        layout.addWidget(self.table, 1)
        editor = QWidget()
        form = QFormLayout(editor)
        self.editor_form = form
        self.sensor = QComboBox()
        form.addRow("Draft sensor", self.sensor)
        self.name = QLineEdit()
        form.addRow("Name", self.name)
        self.enabled = QCheckBox("Enabled for next acquisition")
        form.addRow(self.enabled)
        self.frequency = MeasurementInput("frequency", "Hz")
        form.addRow("Sampling frequency", self.frequency)
        self.components = []
        for axis in "XYZ":
            field = MeasurementInput("scalar", "1")
            self.components.append(field)
            form.addRow(f"Prescribed value {axis}", field)
        self.boolean = QCheckBox("Boolean value: fix available")
        form.addRow(self.boolean)
        self.noise = MeasurementInput("scalar", "1")
        self.minimum = MeasurementInput("scalar", "1")
        self.maximum = MeasurementInput("scalar", "1")
        self.warning_low = MeasurementInput("scalar", "1")
        self.warning_high = MeasurementInput("scalar", "1")
        self.low_enabled, self.high_enabled = QCheckBox("Use lower warning threshold"), QCheckBox("Use upper warning threshold")
        for label, widget in [("Noise standard deviation (raw unit)", self.noise), ("Configured minimum (raw unit)", self.minimum),
            ("Configured maximum (raw unit)", self.maximum), ("Lower threshold", self.warning_low), ("", self.low_enabled),
            ("Upper threshold", self.warning_high), ("", self.high_enabled)]:
            form.addRow(label, widget)
        self.editor_scroll = scroll(editor)
        layout.addWidget(self.editor_scroll, 1)
        row = QHBoxLayout()
        for title, operation in [("Update draft", self.stage), ("Cancel sensor edits", self.load_sensor), ("Apply to backend", self.apply)]:
            button = QPushButton(title)
            button.clicked.connect(lambda checked=False, action=operation: self.perform(action))
            row.addWidget(button)
        layout.addLayout(row)
        row = QHBoxLayout()
        self.new_kind = QComboBox()
        self.new_kind.addItems(CHANNELS)
        row.addWidget(self.new_kind)
        for title, operation in [("Add channel", self.add), ("Remove draft channel", self.remove)]:
            button = QPushButton(title)
            button.clicked.connect(lambda checked=False, action=operation: self.perform(action))
            row.addWidget(button)
        layout.addLayout(row)
        self.sensor.currentIndexChanged.connect(self.load_sensor)
        draft.changed.connect(self.reload)
        self.reload()

    def perform(self, operation):
        try:
            operation()
        except (ValueError, OSError, KeyError, TypeError) as error:
            self.feedback.setText(f"Rejected: {error}")

    def reload(self):
        previous = self.sensor.currentData()
        self.sensor.blockSignals(True)
        self.sensor.clear()
        for sensor in self.draft.profile["sensors"]:
            self.sensor.addItem(f"{sensor['name']} · {sensor['id']} [{sensor['unit']}]", sensor["id"])
        self.sensor.setCurrentIndex(max(0, self.sensor.findData(previous)))
        self.sensor.blockSignals(False)
        self.load_sensor()

    def selected(self):
        return next(sensor for sensor in self.draft.profile["sensors"] if sensor["id"] == self.sensor.currentData())

    def load_sensor(self):
        if not self.sensor.count():
            return
        sensor = self.selected()
        self.name.setText(sensor["name"])
        self.enabled.setChecked(sensor["enabled"])
        self.frequency.set_value(1e9 / sensor["interval_ns"])
        values = sensor["baseline"] if isinstance(sensor["baseline"], list) else [sensor["baseline"]]
        for i, field in enumerate(self.components):
            field.spec = self.model.display.spec(dict(kind=sensor["kind"], unit=sensor["unit"]))
            field.set_value(values[i] if i < len(values) else 0)
            field.setEnabled(i < len(values) and sensor["kind"] != "gps_status")
            self.editor_form.setRowVisible(field, i < len(values) and sensor["kind"] != "gps_status")
        self.editor_form.labelForField(self.components[0]).setText("Prescribed value X" if len(values) == 3 else "Prescribed value")
        self.boolean.setEnabled(sensor["kind"] == "gps_status")
        self.editor_form.setRowVisible(self.boolean, sensor["kind"] == "gps_status")
        self.boolean.setChecked(bool(values[0]))
        for field in (self.noise, self.minimum, self.maximum, self.warning_low, self.warning_high):
            field.spec = DisplaySpec(sensor["unit"], decimals=3)
        self.noise.set_value(sensor.get("noise_stddev", 0))
        self.minimum.set_value(sensor["range_min"])
        self.maximum.set_value(sensor["range_max"])
        self.warning_low.set_value(sensor.get("warning_min") if sensor.get("warning_min") is not None else sensor["range_min"])
        self.warning_high.set_value(sensor.get("warning_max") if sensor.get("warning_max") is not None else sensor["range_max"])
        self.low_enabled.setChecked(sensor.get("warning_min") is not None)
        self.high_enabled.setChecked(sensor.get("warning_max") is not None)

    def stage(self):
        profile = copy.deepcopy(self.draft.profile)
        sensor = next(s for s in profile["sensors"] if s["id"] == self.sensor.currentData())
        sensor.update(name=self.name.text(), enabled=self.enabled.isChecked(), range_min=self.minimum.value(), range_max=self.maximum.value(),
            noise_stddev=self.noise.value(), warning_min=self.warning_low.value() if self.low_enabled.isChecked() else None,
            warning_max=self.warning_high.value() if self.high_enabled.isChecked() else None)
        if self.frequency.dirty:
            if self.frequency.value() <= 0:
                raise ValueError("Sampling frequency must be positive")
            sensor["interval_ns"] = round(1e9 / self.frequency.value())
        value = [field.value() for field in self.components] if isinstance(sensor["baseline"], list) else self.components[0].value()
        if sensor["kind"] == "gps_status":
            value = int(self.boolean.isChecked())
        if sensor["kind"] == "gust_speed":
            profile["environment"]["gust_enabled"] = sensor["enabled"]
        set_baseline(profile, sensor, value)
        self.draft.replace(profile)
        self.feedback.setText("Sensor draft updated. Apply to backend, or save profile defaults on Aircraft Management.")

    def apply(self):
        self.stage()
        self.aircraft.apply()

    def add(self):
        profile = copy.deepcopy(self.draft.profile)
        kind = self.new_kind.currentText()
        sensor = sensor_template(kind, f"{kind}-{uuid.uuid4().hex[:8]}")
        profile["sensors"].append(sensor)
        from aerotest.profiles import sync_environment
        sync_environment(profile)
        self.draft.replace(profile)
        self.sensor.setCurrentIndex(self.sensor.findData(sensor["id"]))

    def remove(self):
        profile = copy.deepcopy(self.draft.profile)
        profile["sensors"] = [s for s in profile["sensors"] if s["id"] != self.sensor.currentData()]
        self.draft.replace(profile)

    def refresh(self):
        sensors = self.draft.profile["sensors"]
        self.table.setRowCount(len(sensors))
        same = bool(self.model.active_profile and (self.model.active_profile.get("profile_id") == self.draft.profile["profile_id"] or
                    self.model.active_profile == self.draft.backend_origin))
        for row, sensor in enumerate(sensors):
            state = self.model.channels.get(sensor["id"]) if same else None
            sample = state.sample if state else None
            metadata = dict(kind=sensor["kind"], unit=sensor["unit"])
            spec = self.model.display.spec(metadata)
            values = [sensor["id"], f"{sensor['name']} / {sensor['kind']}", self.model.display.format(sample["value"], metadata) if sample else "—",
                spec.unit, f"{1e9/sensor['interval_ns']:.6g}", f"{sensor['range_min']:g} .. {sensor['range_max']:g} {sensor['unit']}",
                f"{sensor.get('noise_stddev', 0):g} {sensor['unit']}", f"{sensor.get('warning_min')} .. {sensor.get('warning_max')} {sensor['unit']}",
                "Enabled" if sensor["enabled"] else "Disabled", sample["validity"] if sample else "unknown",
                self.model.freshness(sensor["id"]) if state else "Not active / awaiting apply", str(sample["findings"].get("out_of_range", False)) if sample else "—"]
            for col, text in enumerate(values):
                item = self.table.item(row, col)
                if item is None:
                    item = QTableWidgetItem()
                    self.table.setItem(row, col, item)
                item.setText(text)
                item.setToolTip(text)
        self.table.resizeRowsToContents()
