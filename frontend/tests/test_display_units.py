"""Known references for presentation conversions and immutable raw measurements."""
import copy
import math
import pytest
from aerotest.display_units import DisplayUnits
from aerotest.dashboard_model import DashboardModel
from aerotest.protocol import ProtocolError, envelope, validate
from test_protocol import sample
from test_dashboard import run_checks


@pytest.mark.parametrize("kind,unit,raw,aviation,formatted", [
    ("altitude", "m", 304.8, 1000, "1000"),
    ("airspeed", "m/s", 1852 / 3600, 1, "1.0"),
    ("engine_rpm", "rad/s", 80 * math.pi, 2400, "2400"),
    ("temperature", "K", 273.15, 0, "0.0"),
    ("pressure", "Pa", 101325, 29.92125240189476, "29.92"),
    ("fuel_level", "1", .8, 80, "80.0"),
    ("accelerometer", "m/s^2", 9.80665, 9.80665, "9.807"),
    ("gyroscope", "rad/s", math.pi, 180, "180.000"),
    ("simulation_time", "ns", 1234567890, 1.23456789, "1.235"),
])
def test_conversion_references_and_format(kind, unit, raw, aviation, formatted):
    display = DisplayUnits()
    metadata = dict(kind=kind, unit=unit)
    display.system = DisplayUnits.SYSTEMS[1]
    assert display.spec(metadata).convert(raw) == pytest.approx(aviation, rel=1e-12, abs=1e-12)
    assert display.format(raw, metadata) == formatted
    display.system = DisplayUnits.SYSTEMS[0]
    assert display.spec(metadata).convert(raw) == pytest.approx(raw if kind != "simulation_time" else raw / 1e9)


def test_vector_precision_boolean_unknown_and_no_input_mutation():
    display = DisplayUnits()
    metadata = dict(kind="accelerometer", unit="m/s^2")
    vector = [1.123456789, -.00001, 9.80665]
    original = vector.copy()
    assert display.format(vector, metadata) == "X  1.123\nY  0.000\nZ  9.807"
    display.precision = 5
    assert display.format(vector, metadata).splitlines()[0] == "X  1.12346"
    assert vector == original
    assert display.format(False, metadata) == "False"
    assert display.format(None, metadata) == "—"
    display.precision = None
    display.system = DisplayUnits.SYSTEMS[1]
    future = dict(kind="pressure", unit="inHg")
    assert display.spec(future).unit == "inHg"
    assert display.format(29.92, future) == "29.92"
    assert display.time(1234567890) == "1.235 s"


@pytest.mark.parametrize("state,phrase", [("ready", "awaiting Start"), ("running", "updating"),
    ("paused", "clock paused"), ("completed", "duration reached"), ("stopped", "stopped"), ("failed", "Error")])
def test_lifecycle_presentation_and_freshness_independent_of_validity(state, phrase):
    model = DashboardModel()
    model.connection = "connected"
    model.duration_ns = 10000000000
    model.begin_session("fixture")
    value = sample()
    value.update(sequence=0, sim_time_ns=0)
    model.ingest("fixture", [value], now=0)
    model.acquisition = state
    assert phrase in model.status_text()
    assert "10.000 s" in model.status_text()
    if state in ("paused", "stopped", "completed", "failed"):
        assert model.freshness("future", now=1).startswith("Held")
    elif state == "running":
        assert model.freshness("future", now=1).startswith("Live")
        assert model.freshness("future", now=4).startswith("Stale")
    model.connection = "disconnected"
    model.last_error = "connection refused"
    assert "Disconnected" in model.status_text() and "Error" in model.status_text()
    assert model.freshness("future", now=1).startswith("Stale")
    model.connection = "connecting"
    assert "Connecting" in model.status_text()


@pytest.mark.parametrize("duration", [0, -1, True, 1.5, 86400000000001])
def test_catalog_duration_rejects_invalid_values(duration):
    with pytest.raises(ProtocolError):
        validate(envelope("sensor_metadata", dict(channels=[], acquisition_duration_ns=duration)))


def test_refined_widgets_unit_switching_vectors_dynamic_catalog_and_resizing():
    assert run_checks("refinement")["result"] == "passed"


def test_unit_switch_does_not_round_or_modify_history():
    model = DashboardModel()
    model.begin_session("fixture")
    item = sample(304.8123456789, kind="altitude")
    item["channel"]["unit"] = "m"
    model.ingest("fixture", [item])
    before = copy.deepcopy(model.channels["future"])
    for system in DisplayUnits.SYSTEMS * 5:
        model.display.system = system
        model.display.format(item["value"], item["channel"])
    assert model.channels["future"] == before
