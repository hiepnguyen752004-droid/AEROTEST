"""Phase 5 main window composed around the existing asynchronous Qt client."""
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QScrollArea, QWidget
from aerotest import __version__
from aerotest.dashboard_controller import DashboardController
from aerotest.dashboard_model import DashboardModel
from aerotest.dashboard_widgets import DashboardWorkspace, Navigation, THEME, WorkstationStatusBar
from aerotest.telemetry_client import TelemetryClient


class MainWindow(QMainWindow):
    def __init__(self, port: int = 45454, *, client: TelemetryClient | None = None):
        super().__init__()
        self.setWindowTitle("AeroTest | Synthetic Telemetry Workstation")
        self.setMinimumSize(960, 640)
        available = self.screen().availableGeometry()
        self.resize(min(1380, int(available.width() * .92)), min(920, int(available.height() * .9)))
        self.setStyleSheet(THEME)
        self.model = DashboardModel()
        self.client = client if client is not None else TelemetryClient(port, parent=self)
        self.controller = DashboardController(self.client, self.model, self)
        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.navigation = Navigation()
        self.workspace = DashboardWorkspace()
        self.workspace_scroll = QScrollArea()
        self.workspace_scroll.setWidgetResizable(True)
        self.workspace_scroll.setWidget(self.workspace)
        self.workspace.port.setValue(port)
        layout.addWidget(self.navigation)
        layout.addWidget(self.workspace_scroll, 1)
        self.setCentralWidget(central)
        self.workstation_status = WorkstationStatusBar(__version__)
        self.setStatusBar(self.workstation_status)
        self.workspace.connect_button.clicked.connect(lambda: self.controller.connect_backend(self.workspace.port.value()))
        self.workspace.disconnect_button.clicked.connect(self.controller.disconnect_backend)
        for name, button in self.workspace.buttons.items():
            button.clicked.connect(lambda checked=False, command=name: self.controller.send(command))
        self.workspace.graph.history_changed.connect(self._history)
        self.workspace.units.currentTextChanged.connect(self._display_units)
        self.workspace.precision.currentIndexChanged.connect(self._display_precision)
        self.controller.controls_changed.connect(self.update_controls)
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setInterval(100)
        self.refresh_timer.timeout.connect(self.refresh)
        self.refresh_timer.start()
        self.model.event("APPLICATION", "Dashboard ready. Connect to a local synthetic backend.")
        self.update_controls()
        self.refresh()

    def _history(self, seconds: int) -> None:
        self.model.history_seconds = seconds
        self.model.prune()
        self.model.revision += 1

    def _display_units(self, system: str) -> None:
        self.model.display.system = system
        self.model.revision += 1
        self.refresh()

    def _display_precision(self, index: int) -> None:
        self.model.display.precision = self.workspace.precision.itemData(index)
        self.model.revision += 1
        self.refresh()

    def update_controls(self) -> None:
        model, work = self.model, self.workspace
        connected = model.connection == "connected"
        work.port.setEnabled(model.connection == "disconnected")
        work.connect_button.setEnabled(model.connection == "disconnected")
        work.disconnect_button.setEnabled(model.connection != "disconnected")
        work.connection_status.setText(model.connection.upper())
        pending = next(iter(self.controller.pending.values()), None)
        work.acquisition_status.setText(model.status_text() + (f" · pending {pending}" if pending else ""))
        allowed = {"start": model.acquisition == "ready" or
                   (model.acquisition in ("stopped", "completed") and model.stream_drained),
                   "pause": model.acquisition == "running", "resume": model.acquisition == "paused",
                   "stop": model.acquisition in ("running", "paused")}
        for name, button in work.buttons.items():
            button.setEnabled(connected and not pending and allowed[name] and name in self.client.capabilities)

    def refresh(self) -> None:
        model, work = self.model, self.workspace
        model.update_staleness()
        self.update_controls()
        work.refresh(model)
        work.summary.setText(f"{len(model.channels)} channels  ·  {model.samples:,} samples this session  ·  "
                             f"Simulation {model.display.seconds(model.latest_time)}  ·  Session {model.session_id or 'not started'}"
                             if model.channels else "No channels received. Start the backend, then connect to discover sensors.")
        stats = model.statistics
        buffer = stats.get("buffer", {})
        throughput = f"{stats['actual_sampling_frequency_hz']:.2f}" if "actual_sampling_frequency_hz" in stats else "—"
        work.stats.setText(
            f"ACQUISITION ({'last backend snapshot' if stats else 'awaiting backend snapshot'}; {model.connection})\n"
            f"Total {stats.get('total', '—')}    Valid {stats.get('valid', '—')}    Invalid/missing {stats.get('invalid', '—')}\n"
            f"Missing {stats.get('missing', '—')}    Duplicates {stats.get('duplicates', '—')}    DAQ drops {stats.get('dropped', '—')}\n"
            f"Queue {buffer.get('size', '—')} / {buffer.get('capacity', '—')}    Accepted {buffer.get('accepted', '—')}    Consumed {buffer.get('consumed', '—')}\n"
            f"Aggregate active throughput {throughput} Hz (includes invalid slots)\n\n"
            f"COMMUNICATION (application lifetime)\nRX {self.client.messages_received:,} validated frames / {self.client.bytes_received:,} bytes    "
            f"TX {self.client.messages_queued:,} queued frames / {self.client.bytes_queued:,} bytes\n"
            f"Observed sequence gaps {model.sequence_gaps}    Non-increasing sequences {model.out_of_order}    "
            f"Outstanding commands {len(self.client.pending)}\n"
            "Sequence gaps are observations, not a TCP packet-loss estimate. History: at most 1024 points/channel.")
        self.workstation_status.update_traffic(self.client.messages_received, model.samples)

    def closeEvent(self, event) -> None:
        self.refresh_timer.stop()
        self.controller.shutdown()
        super().closeEvent(event)


InitializationWindow = MainWindow  # Compatible original startup import.
