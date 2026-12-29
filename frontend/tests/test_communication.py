"""Real Winsock backend + raw TCP and Qt client integration (no network mocks)."""
import contextlib
import json
import os
from pathlib import Path
import queue
import socket
import subprocess
import sys
import threading
import time

import pytest
from PySide6.QtCore import QCoreApplication, QTimer
from PySide6.QtNetwork import QTcpServer, QHostAddress

from aerotest.protocol import LineFramer, decode, encode, envelope
from aerotest.telemetry_client import TelemetryClient

ROOT = Path(__file__).resolve().parents[2]
BACKEND = Path(os.environ.get("AEROTEST_BACKEND", ROOT / "build/windows-msvc/backend/Debug/aerotest_backend.exe"))
PROFILE = ROOT / "config/profiles/generic_demo.json"


@contextlib.contextmanager
def backend(*extra, duration=300, server_ms=15000, profile=PROFILE):
    assert BACKEND.exists(), f"Build backend before tests: {BACKEND}"
    process = subprocess.Popen([str(BACKEND), "--serve", str(profile), "--port", "0", "--duration-ms", str(duration),
                                "--server-ms", str(server_ms), *extra], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    lines = queue.Queue()
    thread = threading.Thread(target=lambda: lines.put(process.stdout.readline()), daemon=True)
    thread.start()
    try:
        line = lines.get(timeout=8)
        assert "Listening on 127.0.0.1:" in line, line
        yield process, int(line.split(":")[1].split()[0])
    finally:
        if process.poll() is None:
            process.terminate()
        process.communicate(timeout=5)
        thread.join(timeout=1)


class Peer:
    def __init__(self, port):
        self.socket = socket.create_connection(("127.0.0.1", port), timeout=3)
        self.socket.settimeout(3)
        self.framer = LineFramer()
        self.messages = []
        self.samples = []
        self.session = None
        self.next_id = 0

    def close(self):
        self.socket.close()

    def receive(self):
        while not self.messages:
            data = self.socket.recv(65536)
            if not data:
                raise EOFError("Backend disconnected")
            self.messages.extend(decode(line) for line in self.framer.feed(data))
        message = self.messages.pop(0)
        if message["type"] == "telemetry":
            self.samples.append(message["payload"]["sample"])
        elif message["type"] == "telemetry_batch":
            self.samples.extend(message["payload"]["samples"])
        elif message["type"] == "heartbeat" and not message["payload"]["reply"]:
            self.socket.sendall(encode(envelope("heartbeat", {"reply": True}, self.session)))
        return message

    def until(self, predicate):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            message = self.receive()
            if predicate(message):
                return message
        raise AssertionError("Expected response not received")

    def hello(self):
        line = encode(envelope("hello", {"versions": [1]}))
        # Deliberately split a handshake across TCP writes.
        self.socket.sendall(line[:5])
        self.socket.sendall(line[5:])
        ack = self.until(lambda m: m["type"] == "hello_ack")
        assert "start" in ack["payload"]["capabilities"]
        catalog = self.until(lambda m: m["type"] == "sensor_metadata")
        self.until(lambda m: m["type"] == "status")
        return catalog

    def command(self, name, arguments=None):
        request_id = f"request-{self.next_id}"
        self.next_id += 1
        message = envelope("command", {"name": name, "arguments": arguments or {}}, self.session)
        message["request_id"] = request_id
        self.socket.sendall(encode(message))
        response = self.until(lambda m: m.get("request_id") == request_id)
        if response["type"] == "ack":
            self.session = response["session_id"]
        return response


def test_end_to_end_values_equal_existing_offline_simulation():
    baseline = subprocess.run([str(BACKEND), "--simulate", str(PROFILE), "--duration-ms", "300"],
                              capture_output=True, text=True, check=True, timeout=10)
    expected = [json.loads(line) for line in baseline.stdout.splitlines()]
    with backend() as (_, port):
        peer = Peer(port)
        try:
            catalog = peer.hello()
            assert len(catalog["payload"]["channels"]) == 9
            assert peer.command("start")["payload"]["state"] == "running"
            peer.until(lambda m: m["type"] == "status" and m["payload"].get("stream_drained"))
            assert len(peer.samples) == len(expected)
            for actual, reference in zip(peer.samples, expected, strict=True):
                for key in ("sequence", "sim_time_ns", "value", "validity", "injected_fault"):
                    assert actual[key] == reference[key]
                for key in ("sensor_id", "kind", "unit", "frame"):
                    assert actual["channel"][key] == reference[key]
                assert actual["source_validity"] == reference["validity"]
            assert peer.command("statistics")["payload"]["result"]["total"] == len(expected)
            # New explicit acquisition after a completed/drained session.
            old_session = peer.session
            assert peer.command("start")["type"] == "ack"
            assert peer.session != old_session
            assert peer.command("stop")["payload"]["state"] == "stopped"
        finally:
            peer.close()


def test_commands_errors_partial_coalesced_messages_and_reconnection():
    with backend(duration=3000) as (_, port):
        peer = Peer(port)
        try:
            peer.hello()
            assert peer.command("pause")["payload"]["code"] == "invalid_transition"
            assert peer.command("environment", {"wind": 10})["type"] == "error"
            assert peer.command("set_altimeter")["payload"]["code"] == "unsupported_command"
            peer.socket.sendall(b"{bad}\n{}\n")
            assert peer.until(lambda m: m["type"] == "error")["payload"]["code"] == "malformed_json"
            assert peer.until(lambda m: m["type"] == "error")["payload"]["code"] == "invalid_message"
            assert peer.command("start")["type"] == "ack"
            peer.until(lambda m: m["type"] in ("telemetry", "telemetry_batch"))
            assert peer.command("start")["payload"]["code"] == "invalid_transition"
            assert peer.command("pause")["payload"]["state"] == "paused"
            first = peer.command("statistics")["payload"]["result"]
            time.sleep(.1)
            second = peer.command("statistics")["payload"]["result"]
            assert first["total"] == second["total"]
            assert first["sim_time_ns"] == second["sim_time_ns"]
            assert peer.command("resume")["payload"]["state"] == "running"
        finally:
            peer.close()  # Active acquisition must stop/join on disconnect.
        peer = Peer(port)
        try:
            peer.hello()
            assert peer.command("status")["payload"]["state"] == "ready"
            assert peer.command("start")["type"] == "ack"
            assert peer.command("stop")["type"] == "ack"
        finally:
            peer.close()


def test_oversized_frame_disconnect_and_listener_survives():
    with backend() as (_, port):
        peer = Peer(port)
        peer.hello()
        peer.socket.sendall(b"x" * (1024 * 1024 + 1))
        try:
            peer.until(lambda m: False)
        except (EOFError, ConnectionError):
            pass
        else:
            pytest.fail("Oversized sender was not disconnected")
        finally:
            peer.close()
        peer = Peer(port)
        try:
            peer.hello()
            assert peer.command("status")["type"] == "ack"
        finally:
            peer.close()


def test_server_handshake_idle_timeouts_and_version_errors():
    with backend("--handshake-timeout-ms", "150", "--idle-timeout-ms", "250") as (_, port):
        peer = Peer(port)
        try:
            message = peer.until(lambda m: m["type"] == "error")
            assert message["payload"]["code"] == "timeout"
            assert message["payload"]["fatal"]
            with pytest.raises(EOFError):
                peer.receive()
        finally:
            peer.close()
        peer = Peer(port)
        try:
            bad = envelope("hello", {"versions": [2]})
            bad["schema_version"] = 2
            peer.socket.sendall(json.dumps(bad).encode() + b"\n")
            assert peer.until(lambda m: m["type"] == "error")["payload"]["code"] == "unsupported_version"
            peer.hello()
            assert peer.until(lambda m: m["type"] == "error")["payload"]["code"] == "timeout"
        finally:
            peer.close()


def test_duplicate_request_and_stale_session_are_rejected():
    with backend() as (_, port):
        peer = Peer(port)
        try:
            peer.hello()
            assert peer.command("status")["type"] == "ack"
            duplicate = envelope("command", {"name": "start", "arguments": {}})
            duplicate["request_id"] = "request-0"
            peer.socket.sendall(encode(duplicate))
            assert peer.until(lambda m: m["type"] == "error")["payload"]["code"] == "duplicate_request"
            stale = envelope("command", {"name": "start", "arguments": {}}, "old-session")
            stale["request_id"] = "new-request"
            peer.socket.sendall(encode(stale))
            assert peer.until(lambda m: m["type"] == "error")["payload"]["code"] == "stale_session"
            assert peer.command("status")["payload"]["state"] == "ready"
        finally:
            peer.close()


def test_slow_client_backpressure_shutdown_and_listener_recovery(tmp_path):
    config = json.loads(PROFILE.read_text())
    config["sensors"] = [config["sensors"][0]]
    config["sensors"][0]["interval_ns"] = 10000
    profile = tmp_path / "fast.json"
    profile.write_text(json.dumps(config))
    with backend("--send-timeout-ms", "200", "--outbound-bytes", "1048576", duration=3000, profile=profile) as (process, port):
        peer = Peer(port)
        peer.socket.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
        peer.hello()
        peer.command("start")
        time.sleep(1.2)  # Stop reading; communication and DAQ queues must remain bounded.
        recovered = Peer(port)
        try:
            recovered.hello()
            assert recovered.command("status")["payload"]["state"] == "ready"
            assert process.poll() is None
        finally:
            peer.close()
            recovered.close()


@pytest.fixture(scope="module")
def qt_app():
    return QCoreApplication.instance() or QCoreApplication(["communication-tests"])


def pump(app, predicate, seconds=5):
    deadline = time.monotonic() + seconds
    while not predicate() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.002)
    assert predicate(), "Qt deadline exceeded"


