"""Phase 6 document persistence, validation and real backend configuration."""
import copy
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import pytest
from aerotest.profiles import (CATEGORIES, ProfileRepository, _version_two_profile as default_profile, validate_profile,
                              read_profile, upgrade_profile, sync_environment)
from aerotest.display_units import DisplayUnits
from test_communication import backend, Peer, PROFILE
from aerotest.protocol import ProtocolError, validate, envelope


@pytest.mark.parametrize("category", CATEGORIES)
def test_all_educational_categories_have_valid_independent_profiles(category):
    profile = default_profile(category)
    validate_profile(profile)
    kinds = {sensor["kind"] for sensor in profile["sensors"]}
    assert {"ias", "tas", "groundspeed", "wind_speed", "wind_direction", "headwind", "tailwind", "crosswind"} <= kinds
    assert profile["category"] == category


def test_profile_crud_import_export_duplicate_restore_and_legacy(tmp_path):
    library = ProfileRepository(tmp_path / "library")
    profile = default_profile()
    library.save(profile)
    profile["identification"] = "EDITED"
    library.save(profile)
    assert library.load(profile["profile_id"]) == upgrade_profile(profile)
    exported = tmp_path / "export.json"
    library.export_file(profile, exported)
    assert read_profile(exported) == upgrade_profile(profile)
    imported = library.import_file(exported)
    duplicate = library.duplicate(profile)
    assert len({p["profile_id"] for p in library.list()}) == 3
    assert imported["profile_id"] != duplicate["profile_id"] != profile["profile_id"]
    library.delete(profile["profile_id"])
    assert len(library.list()) == 2
    with pytest.raises(ValueError):
        library.delete("../escape")
    legacy = json.loads(PROFILE.read_text())
    converted = upgrade_profile(legacy)
    assert converted["schema_version"] == 3
    assert [s["baseline"] for s in converted["sensors"]] == [s["baseline"] for s in legacy["sensors"]]
    validate_profile(converted)


@pytest.mark.parametrize("field,value", [("wind_direction_deg", 360), ("wind_speed_mps", -1),
    ("temperature_k", 100), ("pressure_pa", 0), ("altimeter_centi_inhg", 2992.5),
    ("altimeter_centi_inhg", 3501), ("gust_enabled", 1), ("gust_speed_mps", math.inf)])
def test_reject_environment_configuration(field, value):
    profile = default_profile()
    profile["environment"][field] = value
    with pytest.raises(ValueError):
        validate_profile(profile)


@pytest.mark.parametrize("field,value", [("enabled", 1), ("interval_ns", 0), ("noise_stddev", -1),
    ("range_min", 30000), ("warning_max", 30000), ("baseline", [1,2,3]), ("seed", True), ("unit", "ft")])
def test_reject_sensor_configuration(field, value):
    profile = default_profile()
    profile["sensors"][0][field] = value
    with pytest.raises(ValueError):
        validate_profile(profile)


@pytest.mark.parametrize("setting", [2992, 2995, 3005])
def test_settings_remain_integer_hundredths_and_do_not_change_altitude(setting):
    profile = default_profile()
    before = copy.deepcopy(profile["sensors"][0])
    profile["environment"]["altimeter_centi_inhg"] = setting
    sync_environment(profile)
    validate_profile(profile)
    assert profile["sensors"][0] == before


@pytest.mark.parametrize("kind", ["ias", "tas", "groundspeed", "wind_speed", "headwind", "tailwind", "crosswind", "gust_speed"])
def test_new_speed_channels_use_shared_aviation_conversion(kind):
    units = DisplayUnits()
    units.system = DisplayUnits.SYSTEMS[1]
    metadata = dict(kind=kind, unit="m/s")
    assert units.spec(metadata).unit == "kt"
    assert units.spec(metadata).convert(1852/3600) == pytest.approx(1)


def configure(peer, profile, revision):
    return peer.command("configure_profile", dict(profile=profile, expected_revision=revision))


