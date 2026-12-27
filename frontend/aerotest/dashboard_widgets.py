"""Reusable navigation, metadata-driven cards and bounded live plot workspace."""
import math
import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QCheckBox, QComboBox, QFrame,
    QGridLayout, QHBoxLayout, QHeaderView, QLabel, QListWidget, QListWidgetItem,
    QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QSplitter, QStatusBar, QTabWidget,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)
from aerotest.dashboard_model import DashboardModel, format_value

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
            item = QListWidgetItem(title if phase == 5 else f"{title}\nPhase {phase} · planned")
            if phase != 5:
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
        row.addWidget(self.value, 1)
        row.addWidget(label(metadata["unit"], "muted"))
        layout.addLayout(row)
        self.quality = label("Awaiting data", "muted")
        self.stamp = label(metadata["sensor_id"], "muted")
        layout.addWidget(self.quality)
        layout.addWidget(self.stamp)

    def refresh(self, model: DashboardModel, key: str) -> None:
        state = model.channels[key]
        quality = model.quality(key)
        self.value.setText(format_value(state.sample["value"]) if state.sample else "—")
        color = "#f2ba72" if "stale" in quality or "missing" in quality else "#f08a93" if "invalid" in quality else "#82d6c6"
        self.quality.setText(quality.upper())
        self.quality.setStyleSheet(f"color: {color};")
        if state.sample:
            self.stamp.setText(f"{key}  ·  {state.sample['sim_time_ns'] / 1e9:.3f} s")
            self.setToolTip(f"Simulation time: {state.sample['sim_time_ns']} ns\nSequence: {state.sample['sequence']}\n"
                            f"Source: {state.sample['source_validity']}\nFault: {state.sample['injected_fault']}")
        else:
            self.stamp.setText(key)


class TelemetryPlot(QWidget):
    history_changed = Signal(int)

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        toolbar = QHBoxLayout()
        toolbar.addWidget(label("TELEMETRY", "section"))
        self.channel = QComboBox()
        self.channel.setMinimumContentsLength(14)
        self.channel.setAccessibleName("Plot channel")
        toolbar.addWidget(self.channel, 1)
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
        self.plot = pg.PlotWidget(background="#111b2b")
        self.plot.setMinimumHeight(150)
        self.plot.showGrid(x=True, y=True, alpha=.16)
        self.plot.setLabel("bottom", "Simulation time", units="s")
        self.legend = self.plot.addLegend(offset=(10, 10))
        self.curves = [self.plot.plot(pen=pg.mkPen(color, width=2), name=name)
                       for color, name in zip(("#75d5e7", "#e5b77b", "#b69bea"), ("Value / X", "Y", "Z"))]
        self.plot.getViewBox().sigRangeChangedManually.connect(lambda _: self.follow.setChecked(False))
        layout.addWidget(self.plot, 1)
        layout.addWidget(label("Select a channel · drag to pan · wheel to zoom · Auto scale restores live view", "muted"))
        self.channel.currentIndexChanged.connect(lambda _: self.reset_view())
        self._render_key = None
        self._legend_dimensions = 3

    def catalog(self, model: DashboardModel) -> None:
        previous = self.channel.currentData()
        self.channel.blockSignals(True)
        self.channel.clear()
        for key, state in model.channels.items():
            self.channel.addItem(f"{state.metadata['name']} [{state.metadata['unit']}]", key)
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
            return
        state = model.channels[key]
        render_key = (key, model.revision, self.follow.isChecked(), model.history_seconds)
        if render_key == self._render_key:
            return
        self._render_key = render_key
        points = list(state.history)
        dimensions = 3 if state.metadata["value_type"] == "vector3" else 1
        if dimensions != self._legend_dimensions:
            self.legend.clear()
            for curve, name in zip(self.curves[:dimensions], ("X", "Y", "Z") if dimensions == 3 else ("Value",)):
                self.legend.addItem(curve, name)
            self._legend_dimensions = dimensions
        self.plot.setLabel("left", state.metadata["name"], units=state.metadata["unit"])
        times = np.array([p[0] for p in points])
        for index, curve in enumerate(self.curves):
            curve.setVisible(index < dimensions)
            if index < dimensions:
                values = np.array([p[1][index] if index < len(p[1]) else math.nan for p in points])
                curve.setData(times, values, connect="finite")
        if self.follow.isChecked():
            end = max(model.latest_time, .1)
            self.plot.setXRange(max(0, end - model.history_seconds), max(end, 1), padding=.01)
            self.plot.enableAutoRange(axis="y", enable=True)


class DashboardWorkspace(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 12, 18, 8)
        header = QHBoxLayout()
        header.addWidget(label("Live Dashboard", "title"))
        header.addStretch()
        header.addWidget(label("SYNTHETIC / LOCAL", "badge"))
        layout.addLayout(header)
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
        controls.addWidget(self.acquisition_status, 1)
        layout.addLayout(controls)
        self.summary = label("Connect to the backend to discover available channels.", "muted")
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        splitter = QSplitter(Qt.Orientation.Vertical)
        self.card_area = QScrollArea()
        self.card_area.setWidgetResizable(True)
        self.card_area.setMinimumHeight(100)
        self.card_container = QWidget()
        self.grid = QGridLayout(self.card_container)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.card_area.setWidget(self.card_container)
        self.cards: dict[str, MeasurementCard] = {}
        splitter.addWidget(self.card_area)
        self.graph = TelemetryPlot()
        splitter.addWidget(self.graph)
        self.tabs = QTabWidget()
        self.sensors = QTableWidget(0, 7)
        self.sensors.setHorizontalHeaderLabels(["Sensor ID", "Value", "Unit", "Sim time (ns)", "Configured rate", "Validity", "Source / fault"])
        self.sensors.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.sensors.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.sensors.verticalHeader().hide()
        self.sensors.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.sensors.horizontalHeader().setStretchLastSection(True)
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

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._reflow()

    def _reflow(self) -> None:
        columns = max(1, min(4, (self.card_area.viewport().width() + 10) // 240))
        if columns == self._columns:
            return
        self._columns = columns
        for index, card in enumerate(self.cards.values()):
            self.grid.addWidget(card, index // columns, index % columns)
        for column in range(4):
            self.grid.setColumnStretch(column, 1 if column < columns else 0)

    def refresh(self, model: DashboardModel) -> None:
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
            values = [key, format_value(sample["value"]) if sample else "—", state.metadata["unit"],
                      str(sample["sim_time_ns"]) if sample else "—", f"{1e9 / rate:.3g} Hz" if rate else "Not provided",
                      model.quality(key), f"{sample['source_validity']} / {sample['injected_fault']}" if sample else "—"]
            for column, value in enumerate(values):
                item = self.sensors.item(row, column)
                if item is None:
                    item = QTableWidgetItem()
                    self.sensors.setItem(row, column, item)
                if item.text() != value:
                    item.setText(value)
        self.graph.refresh(model)
        for number, stamp, severity, detail in model.events:
            if number > self._event_number:
                self.events.appendPlainText(f"{stamp}  {severity}  {detail}")
                self._event_number = number
