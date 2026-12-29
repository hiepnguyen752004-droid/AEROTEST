"""Widget-independent Qt TCP client. Use exclusively from its owning Qt thread."""

import time
import uuid

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtNetwork import QAbstractSocket, QTcpSocket

from aerotest.protocol import MAX_FRAME_BYTES, LineFramer, ProtocolError, decode, encode, envelope


class TelemetryClient(QObject):
    connection_changed = Signal(str)
    message_received = Signal(dict)
    samples_received = Signal(list)
    command_finished = Signal(str, dict)
    error_received = Signal(dict)

    def __init__(self, port: int = 45454, *, auto_reconnect: bool = True,
                 timeout_ms: int = 3000, retry_ms: int = 100, parent: QObject | None = None):
        super().__init__(parent)
        if type(port) is not int or not 1 <= port <= 65535 or timeout_ms < 100 or retry_ms < 10:
            raise ValueError("Invalid client port or timer bounds")
        self.port = port
        self.auto_reconnect = auto_reconnect
        self.timeout_ms = timeout_ms
        self.retry_ms = retry_ms
        self.socket = QTcpSocket(self)
        self.socket.setReadBufferSize(65536)
        self.socket.connected.connect(self._connected)
        self.socket.readyRead.connect(self._read)
        self.socket.disconnected.connect(lambda: self._lost("disconnected", "Backend disconnected"))
        self.socket.errorOccurred.connect(lambda _: self._lost("connection_failure", self.socket.errorString()))
        self.retry = QTimer(self)
        self.retry.setSingleShot(True)
        self.retry.timeout.connect(self._connect)
        self.watchdog = QTimer(self)
        self.watchdog.setInterval(50)
        self.watchdog.timeout.connect(self._tick)
        self.state = "disconnected"
        self.session_id: str | None = None
        self.capabilities: list[str] = []
        self.pending: dict[str, tuple[float, str]] = {}
        self.framer = LineFramer()
        self._closed = True
        self._backoff = retry_ms
        self._deadline = 0.0
        self._last_received = 0.0
        self._last_heartbeat = 0.0
        self.bytes_received = self.bytes_queued = 0
        self.messages_received = self.messages_queued = 0

    def _state(self, value: str) -> None:
        self.state = value
        self.connection_changed.emit(value)

    def open(self) -> None:
        if not self._closed:
            return
        self._closed = False
        self._backoff = self.retry_ms
        self.watchdog.start()
        self._connect()

    def _connect(self) -> None:
        if self._closed:
            return
        self.framer = LineFramer()
        self.session_id = None
        self.capabilities = []
        self._deadline = time.monotonic() + self.timeout_ms / 1000
        if self.socket.state() != QAbstractSocket.SocketState.UnconnectedState:
            self.socket.abort()
        self._state("connecting")
        self.socket.connectToHost("127.0.0.1", self.port)

    def _write(self, message: dict) -> None:
        data = encode(message)
        if self.socket.state() != QAbstractSocket.SocketState.ConnectedState:
            raise ProtocolError("not_connected", "Socket is disconnected")
        if self.socket.bytesToWrite() + len(data) > 2 * MAX_FRAME_BYTES:
            raise ProtocolError("backpressure", "Client outbound buffer full")
        if self.socket.write(data) != len(data):
            raise ProtocolError("connection_failure", "Socket write failed")
        self.bytes_queued += len(data)
        self.messages_queued += 1

    def _connected(self) -> None:
        self._state("handshaking")
        self._last_received = time.monotonic()
        self._last_heartbeat = self._last_received
        try:
            self._write(envelope("hello", {"versions": [1]}))
        except ProtocolError as error:
            self._lost(error.code, str(error))

    def command(self, name: str, arguments: dict | None = None) -> str:
        if self.state != "connected":
            raise ProtocolError("not_connected", "Handshake has not completed")
        if len(self.pending) >= 64:
            raise ProtocolError("backpressure", "Too many outstanding commands")
        request_id = str(uuid.uuid4())
        message = envelope("command", {"name": name, "arguments": arguments if arguments is not None else {}}, self.session_id)
        message["request_id"] = request_id
        self._write(message)
        self.pending[request_id] = (time.monotonic() + self.timeout_ms / 1000, name)
        return request_id

    def _read(self) -> None:
        try:
            data = bytes(self.socket.readAll())
            self.bytes_received += len(data)
            for line in self.framer.feed(data):
                if self._closed:
                    return
                message = decode(line)
                self.messages_received += 1
                kind = message["type"]
                if self.state == "handshaking":
                    if kind == "error":
                        self.error_received.emit(message["payload"])
                        self._lost("handshake_failed", message["payload"]["detail"])
                        return
                    if kind != "hello_ack":
                        raise ProtocolError("handshake_required", "Expected hello_ack")
                    self.capabilities = message["payload"]["capabilities"]
                    self._backoff = self.retry_ms
                    self._state("connected")
                elif kind in ("hello", "hello_ack", "command"):
                    raise ProtocolError("invalid_message", "Unexpected server message")
                self._last_received = time.monotonic()
                if kind == "ack":
                    request_id = message["request_id"]
                    pending = self.pending.get(request_id)
                    if pending is None or pending[1] != message["payload"]["name"]:
                        raise ProtocolError("invalid_correlation", "Unexpected acknowledgment")
                    self.pending.pop(request_id)
                    self.session_id = message["session_id"]
                    self.command_finished.emit(request_id, message)
                elif kind == "error":
                    request_id = message.get("request_id")
                    if request_id in self.pending:
                        self.pending.pop(request_id)
                        self.command_finished.emit(request_id, message)
                    self.error_received.emit(message["payload"])
                    if message["payload"]["fatal"]:
                        self._lost(message["payload"]["code"], message["payload"]["detail"])
                        return
                elif kind in ("telemetry", "telemetry_batch"):
                    self.samples_received.emit([message["payload"]["sample"]] if kind == "telemetry" else message["payload"]["samples"])
                elif kind == "heartbeat" and not message["payload"]["reply"]:
                    self._write(envelope("heartbeat", {"reply": True}, self.session_id))
                self.message_received.emit(message)
        except (ProtocolError, TypeError, ValueError) as error:
            self._lost(getattr(error, "code", "invalid_message"), str(error))

    def _tick(self) -> None:
        now = time.monotonic()
        if self.state in ("connecting", "handshaking") and now > self._deadline:
            self._lost("timeout", "Connection/handshake timeout")
        elif self.state == "connected":
            if now - self._last_received > self.timeout_ms / 1000:
                self._lost("timeout", "Backend receive timeout")
                return
            for request_id, (deadline, _) in list(self.pending.items()):
                if now > deadline:
                    error = envelope("error", {"code": "command_timeout", "detail": "Command result unknown; not retried", "fatal": False}, self.session_id)
                    error["request_id"] = request_id
                    self.pending.pop(request_id)
                    self.command_finished.emit(request_id, error)
                    # Reset correlation domain; a late non-idempotent ACK must not be reused.
                    self._lost("command_timeout", "Command result unknown; reconnect to resynchronize")
                    return
            if now - self._last_heartbeat >= 1:
                try:
                    self._write(envelope("heartbeat", {"reply": False}, self.session_id))
                    self._last_heartbeat = now
                except ProtocolError as error:
                    self._lost(error.code, str(error))

    def _fail_pending(self, code: str, detail: str) -> None:
        pending, self.pending = self.pending, {}
        for request_id in pending:
            message = envelope("error", {"code": code, "detail": detail, "fatal": False}, self.session_id)
            message["request_id"] = request_id
            self.command_finished.emit(request_id, message)

    def _lost(self, code: str, detail: str) -> None:
        if self._closed or self.state in ("retrying", "disconnected"):
            return
        self._state("retrying" if self.auto_reconnect else "disconnected")
        self.socket.abort()
        self._fail_pending(code, "Connection lost; command result may be unknown")
        self.session_id = None
        self.capabilities = []
        self.error_received.emit({"code": code, "detail": detail, "fatal": False})
        if self.auto_reconnect:
            self.retry.start(self._backoff)
            self._backoff = min(5000, self._backoff * 2)

    def close(self) -> None:
        self._closed = True
        self.retry.stop()
        self.watchdog.stop()
        self._fail_pending("shutdown", "Client shutdown; command result may be unknown")
        self.socket.disconnectFromHost()
        # No waitForDisconnected: Qt completes the FIN asynchronously.
        self.session_id = None
        self.capabilities = []
        self._state("disconnected")