def test_backend_profile_switch_enable_disable_values_revisions_and_rejections():
    profile = default_profile()
    profile["sensors"][0]["baseline"] = 1234.56789
    profile["sensors"][1]["enabled"] = False
    with backend(duration=500) as (_, port):
        peer = Peer(port)
        try:
            peer.hello()
            result = configure(peer, profile, 0)
            assert result["type"] == "ack", result
            assert result["payload"]["result"]["config_revision"] == 1
            peer.until(lambda m: m["type"] == "sensor_metadata")
            peer.until(lambda m: m["type"] == "status")
            peer.command("start")
            rejected = configure(peer, profile, 1)
            assert rejected["type"] == "error" and rejected["payload"]["code"] == "invalid_transition"
            peer.until(lambda m: m["type"] == "status" and m["payload"].get("stream_drained"))
            assert peer.samples
            assert all(s["config_revision"] == 1 for s in peer.samples)
            assert not any(s["channel"]["sensor_id"] == "airspeed-1" for s in peer.samples)
            assert next(s for s in peer.samples if s["channel"]["sensor_id"] == "altitude-1")["value"] == 1234.56789
            assert {"ias", "tas", "groundspeed"} <= {s["channel"]["kind"] for s in peer.samples}
            invalid = copy.deepcopy(profile)
            invalid["sensors"][0]["baseline"] = 999999
            assert configure(peer, invalid, 1)["payload"]["code"] == "invalid_configuration"
            assert configure(peer, profile, 0)["payload"]["code"] == "configuration_conflict"
            second = default_profile("helicopter")
            second["sensors"] = second["sensors"][:2]
            assert configure(peer, second, 1)["type"] == "ack"
            catalog = peer.until(lambda m: m["type"] == "sensor_metadata")
            assert len(catalog["payload"]["channels"]) == 2
            peer.until(lambda m: m["type"] == "status")
            peer.samples.clear()
            peer.command("start")
            peer.until(lambda m: m["type"] == "status" and m["payload"].get("stream_drained"))
            assert peer.samples and all(s["config_revision"] == 2 for s in peer.samples)
        finally:
            peer.close()


def test_actual_management_pages_ack_sensor_edits_profile_switch_and_resizing():
    with backend(duration=300000) as (_, port):
        environment = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYQTGRAPH_QT_LIB="PySide6")
        result = subprocess.run([sys.executable, str(Path(__file__).with_name("management_checks.py")), str(port)],
            capture_output=True, text=True, env=environment, timeout=25)
        assert result.returncode == 0, result.stdout + result.stderr
        assert json.loads(result.stdout.splitlines()[-1])["revision"] == 3


def test_backend_rejects_overscheduled_and_all_disabled_start_without_mutation():
    with backend(duration=10000) as (_, port):
        peer = Peer(port)
        try:
            peer.hello()
            profile = default_profile()
            profile["sensors"][0]["interval_ns"] = 1
            assert configure(peer, profile, 0)["payload"]["code"] == "invalid_configuration"
            profile["sensors"][0]["interval_ns"] = 100000000
            for sensor in profile["sensors"]:
                sensor["enabled"] = False
            assert configure(peer, profile, 0)["type"] == "ack"
            peer.until(lambda m: m["type"] == "sensor_metadata")
            peer.until(lambda m: m["type"] == "status")
            assert peer.command("start")["payload"]["code"] == "invalid_configuration"
        finally:
            peer.close()


def test_configuration_ack_and_catalog_reject_malformed_profile_documents():
    invalid = envelope("ack", dict(name="configure_profile", state="ready", result=dict(config_revision=1, profile={})))
    invalid["request_id"] = "configure-test"
    with pytest.raises(ProtocolError):
        validate(invalid)
    with pytest.raises(ProtocolError):
        validate(envelope("sensor_metadata", dict(channels=[], profile=default_profile(), config_revision=True)))


def test_warning_threshold_independent_from_validity_and_disabled_state():
    from aerotest.dashboard_model import DashboardModel
    from test_protocol import sample
    model = DashboardModel()
    value = sample(12, kind="altitude")
    value["channel"].update(unit="m", warning_min=0, warning_max=10, enabled=True)
    model.begin_session("warnings")
    model.ingest("warnings", [value])
    assert model.warning_status("future") == "warning above threshold"
    assert model.channels["future"].sample["validity"] == "valid"


def test_schema_documents_parse_without_duplicate_properties():
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            assert key not in result, f"Duplicate schema key: {key}"
            result[key] = value
        return result
    root = Path(__file__).resolve().parents[2]
    for file in (root / "schemas").glob("*.json"):
        schema = json.loads(file.read_text(), object_pairs_hook=unique_pairs)
        assert schema["$id"]
