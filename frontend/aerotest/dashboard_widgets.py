"""Reusable navigation, metadata-driven cards and bounded live plot workspace."""
import math
import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal, QEvent
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QCheckBox, QComboBox, QFrame,
    QGridLayout, QHBoxLayout, QHeaderView, QLabel, QListWidget, QListWidgetItem,
    QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QSplitter, QStatusBar, QTabWidget,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)
from aerotest.dashboard_model import DashboardModel
from aerotest.display_units import DisplayUnits

THEME = """
QWidget { background: #111b2b; color: #e1e9f4; font-family: 'Segoe UI'; font-size: 10pt; }
QFrame#card { background: #1a273a; border: 1px solid #2b3d55; border-radius: 7px; }
QFrame#card QLabel { background: transparent; border: none; }
QLabel#title { font-size: 21pt; font-weight: 600; }
QLabel#section { font-size: 12pt; font-weight: 600; color: #9ad9ed; }
QLabel#value { font-size: 19pt; font-weight: 600; }
QLabel#muted { color: #9caec5; }
QLabel#badge { color: #79d5ca; background: #19353c; padding: 6px 12px; border-radius: 4px; }
QPushButton { background: #25364d; border: 1px solid #425c79; border-radius: 4px; padding: 7px 13px; }
QPushButton:hover { background: #354d69; }
QPushButton:disabled { color: #71829b; background: #182336; border-color: #28394f; }
QPushButton#primary { background: #176d86; border-color: #328da3; }
QPushButton#primary:disabled { background: #24394a; color: #7e92a9; }
QComboBox, QSpinBox { background: #1b2a3e; border: 1px solid #425c79; padding: 5px; border-radius: 4px; }
QListWidget, QTableWidget, QPlainTextEdit { background: #142033; border: 1px solid #2b3d55; selection-background-color: #245371; }
QListWidget::item { padding: 9px 5px; }
QListWidget::item:selected { background: #204762; border-left: 3px solid #69d3e7; }
QHeaderView::section { background: #22334b; color: #c5d8ed; border: none; padding: 7px; }
QTabWidget::pane { border: 1px solid #2b3d55; }
QTabBar::tab { background: #1b2a3e; padding: 8px 14px; }
QTabBar::tab:selected { background: #2c4864; }
QStatusBar { background: #0c1523; color: #9caec5; }
QScrollArea { border: none; }
QSplitter::handle { background: #24364c; height: 5px; }
"""


def label(text: str, style: str = "") -> QLabel:
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    if style:
        widget.setObjectName(style)
    return widget


class Navigation(QWidget):
    MODULES = [("Live Dashboard", 5), ("Aircraft Management", 6), ("Manual Test Mode", 7),
        ("Automatic Test Mode", 9), ("Sensor Management", 6), ("Telemetry Analysis", 11),
        ("Mathematical Analysis", 11), ("Flight Replay", 12),
        ("Verification and Validation", 13), ("Engineering Reports", 14), ("Settings", 10)]

    def __init__(self):
        super().__init__()
        self.setFixedWidth(194)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 16, 8, 8)
        layout.addWidget(label("AEROTEST", "section"))
        layout.addWidget(label("Engineering workstation", "muted"))
        layout.addSpacing(15)
        self.modules = QListWidget()
        self.modules.setWordWrap(True)
        self.modules.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.modules.setAccessibleName("Application navigation")
        for title, phase in self.MODULES:
            item = QListWidgetItem(title if phase in (5, 6) else f"{title}\nPhase {phase} · planned")
            if phase not in (5, 6):
                item.setFlags(Qt.ItemFlag.NoItemFlags)
                item.setForeground(QColor("#899bb3"))
            self.modules.addItem(item)
        self.modules.setCurrentRow(0)
        layout.addWidget(self.modules, 1)
        layout.addWidget(label("SYNTHETIC DATA ONLY\nLocal instrumentation\nNo aircraft control", "muted"))