def test_actual_qt_demo_and_graceful_server_exit():
    with backend(duration=3000, server_ms=2500) as (process, port):
        result = subprocess.run([sys.executable, "-m", "aerotest.telemetry_demo", "--port", str(port)],
                                capture_output=True, text=True, timeout=12)
        assert result.returncode == 0, result.stdout + result.stderr
        events = [json.loads(line) for line in result.stdout.splitlines()]
        complete = next(e for e in events if e["event"] == "demo_complete")
        assert complete["samples"] > 0
        assert complete["commands"] == ["metadata", "status", "start", "pause", "statistics", "statistics", "resume", "stop", "statistics"]
        stdout, stderr = process.communicate(timeout=6)
        assert process.returncode == 0, stderr
        assert "Server stopped gracefully" in stdout


def test_qt_automatic_reconnect_no_command_replay_and_event_loop(qt_app):
    with backend(duration=3000) as (_, port):
        client = TelemetryClient(port)
        states, replies, ticks = [], [], []
        client.connection_changed.connect(states.append)
        client.command_finished.connect(lambda _, message: replies.append(message))
        timer = QTimer()
        timer.setInterval(5)
        timer.timeout.connect(lambda: ticks.append(1))
        timer.start()
        try:
            client.open()
            pump(qt_app, lambda: client.state == "connected")
            client.command("start")
            pump(qt_app, lambda: len(replies) == 1)
            old_session = client.session_id
            client.socket.abort()
            pump(qt_app, lambda: states.count("connected") == 2)
            assert client.session_id is None
            client.command("status")
            pump(qt_app, lambda: len(replies) == 2)
            assert replies[-1]["payload"]["state"] == "ready"
            assert replies[-1]["session_id"] != old_session
            assert ticks
        finally:
            client.close()
            timer.stop()
            qt_app.processEvents()
        count = states.count("connected")
        deadline = time.monotonic() + .2
        while time.monotonic() < deadline:
            qt_app.processEvents()
            time.sleep(.002)
        assert states.count("connected") == count


