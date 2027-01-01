"""Phase 6.1 configuration boundaries and authoritative output acceptance."""
import copy
import math
import pytest
from aerotest.profiles import (default_profile, validate_profile, sync_environment,
                              ProfileRepository, upgrade_profile, _version_two_profile, set_baseline)
from aerotest.display_units import DisplayUnits
from aerotest.protocol import validate_channel, ProtocolError
from test_communication import backend, Peer


@pytest.mark.parametrize("section,key,value", [
    ("specifications", "weight_kg", 0),
    ("specifications", "fuel_capacity_l", -1),
    ("specifications", "fuel_consumption_lph", math.inf),
    ("engine_configuration", "rated_horsepower", True),
    ("engine_configuration", "rpm_min", 3000),
    ("test_conditions", "altitude_m", -501),
    ("test_conditions", "engine_rpm", 4000),
    ("test_conditions", "heading_deg", 360),
    ("test_conditions", "heading_deg", -1),
    ("test_conditions", "heading_deg", True),
    ("test_conditions", "altimeter_centi_inhg", 2992.5),
])
def test_configuration_validation(section, key, value):
    profile = default_profile()
    profile[section][key] = value
    with pytest.raises(ValueError):
        validate_profile(profile)


def test_configuration_roundtrip_and_explicit_legacy_migration(tmp_path):
    profile = default_profile()
    profile["specifications"].update(weight_kg=1234.5, fuel_capacity_l=230, fuel_consumption_lph=31)
    profile["engine_configuration"].update(rated_horsepower=220, rpm_max=3200)
    profile["test_conditions"].update(heading_deg=0, altitude_m=3048, engine_rpm=2500, altimeter_centi_inhg=3005)
    sync_environment(profile)
    original = copy.deepcopy(profile)
    library = ProfileRepository(tmp_path)
    library.save(profile)
    assert library.load(profile["profile_id"]) == original == profile
    old = _version_two_profile()
    old["environment"]["demonstration"] = "tailwind"
    next(s for s in old["sensors"] if s["kind"] == "tailwind")["baseline"] = 15
    upgraded = upgrade_profile(old)
    assert upgraded["schema_version"] == 3
    assert upgraded["test_conditions"]["heading_deg"] is None
    assert "demonstration" not in upgraded["environment"]
    assert next(s for s in upgraded["sensors"] if s["kind"] == "tailwind")["baseline"] == 0
    assert old["environment"]["demonstration"] == "tailwind"


@pytest.mark.parametrize("kind,value", [("altitude", 2000.), ("engine_rpm", 250.)])
def test_shared_test_condition_synchronizes_multiple_instruments(kind, value):
    profile = default_profile()
    sensor = next(s for s in profile["sensors"] if s["kind"] == kind)
    duplicate = copy.deepcopy(sensor)
    duplicate["id"] += "-secondary"
    profile["sensors"].append(duplicate)
    set_baseline(profile, sensor, value)
    validate_profile(profile)
    assert duplicate["baseline"] == pytest.approx(value)


@pytest.mark.parametrize("kind,unit,raw,aviation", [
    ("weight", "kg", .45359237, 1),
    ("fuel_capacity", "L", 3.785411784, 1),
    ("fuel_consumption", "L/h", 3.785411784, 1),
    ("rated_power", "hp", 180, 180),
    ("configured_rpm", "RPM", 2400, 2400),
])
def test_specification_units_preserve_canonical_values(kind, unit, raw, aviation):
    display = DisplayUnits()
    for system in DisplayUnits.SYSTEMS:
        display.system = system
        spec = display.spec(dict(kind=kind, unit=unit))
        assert spec.inverse(spec.convert(raw)) == pytest.approx(raw)
        if system == DisplayUnits.SYSTEMS[1]:
            assert spec.convert(raw) == pytest.approx(aviation)


@pytest.mark.parametrize("heading,direction,speed,head,tail,cross", [
    (None, 0, 10, None, None, None), (0, 0, 10, 10, 0, 0), (0, 180, 10, 0, 10, 0),
    (0, 90, 10, 0, 0, -10), (0, 270, 10, 0, 0, 10), (90, 90, 10, 10, 0, 0),
    (350, 10, 10, 10 * math.cos(math.radians(20)), 0, -10 * math.sin(math.radians(20))),
    (None, 90, 0, None, None, None), (0, 90, 0, 0, 0, 0),
])
def test_backend_heading_wind_outputs_and_metadata(heading, direction, speed, head, tail, cross):
    profile = default_profile()
    profile["test_conditions"]["heading_deg"] = heading
    profile["environment"].update(wind_speed_mps=speed, wind_direction_deg=direction)
    sync_environment(profile)
    with backend(duration=100) as (_, port):
        peer = Peer(port)
        try:
            peer.hello()
            ack = peer.command("configure_profile", dict(profile=profile, expected_revision=0))
            assert ack["type"] == "ack", ack
            accepted = ack["payload"]["result"]["profile"]
            for section in ("specifications", "engine_configuration", "test_conditions", "environment"):
                assert accepted[section] == profile[section]
            catalog = peer.until(lambda m: m["type"] == "sensor_metadata")["payload"]
            assert all(c["access"] == "read_only" for c in catalog["channels"])
            roles = {c["kind"]: c["role"] for c in catalog["channels"]}
            assert roles["wind_speed"] == "configured_input"
            assert roles["airspeed"] == roles["fuel_level"] == "recorded_measurement"
            assert roles["crosswind"] == "derived_output"
            peer.until(lambda m: m["type"] == "status")
            peer.command("start")
            peer.until(lambda m: m["type"] == "status" and m["payload"].get("stream_drained"))
            samples = {s["channel"]["kind"]: s for s in peer.samples}
            for kind, expected in [("headwind", head), ("tailwind", tail), ("crosswind", cross)]:
                sample = samples[kind]
                assert sample["channel"]["role"] == "derived_output"
                assert sample["channel"]["dependencies"]
                if expected is None:
                    assert sample["value"] is None and sample["validity"] == "missing"
                else:
                    assert sample["value"] == pytest.approx(expected, abs=1e-12)
                    assert sample["validity"] == "valid"
            invalid = copy.deepcopy(profile)
            next(s for s in invalid["sensors"] if s["kind"] == "headwind")["baseline"] = 5
            assert peer.command("configure_profile", dict(profile=invalid, expected_revision=1))["payload"]["code"] == "invalid_configuration"
            assert peer.command("set_measurement", {"airspeed": 100})["type"] == "error"
            broken = copy.deepcopy(catalog["channels"][0])
            broken["access"] = "editable"
            with pytest.raises(ProtocolError):
                validate_channel(broken)
        finally:
            peer.close()
