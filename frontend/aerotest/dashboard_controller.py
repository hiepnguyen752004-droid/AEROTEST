"""Adapt the existing Qt client to dashboard state without depending on widgets."""
from PySide6.QtCore import QObject, QTimer, Signal

from aerotest.dashboard_model import DashboardModel
from aerotest.protocol import ProtocolError
from aerotest.telemetry_client import TelemetryClient


class DashboardController(QObject):
    controls_changed = Signal()
    configuration_finished = Signal(bool, dict)

    def __init__(self, client: TelemetryClient, model: DashboardModel, parent: QObject | None = None):
        super().__init__(parent)
        self.client = client
        self.model = model
        self.pending: dict[str, str] = {}
        self.closing = False
        client.connection_changed.connect(self._connection)
        client.message_received.connect(self._message)
        client.command_finished.connect(self._finished)
        client.error_received.connect(self._error)
        self.poll = QTimer(self)
        self.poll.setInterval(1000)
        self.poll.timeout.connect(self._poll)
        self.poll.start()

    def connect_backend(self, port: int) -> None:
        if self.model.connection != "disconnected":
            return
        self.client.port = port
        self.client.open()

    def disconnect_backend(self) -> None:
        self.client.close()  # Phase 4 server stops the owning connection's acquisition.

    def send(self, name: str, arguments: dict | None = None) -> bool:
        if self.pending or self.closing:
            return False
        try:
            request_id = self.client.command(name, arguments)
            self.pending[request_id] = name
            if name != "statistics":
                self.model.event("COMMAND", f"Requested {name}; waiting for acknowledgment")
        except ProtocolError as error:
            self._error({"code": error.code, "detail": str(error)})
            return False
        self.controls_changed.emit()
        return True

    def can_configure(self) -> bool:
        return (self.model.connection == "connected" and not self.pending and not self.closing and
                "configure_profile" in self.client.capabilities and (self.model.acquisition == "ready" or
                (self.model.acquisition in ("stopped", "completed", "failed") and self.model.stream_drained)))

    def configure_profile(self, profile: dict) -> bool:
        if not self.can_configure():
            self.configuration_finished.emit(False, {"code": "not_ready", "detail": "Connect, Stop and wait for stream drain / pending command completion before applying."})
            return False
        return self.send("configure_profile", {"expected_revision": self.model.config_revision, "profile": profile})

    def _connection(self, state: str) -> None:
        self.model.connection = state
        self.model.event("CONNECTION", state)
        if state == "connected":
            self.model.last_error = ""
            self.model.duration_ns = None
            self.model.begin_session(None)
            self.model.catalog([])
            self.model.statistics = {}
            self.model.active_profile = None
        if state != "connected":
            self.model.acquisition = "unknown"
        self.controls_changed.emit()

    def _message(self, message: dict) -> None:
        kind, payload = message["type"], message["payload"]
        if kind == "sensor_metadata":
            self.model.duration_ns = payload.get("acquisition_duration_ns")
            self.model.active_profile = payload.get("profile")
            self.model.config_revision = payload.get("config_revision", 0)
            self.model.catalog(payload["channels"])
        elif kind in ("telemetry", "telemetry_batch"):
            self.model.ingest(message["session_id"], [payload["sample"]] if kind == "telemetry" else payload["samples"])
        elif kind == "statistics":
            if message["session_id"] == self.model.session_id:
                self.model.statistics = payload
        elif kind == "status":
            if message["session_id"] == self.model.session_id:
                if payload.get("stream_drained"):
                    self.model.stream_drained = True
                self.model.set_acquisition(payload["state"])
                self.controls_changed.emit()

    def _finished(self, request_id: str, message: dict) -> None:
        command = self.pending.pop(request_id, None)
        if message["type"] == "ack":
            payload = message["payload"]
            if payload["name"] == "start":
                self.model.begin_session(message["session_id"])
            if payload["name"] == "configure_profile":
                result = payload["result"]
                self.model.begin_session(None)
                self.model.active_profile = result["profile"]
                self.model.config_revision = result["config_revision"]
                self.model.display.system = result["profile"].get("display_units", self.model.display.system)
                self.model.catalog([])
                self.configuration_finished.emit(True, result)
            self.model.set_acquisition(payload["state"])
            if payload["name"] == "statistics":
                self.model.statistics = payload["result"]
        elif command == "configure_profile":
            self.configuration_finished.emit(False, message["payload"])
        self.controls_changed.emit()

    def _error(self, error: dict) -> None:
        self.model.last_error = f"{error['code']}: {error['detail']}"
        self.model.event("ERROR", f"{error['code']}: {error['detail']}")

    def _poll(self) -> None:
        if self.model.connection == "connected" and not self.pending:
            self.send("statistics")

    def shutdown(self) -> None:
        self.closing = True
        self.poll.stop()
        self.client.close()
        self.pending.clear()