def test_qt_handshake_timeout_and_pending_command_shutdown(qt_app):
    server = QTcpServer()
    assert server.listen(QHostAddress("127.0.0.1"), 0)
    client = TelemetryClient(server.serverPort(), auto_reconnect=False, timeout_ms=150)
    errors = []
    client.error_received.connect(errors.append)
    try:
        client.open()
        pump(qt_app, lambda: any(e["code"] == "timeout" for e in errors))
        assert client.state == "disconnected"
    finally:
        client.close()
        while server.hasPendingConnections():
            server.nextPendingConnection().abort()
        server.close()
    with backend() as (_, port):
        client = TelemetryClient(port)
        results = []
        client.command_finished.connect(lambda _, message: results.append(message))
        client.open()
        pump(qt_app, lambda: client.state == "connected")
        client.command("status")
        client.close()
        assert not client.pending
        assert results[-1]["payload"]["code"] == "shutdown"


def test_server_shutdown_while_paused(qt_app):
    with backend(duration=3000, server_ms=900) as (process, port):
        peer = Peer(port)
        try:
            peer.hello()
            peer.command("start")
            peer.command("pause")
            process.wait(timeout=4)
            assert process.returncode == 0
        finally:
            peer.close()


@pytest.mark.parametrize("mode", ["malformed", "command_timeout", "bad_ack"])
def test_qt_rejects_bad_backend_and_handles_command_timeout(qt_app, mode):
    server = QTcpServer()
    assert server.listen(QHostAddress("127.0.0.1"), 0)
    client = TelemetryClient(server.serverPort(), auto_reconnect=False, timeout_ms=200)
    client_errors, results, peers = [], [], []
    client.error_received.connect(client_errors.append)
    client.command_finished.connect(lambda _, message: results.append(message))
    def accept():
        socket_ = server.nextPendingConnection()
        peers.append(socket_)
        socket_.write(encode(envelope("hello_ack", {"version": 1, "capabilities": ["status"], "max_frame_bytes": 1048576})))
    server.newConnection.connect(accept)
    try:
        client.open()
        pump(qt_app, lambda: client.state == "connected")
        client.command("status")
        if mode == "malformed":
            peers[0].write(b"{garbage}\n")
        elif mode == "bad_ack":
            bad_ack = envelope("ack", {"name": "status", "state": "ready", "result": {}})
            bad_ack["request_id"] = "unknown-request"
            peers[0].write(encode(bad_ack))
        else:
            # Keep receive activity alive while deliberately withholding the command ACK.
            timer = QTimer()
            timer.setInterval(50)
            timer.timeout.connect(lambda: peers[0].write(encode(envelope("heartbeat", {"reply": True}))))
            timer.start()
        pump(qt_app, lambda: bool(client_errors))
        expected = {"malformed": "malformed_json", "bad_ack": "invalid_correlation", "command_timeout": "command_timeout"}[mode]
        assert client_errors[-1]["code"] == expected
        assert not client.pending
        assert results
    finally:
        if mode == "command_timeout":
            timer.stop()
        client.close()
        for socket_ in peers:
            socket_.abort()
        server.close()
