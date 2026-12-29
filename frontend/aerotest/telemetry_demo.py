"""Run a finite, event-driven Phase 4 demonstration without dashboard widgets."""

import argparse
import json

from PySide6.QtCore import QCoreApplication, QTimer

from aerotest.telemetry_client import TelemetryClient


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Synthetic loopback telemetry demonstration")
    parser.add_argument("--port", type=int, default=45454)
    args = parser.parse_args(argv)
    app = QCoreApplication(["aerotest-telemetry-demo"])
    client = TelemetryClient(args.port, auto_reconnect=False)
    samples: list[dict] = []
    commands: list[str] = []
    paused_total: int | None = None
    completed = False
    expected_samples: int | None = None

    def fail(detail: str) -> None:
        print(json.dumps({"event": "demo_failed", "detail": detail}), flush=True)
        client.close()
        app.exit(1)

    def connected(state: str) -> None:
        if state == "connected":
            client.command("metadata")

    def received(batch: list) -> None:
        if len(samples) + len(batch) > 10000:
            fail("Demonstration sample bound exceeded")
        else:
            samples.extend(batch)
            if expected_samples is not None and len(samples) >= expected_samples:
                finish()

    def done(_: str, message: dict) -> None:
        nonlocal paused_total, completed, expected_samples
        if message["type"] == "error":
            fail(str(message["payload"]))
            return
        payload = message["payload"]
        name = payload["name"]
        commands.append(name)
        print(json.dumps({"event": "ack", "command": name, "state": payload["state"]}), flush=True)
        if name == "metadata":
            if not payload["result"]["channels"]:
                fail("Empty sensor catalog")
            else:
                client.command("status")
        elif name == "status":
            client.command("start")
        elif name == "start":
            QTimer.singleShot(250, lambda: client.command("pause"))
        elif name == "pause":
            client.command("statistics")
        elif name == "statistics" and commands.count("statistics") == 1:
            paused_total = payload["result"]["total"]
            QTimer.singleShot(150, lambda: client.command("statistics"))
        elif name == "statistics" and commands.count("statistics") == 2:
            if paused_total != payload["result"]["total"]:
                fail("Acquisition progressed while paused")
            else:
                client.command("resume")
        elif name == "resume":
            QTimer.singleShot(250, lambda: client.command("stop"))
        elif name == "stop":
            client.command("statistics")
        elif name == "statistics":
            expected_samples = payload["result"]["buffer"]["accepted"]
            if len(samples) >= expected_samples:
                finish()

    def finish() -> None:
        nonlocal completed
        sequences = [s["sequence"] for s in samples]
        if not samples or len(samples) != expected_samples or sequences != list(range(len(samples))):
            fail("Missing, duplicate or reordered samples")
            return
        if any(b["sim_time_ns"] < a["sim_time_ns"] for a, b in zip(samples, samples[1:])):
            fail("Reordered simulation timestamps")
            return
        shapes = {s["channel"]["value_type"] for s in samples}
        if shapes != {"scalar", "vector3", "boolean"}:
            fail("Expected all three measurement shapes")
            return
        completed = True
        print(json.dumps({"event": "demo_complete", "samples": len(samples), "commands": commands,
                          "paused_total": paused_total, "last_sequence": sequences[-1]}), flush=True)
        client.close()
        QTimer.singleShot(50, lambda: app.exit(0))

    client.connection_changed.connect(connected)
    client.samples_received.connect(received)
    client.command_finished.connect(done)
    client.error_received.connect(lambda error: None if completed else fail(str(error)))
    QTimer.singleShot(10000, lambda: fail("Demonstration deadline exceeded"))
    QTimer.singleShot(0, client.open)
    result = app.exec()
    client.close()
    return result


if __name__ == "__main__":
    raise SystemExit(main())