class WorkstationStatusBar(QStatusBar):
    def __init__(self, version: str):
        super().__init__()
        self.addWidget(label(f"AeroTest {version} · Synthetic instrumentation · Recording: Phase 8"), 1)
        self.traffic = label("RX 0 frames · 0 samples")
        self.addPermanentWidget(self.traffic)

    def update_traffic(self, frames: int, samples: int) -> None:
        self.traffic.setText(f"RX {frames:,} frames · {samples:,} samples")


class MeasurementCard(QFrame):
    def __init__(self, metadata: dict):
        super().__init__()
        self.setObjectName("card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        title = label(metadata["name"])
        title.setWordWrap(True)
        layout.addWidget(title)
        row = QHBoxLayout()
        self.value = label("—", "value")
        self.value.setWordWrap(True)
        if metadata["value_type"] == "vector3":
            self.value.setStyleSheet("font-size: 12pt; font-weight: 600;")
        row.addWidget(self.value, 1)
        self.unit = label(metadata["unit"], "muted")
        row.addWidget(self.unit)
        layout.addLayout(row)
        self.quality = label("Awaiting data", "muted")
        self.stamp = label(metadata["sensor_id"], "muted")
        self.quality.setWordWrap(True)
        self.stamp.setWordWrap(True)
        layout.addWidget(self.quality)
        layout.addWidget(self.stamp)

    def refresh(self, model: DashboardModel, key: str) -> None:
        state = model.channels[key]
        quality = model.quality(key)
        warning = model.warning_status(key)
        if warning:
            quality += f" · {warning}"
        self.value.setText(model.display.format(state.sample["value"], state.metadata) if state.sample else "—")
        self.unit.setText(model.display.spec(state.metadata).unit)
        color = "#f2ba72" if "stale" in quality or "missing" in quality or warning else "#f08a93" if "invalid" in quality else "#82d6c6"
        self.quality.setText(quality.upper())
        self.quality.setStyleSheet(f"color: {color};")
        if state.sample:
            self.stamp.setText(f"{key}  ·  {model.display.time(state.sample['sim_time_ns'])}")
            self.setToolTip(f"Simulation time: {state.sample['sim_time_ns']} ns\nSequence: {state.sample['sequence']}\n"
                            f"Display: {self.value.text()} {self.unit.text()}\n"
                            f"Raw: {state.sample['value']} {state.metadata['unit']}\n"
                            f"Freshness: {model.freshness(key)}\n"
                            f"Source: {state.sample['source_validity']}\nFault: {state.sample['injected_fault']}\n"
                            f"Model: {state.metadata.get('model_version', 'unspecified')}\n"
                            f"Role: {state.metadata.get('role', 'unspecified')} / read-only\n"
                            f"Dependencies: {', '.join(state.metadata.get('dependencies', [])) or 'none declared'}\n"
                            f"Configured range: {model.display.format(state.metadata.get('range_min'), state.metadata)} .. "
                            f"{model.display.format(state.metadata.get('range_max'), state.metadata)} {self.unit.text()}\n"
                            f"Warning thresholds: {model.display.format(state.metadata.get('warning_min'), state.metadata)} .. "
                            f"{model.display.format(state.metadata.get('warning_max'), state.metadata)} {self.unit.text()}")
        else:
            self.stamp.setText(key)
            self.setToolTip(f"{key} · Awaiting data\nRaw unit: {state.metadata['unit']}")


class EngineeringAxis(pg.AxisItem):
    """Fixed decimal ticks with no automatic SI prefix (e.g. ks, kRPM)."""
    def __init__(self, orientation, decimals=3):
        super().__init__(orientation=orientation)
        self.decimals = decimals
        self.enableAutoSIPrefix(False)

    def tickStrings(self, values, scale, spacing):
        # Additional decimals keep tightly zoomed ticks distinguishable.
        decimals = min(9, max(self.decimals, -math.floor(math.log10(spacing)) if spacing > 0 else 0))
        return [f"{value:.{decimals}f}" for value in values]


class TelemetryPlot(QWidget):
    history_changed = Signal(int)

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        toolbar = QHBoxLayout()
        self.channel = QComboBox()
        self.channel.setMinimumContentsLength(8)
        self.channel.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.channel.setAccessibleName("Plot channel")
        toolbar.addWidget(self.channel, 1)
        self.component = QComboBox()
        self.component.addItems(["All axes", "X", "Y", "Z"])
        self.component.setAccessibleName("Vector graph component")
        self.component.currentIndexChanged.connect(lambda _: self.reset_view())
        toolbar.addWidget(self.component)
        layout.addLayout(toolbar)
        toolbar = QHBoxLayout()
        toolbar.addWidget(label("History"))
        self.history = QComboBox()
        self.history.setAccessibleName("Plot history window")
        self.history.addItems(["10 s", "30 s", "60 s", "120 s"])
        self.history.setCurrentIndex(1)
        self.history.currentIndexChanged.connect(lambda _: self.history_changed.emit(int(self.history.currentText().split()[0])))
        toolbar.addWidget(self.history)
        self.follow = QCheckBox("Follow live")
        self.follow.setChecked(True)
        toolbar.addWidget(self.follow)
        self.auto = QPushButton("Auto scale")
        self.auto.clicked.connect(self.reset_view)
        toolbar.addWidget(self.auto)
        layout.addLayout(toolbar)
        self.plot = pg.PlotWidget(background="#111b2b", axisItems={
            "bottom": EngineeringAxis("bottom"), "left": EngineeringAxis("left")})
        self.plot.setMinimumHeight(150)
        self.plot.showGrid(x=True, y=True, alpha=.16)
        self.plot.setLabel("bottom", "Simulation time", units="s")
        self.legend = self.plot.addLegend(offset=(10, 10))
        self.curves = [self.plot.plot(pen=pg.mkPen(color, width=2), name=name)
                       for color, name in zip(("#75d5e7", "#e5b77b", "#b69bea"), ("Value / X", "Y", "Z"))]
        self.plot.getViewBox().sigRangeChangedManually.connect(lambda _: self.follow.setChecked(False))
        layout.addWidget(self.plot, 1)
        self.freshness = label("Awaiting data", "muted")
        layout.addWidget(self.freshness)
        instructions = label("Select a channel · drag to pan · wheel to zoom · Auto scale restores live view", "muted")
        instructions.setWordWrap(True)
        layout.addWidget(instructions)
        self.channel.currentIndexChanged.connect(lambda _: self.reset_view())
        self._render_key = None
        self._legend_dimensions = 3

    def catalog(self, model: DashboardModel) -> None:
        previous = self.channel.currentData()
        self.channel.blockSignals(True)
        self.channel.clear()
        for key, state in model.channels.items():
            if not state.metadata.get("enabled", True):
                continue
            self.channel.addItem(f"{state.metadata['name']} [{model.display.spec(state.metadata).unit}]", key)
        self.channel.setCurrentIndex(max(0, self.channel.findData(previous)))
        self.channel.blockSignals(False)
        self.reset_view()

    def reset_view(self) -> None:
        self.follow.setChecked(True)
        self.plot.enableAutoRange(x=True, y=True)
        self._render_key = None

    def refresh(self, model: DashboardModel) -> None:
        key = self.channel.currentData()
        if key not in model.channels:
            for curve in self.curves:
                curve.clear()
            self.freshness.setText("Awaiting data · select an available channel")
            self.component.setEnabled(False)
            self.plot.setLabel("left", "Measurement", units="")
            return
        state = model.channels[key]
        self.freshness.setText(f"{model.freshness(key)} · Validity: {state.sample['validity'] if state.sample else 'unknown'}")
        render_key = (key, model.revision, self.follow.isChecked(), model.history_seconds,
                      model.display.system, model.display.precision, self.component.currentIndex())
        if render_key == self._render_key:
            return
        self._render_key = render_key
        points = list(state.history)
        dimensions = 3 if state.metadata["value_type"] == "vector3" else 1
        self.component.setEnabled(dimensions == 3)
        selected = self.component.currentIndex() - 1 if dimensions == 3 else -1
        visible = [i for i in range(dimensions) if selected < 0 or selected == i]
        if visible != self._legend_dimensions:
            self.legend.clear()
            for i in visible:
                self.legend.addItem(self.curves[i], "XYZ"[i] if dimensions == 3 else "Value")
            self._legend_dimensions = visible
        spec = model.display.spec(state.metadata)
        self.plot.getAxis("left").decimals = model.display.precision if model.display.precision is not None else (spec.decimals or 0)
        self.plot.setLabel("left", state.metadata["name"], units=spec.unit)
        times = np.array([p[0] for p in points])
        for index, curve in enumerate(self.curves):
            curve.setVisible(index in visible)
            if index < dimensions:
                values = np.array([p[1][index] if index < len(p[1]) else math.nan for p in points])
                curve.setData(times, spec.convert(values), connect="finite")
        if self.follow.isChecked():
            end = max(model.latest_time, .1)
            self.plot.setXRange(max(0, end - model.history_seconds), max(end, 1), padding=.01)
            self.plot.enableAutoRange(axis="y", enable=True)


class DashboardWorkspace(QWidget):
    def __init__(self):
        super().__init__()
        # Compact windows scroll the workspace instead of compressing plot axes/text.
        self.setMinimumHeight(850)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 12, 18, 8)
        header = QHBoxLayout()
        header.addWidget(label("Live Dashboard", "title"))
        header.addStretch()
        header.addWidget(label("SYNTHETIC / LOCAL", "badge"))
        layout.addLayout(header)
        self.active_profile = label("Aircraft: unavailable until backend connection", "section")
        self.active_profile.setWordWrap(True)
        layout.addWidget(self.active_profile)
        display_row = QHBoxLayout()
        self.units = QComboBox()
        self.units.addItems(DisplayUnits.SYSTEMS)
        self.units.setAccessibleName("Display unit system")
        display_row.addWidget(self.units)
        display_row.addWidget(label("Decimals"))
        self.precision = QComboBox()
        self.precision.addItem("Default", None)
        for decimals in range(7):
            self.precision.addItem(str(decimals), decimals)
        self.precision.setAccessibleName("Measurement display precision")
        display_row.addWidget(self.precision)
        display_row.addStretch()
        layout.addLayout(display_row)
        semantics = label("Independent synthetic demonstration channels · shared clock, no coupled aircraft model", "muted")
        semantics.setWordWrap(True)
        layout.addWidget(semantics)
        connection = QHBoxLayout()
        connection.addWidget(label("127.0.0.1 :"))
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(45454)
        self.port.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.port.setAccessibleName("Backend port")
        connection.addWidget(self.port)
        self.connect_button = QPushButton("Connect")
        self.connect_button.setObjectName("primary")
        self.disconnect_button = QPushButton("Disconnect")
        connection.addWidget(self.connect_button)
        connection.addWidget(self.disconnect_button)
        connection.addStretch()
        self.connection_status = label("DISCONNECTED", "badge")
        connection.addWidget(self.connection_status)
        layout.addLayout(connection)
        controls = QHBoxLayout()
        self.buttons = {name: QPushButton(name.title()) for name in ("start", "pause", "resume", "stop")}
        self.buttons["start"].setObjectName("primary")
        for button in self.buttons.values():
            controls.addWidget(button)
        self.acquisition_status = label("Acquisition: unknown", "muted")
        controls.addStretch()
        layout.addLayout(controls)
        self.acquisition_status.setWordWrap(True)
        layout.addWidget(self.acquisition_status)
        self.summary = label("Connect to the backend to discover available channels.", "muted")
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        splitter = QSplitter(Qt.Orientation.Vertical)
        self.card_area = QScrollArea()
        self.card_area.setWidgetResizable(True)
        self.card_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.card_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.card_area.viewport().installEventFilter(self)
        self.card_area.setMinimumHeight(180)
        self.card_container = QWidget()
        self.grid = QGridLayout(self.card_container)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.card_area.setWidget(self.card_container)
        self.cards: dict[str, MeasurementCard] = {}
        splitter.addWidget(self.card_area)
        self.graph = TelemetryPlot()
        self.graph.setMinimumHeight(280)
        splitter.addWidget(self.graph)
        self.tabs = QTabWidget()
        self.tabs.setMinimumHeight(140)
        self.sensors = QTableWidget(0, 8)
        self.sensors.setHorizontalHeaderLabels(["Sensor ID", "Value / XYZ", "Unit", "Sim time (s)", "Configured rate", "Validity", "Freshness", "Source / fault"])
        self.sensors.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.sensors.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.sensors.verticalHeader().hide()
        self.sensors.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.sensors.horizontalHeader().setStretchLastSection(True)
        self.sensors.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.sensors.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.tabs.addTab(self.sensors, "Sensor monitoring")
        self.stats = label("No acquisition statistics received.")
        self.stats.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.stats.setWordWrap(True)
        stats_page = QWidget()
        stats_layout = QVBoxLayout(stats_page)
        stats_layout.addWidget(self.stats)
        stats_layout.addStretch()
        stats_scroll = QScrollArea()
        stats_scroll.setWidgetResizable(True)
        stats_scroll.setWidget(stats_page)
        self.tabs.addTab(stats_scroll, "Statistics")
        self.events = QPlainTextEdit()
        self.events.setReadOnly(True)
        self.events.setMaximumBlockCount(500)
        self.tabs.addTab(self.events, "Event log")
        splitter.addWidget(self.tabs)
        splitter.setSizes([225, 250, 180])
        layout.addWidget(splitter, 1)
        self._columns = 0
        self._catalog_revision = -1
        self._event_number = 0
        self._display_key = None

    def eventFilter(self, watched, event):
        if watched is self.card_area.viewport() and event.type() == QEvent.Type.Resize:
            self._reflow()
        return super().eventFilter(watched, event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._reflow()

    def _reflow(self) -> None:
        columns = max(1, min(4, (self.card_area.viewport().width() + 10) // 240))
        if columns == self._columns:
            return
        self._columns = columns
        for index in reversed(range(self.grid.count())):
            self.grid.takeAt(index)
        for index, card in enumerate(self.cards.values()):
            self.grid.addWidget(card, index // columns, index % columns)
        for column in range(4):
            self.grid.setColumnStretch(column, 1 if column < columns else 0)

    def refresh(self, model: DashboardModel) -> None:
        display_key = (model.display.system, model.display.precision)
        if self._display_key != display_key:
            self._display_key = display_key
            self.graph.catalog(model)
        if self._catalog_revision != model.catalog_revision:
            self._catalog_revision = model.catalog_revision
            while self.grid.count():
                self.grid.takeAt(0).widget().deleteLater()
            self.cards = {key: MeasurementCard(state.metadata) for key, state in model.channels.items()}
            self._columns = 0
            self._reflow()
            self.graph.catalog(model)
            self.sensors.setRowCount(len(self.cards))
        for row, (key, card) in enumerate(self.cards.items()):
            card.refresh(model, key)
            state = model.channels[key]
            sample = state.sample
            rate = state.metadata.get("interval_ns")
            values = [key, model.display.format(sample["value"], state.metadata) if sample else "—", model.display.spec(state.metadata).unit,
                      model.display.time(sample["sim_time_ns"]) if sample else "—", f"{1e9 / rate:.3g} Hz" if rate else "Not provided",
                      sample["validity"] if sample else "unknown", model.freshness(key),
                      f"{sample['source_validity']} / {sample['injected_fault']}" if sample else "—"]
            for column, value in enumerate(values):
                item = self.sensors.item(row, column)
                if item is None:
                    item = QTableWidgetItem()
                    self.sensors.setItem(row, column, item)
                if item.text() != value:
                    item.setText(value)
                item.setToolTip(card.toolTip())
        self.sensors.resizeRowsToContents()
        self.graph.refresh(model)
        for number, stamp, severity, detail in model.events:
            if number > self._event_number:
                self.events.appendPlainText(f"{stamp}  {severity}  {detail}")
                self._event_number = number
