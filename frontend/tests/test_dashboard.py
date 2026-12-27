"""Phase 5 bounded-state tests and isolated QApplication integration processes."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys

from aerotest.dashboard_model import DashboardModel, format_value
from test_protocol import sample
from test_communication import backend


def test_model_bounds_history_quality_and_session_reset():
    model = DashboardModel()
    s = sample()
    s["sequence"] = 0
    s["sim_time_ns"] = 0
    s["channel"]["interval_ns"] = 100000000
    model.catalog([s["channel"]])
    model.connection = "connected"
    model.acquisition = "running"
    model.begin_session("first")
    for index in range(1500):
        item = dict(s, sequence=index, sim_time_ns=index * 1000000)
        model.ingest("first", [item], now=10)
    assert len(model.channels["future"].history) == 1024
    assert model.quality("future", now=11) == "valid"
    assert model.quality("future", now=13) == "stale · valid"
    model.acquisition = "paused"
    assert model.quality("future", now=13) == "valid · held"
    model.connection = "disconnected"
    assert model.quality("future", now=13) == "stale · valid"
    for _ in range(700):
        model.event("TEST", "bounded")
    assert len(model.events) == 500
    model.begin_session("second")
    assert model.samples == 0 and not model.channels["future"].history
    assert model.channels["future"].sample is None
    assert model.quality("future") == "awaiting data"


def test_model_missing_invalid_gaps_and_history_window():
    model = DashboardModel()
    model.begin_session("test")
    for sequence, validity, value in [(0, "valid", False), (2, "missing", None), (3, "invalid", None)]:
        item = sample(value, "boolean")
        item.update(sequence=sequence, sim_time_ns=sequence * 10000000000, validity=validity)
        model.ingest("test", [item])
    assert model.sequence_gaps == 1
    assert model.samples == 3
    assert math.isnan(model.channels["future"].history[-1][1][0])
    assert format_value(False) == "False" and format_value(None) == "—"
    model.ingest("test", [item])
    assert model.out_of_order == 1 and model.samples == 3
    model.history_seconds = 10
    model.prune()
    assert all(point[0] >= 20 for point in model.channels["future"].history)
    model.ingest("unconfirmed", [item])
    assert model.samples == 3


def run_checks(mode, port=45454, scale="1"):
    environment = os.environ.copy()
    environment.update(QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR=scale, PYQTGRAPH_QT_LIB="PySide6")
    result = subprocess.run([sys.executable, str(Path(__file__).with_name("dashboard_checks.py")), mode, str(port)],
                            env=environment, text=True, capture_output=True, timeout=25)
    assert result.returncode == 0, result.stdout + result.stderr
    return json.loads(result.stdout.splitlines()[-1])


def test_dashboard_widgets_history_resize_and_high_dpi():
    assert run_checks("widgets", scale="1.5")["result"] == "passed"


def test_dashboard_actual_backend_controls_and_reconnect():
    with backend(duration=10000) as (_, port):
        result = run_checks("integration", port)
        assert result["samples"] > 0
        assert result["cards"] == 9


def test_dashboard_unavailable_backend_is_responsive():
    # Obtain an ephemeral port, then close the reservation so connection is refused.
    import socket
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    assert run_checks("unavailable", port)["result"] == "passed"
