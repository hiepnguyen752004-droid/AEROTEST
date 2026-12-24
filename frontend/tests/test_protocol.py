"""Wire contract tests, including future channels without implementing their models."""
import copy

import pytest

from aerotest.protocol import (FINDINGS, LineFramer, ProtocolError, decode, encode,
                               envelope, validate, validate_sample)


def sample(value=29.92, shape="scalar", kind="altimeter_setting"):
    return {"channel": {"sensor_id": "future", "name": "Future input", "kind": kind,
                       "unit": "inHg", "frame": "", "value_type": shape, "role": "configuration",
                       "reference": "synthetic", "angle_convention": "", "dependencies": [], "model_version": "future-v1"},
            "sequence": 2**60 + 1, "sim_time_ns": 123456789012345, "config_revision": 9,
            "value": value, "validity": "valid", "source_validity": "valid", "injected_fault": "none",
            "findings": {**dict.fromkeys(FINDINGS, False), "missing_before": 0}}


@pytest.mark.parametrize("value,shape", [(29.92, "scalar"), (29.95, "scalar"), (30.05, "scalar"),
                                         (1013.25, "scalar"), ([1, 2, 3], "vector3"), (False, "boolean")])
def test_measurement_round_trip_preserves_precision_and_types(value, shape):
    s = sample(value, shape)
    if value == 1013.25:
        s["channel"]["unit"] = "hPa"
    message = envelope("telemetry", {"sample": s}, "session")
    assert decode(encode(message)) == message


@pytest.mark.parametrize("kind", ["pitch", "roll", "heading", "altitude", "vertical_speed", "wind",
                                  "pressure", "humidity", "ias", "tas", "groundspeed", "altimeter_setting"])
def test_future_catalog_is_generic(kind):
    validate_sample(sample(kind=kind))


def test_partial_coalesced_unicode_and_bounded_frames():
    message = envelope("hello", {"versions": [1], "label": "é"})
    wire = encode(message)
    framer = LineFramer()
    lines = []
    for byte in wire + wire:
        lines.extend(framer.feed(bytes([byte])))
    assert [decode(line) for line in lines] == [message, message]
    framer = LineFramer()
    for _ in range(16):
        assert framer.feed(b"x" * 65536) == []
    with pytest.raises(ProtocolError, match="1 MiB"):
        framer.feed(b"x")


@pytest.mark.parametrize("wire", [b"{", b"[]", b"{}", b'"text"', b'\xff', b'{"schema_version":true}',
                                  b'{"schema_version":2}', b'{"x":NaN}', b'[' * 40 + b'0' + b']' * 40])
def test_reject_invalid_wire(wire):
    with pytest.raises(ProtocolError):
        decode(wire)


@pytest.mark.parametrize("key,value", [("value", True), ("sequence", True), ("sim_time_ns", -1),
                                      ("value", float("inf")), ("value", None), ("injected_fault", "unknown")])
def test_sample_validation(key, value):
    s = sample()
    s[key] = value
    with pytest.raises(ProtocolError):
        validate_sample(s)


def test_null_faults_and_findings_preserved():
    s = sample(None)
    s.update(validity="missing", source_validity="missing", injected_fault="missing")
    s["findings"]["missing_before"] = 4
    assert decode(encode(envelope("telemetry_batch", {"samples": [s]})))["payload"]["samples"][0] == s
    bad = copy.deepcopy(s)
    bad["findings"].pop("non_finite")
    with pytest.raises(ProtocolError):
        validate_sample(bad)
    with pytest.raises(ProtocolError):
        validate(envelope("telemetry_batch", {"samples": [s] * 257}))
