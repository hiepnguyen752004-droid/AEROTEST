"""Versioned educational profile documents and an atomic local JSON library.

C++ remains authoritative for acquisition configuration. Python validates drafts
and files before persistence; ACKs alone establish the active backend snapshot.
"""
import copy
import json
import math
import os
from pathlib import Path
import re
import uuid

from aerotest.display_units import DisplayUnits

CATEGORIES = {
    "single_engine_propeller": ("Single-engine propeller", "piston", 1, 50.),
    "multi_engine_propeller": ("Multi-engine propeller", "piston", 2, 65.),
    "turboprop": ("Turboprop", "turboprop", 2, 90.),
    "commercial_passenger": ("Commercial passenger", "turbofan", 2, 180.),
    "business_jet": ("Business jet", "turbofan", 2, 140.),
    "cargo": ("Cargo", "turbofan", 4, 150.),
    "helicopter": ("Helicopter", "turboshaft", 1, 35.),
    "research_experimental": ("Research / experimental", "electric", 1, 45.),
    "custom_educational": ("Custom educational", "unspecified", 1, 50.),
}
# Canonical storage units and configurable demonstration input/display bounds.
CHANNELS = {
    "altitude": ("Indicated altitude (synthetic)", "m", -500., 20000., 1000.),
    "airspeed": ("Airspeed (unqualified)", "m/s", 0., 400., 50.),
    "engine_rpm": ("Engine angular speed", "rad/s", 0., 2000., 251.32741228718345),
    "temperature": ("Instrument temperature", "K", 173.15, 1500., 300.),
    "pressure": ("Prescribed atmospheric pressure", "Pa", 10000., 120000., 101325.),
    "fuel_level": ("Remaining fuel (measured fraction)", "1", 0., 1., .8),
    "accelerometer": ("Acceleration XYZ", "m/s^2", -100., 100., [0., 0., 9.80665]),
    "gyroscope": ("Angular rate XYZ", "rad/s", -10., 10., [.01, .02, .03]),
    "gps_status": ("GPS fix available", "1", 0., 1., 1),
    "ias": ("Indicated airspeed (synthetic measurement)", "m/s", 0., 400., 48.),
    "tas": ("True airspeed (synthetic measurement)", "m/s", 0., 400., 52.),
    "groundspeed": ("Groundspeed (synthetic measurement)", "m/s", 0., 500., 45.),
    "wind_speed": ("Wind speed (prescribed)", "m/s", 0., 200., 0.),
    "wind_direction": ("Wind from direction (prescribed)", "deg", 0., 359.999999, 0.),
    "headwind": ("Headwind (derived)", "m/s", 0., 200., 0.),
    "tailwind": ("Tailwind (derived)", "m/s", 0., 200., 0.),
    "crosswind": ("Crosswind toward right (derived)", "m/s", -200., 200., 0.),
    "outside_air_temperature": ("Outside air temperature (prescribed)", "K", 173.15, 373.15, 288.15),
    "altimeter_setting": ("Altimeter setting (prescribed)", "inHg", 25., 35., 29.92),
    "gust_speed": ("Gust speed (independent fixed demo)", "m/s", 0., 100., 0.),
}
ENV_BINDINGS = {"wind_direction": "wind_direction_deg", "wind_speed": "wind_speed_mps",
                "pressure": "pressure_pa", "outside_air_temperature": "temperature_k", "gust_speed": "gust_speed_mps"}
RELATIVE_WIND = {"headwind", "tailwind", "crosswind"}
INSTRUMENT_OUTPUTS = {"airspeed", "ias", "tas", "groundspeed", "fuel_level", "altitude"} | RELATIVE_WIND


def _migrate_configuration(profile):
    """Migrate configuration only; never claim fixture values are live measurements."""
    p = copy.deepcopy(profile)
    e = p["environment"]
    altitude = next((s["baseline"] for s in p["sensors"] if s["kind"] == "altitude"), 1000.)
    rpm = next((s["baseline"] * 60 / (2 * math.pi) for s in p["sensors"] if s["kind"] == "engine_rpm"), 2400.)
    p.update(schema_version=3,
        specifications=dict(weight_kg=1000., fuel_capacity_l=200., fuel_consumption_lph=30.),
        engine_configuration=dict(rated_horsepower=180., rpm_min=0., rpm_max=max(3000., rpm)),
        test_conditions=dict(altitude_m=altitude, engine_rpm=rpm, heading_deg=None,
                             altimeter_centi_inhg=e.pop("altimeter_centi_inhg")))
    e.pop("demonstration")
    for s in p["sensors"]:
        if s["kind"] in RELATIVE_WIND:
            # Independent wind fixtures are incompatible with heading-relative outputs.
            s.update(baseline=0., slope=0., noise_stddev=0.)
            s["range_min"], s["range_max"] = CHANNELS[s["kind"]][2:4]
            s["warning_min"] = s["warning_max"] = None
    validate_profile(p)
    return p


def default_profile(category="custom_educational", *, profile_id=None):
    return _migrate_configuration(_version_two_profile(category, profile_id=profile_id))


def sensor_template(kind, sensor_id=None):
    name, unit, lower, upper, value = CHANNELS[kind]
    return dict(id=sensor_id or f"{kind}-1", name=name, kind=kind, unit=unit,
                interval_ns=100000000, seed=101, baseline=copy.deepcopy(value), noise_stddev=0.,
                enabled=kind != "gust_speed", range_min=lower, range_max=upper,
                warning_min=None, warning_max=None)


def _version_two_profile(category="custom_educational", *, profile_id=None):
    label, engine, count, speed = CATEGORIES[category]
    sensors = [sensor_template(kind) for kind in CHANNELS]
    for i, sensor in enumerate(sensors):
        sensor["seed"] = 101 + i
        if sensor["kind"] in ("airspeed", "ias", "tas", "groundspeed"):
            sensor["baseline"] = speed  # Preset inputs, not a computed air-data relationship.
            sensor["range_max"] = max(100., speed * 2)
    return dict(schema_version=2, profile_id=profile_id or str(uuid.uuid4()),
                name=f"{label} educational demo", identification="DEMO", category=category,
                engine_type=engine, engine_count=count, display_units=DisplayUnits.SYSTEMS[1], sensors=sensors,
                environment=dict(wind_direction_deg=0., wind_speed_mps=0., temperature_k=288.15,
                    pressure_pa=101325., altimeter_centi_inhg=2992, gust_enabled=False,
                    gust_speed_mps=0., demonstration="custom"))


def set_baseline(profile, sensor, value):
    if profile["schema_version"] == 3:
        if sensor["kind"] in RELATIVE_WIND:
            raise ValueError("Relative wind outputs cannot be independently configured")
        if sensor["kind"] == "altitude":
            profile["test_conditions"]["altitude_m"] = value
        elif sensor["kind"] == "engine_rpm":
            profile["test_conditions"]["engine_rpm"] = value * 60 / (2 * math.pi)
    sensor["baseline"] = copy.deepcopy(value)
    key = ENV_BINDINGS.get(sensor["kind"])
    if key:
        profile["environment"][key] = value
    elif sensor["kind"] == "altimeter_setting":
        conditions = profile["test_conditions"] if profile["schema_version"] == 3 else profile["environment"]
        conditions["altimeter_centi_inhg"] = round(value * 100)
        sensor["baseline"] = conditions["altimeter_centi_inhg"] / 100
    if key or sensor["kind"] in ("altimeter_setting", "altitude", "engine_rpm"):
        sync_environment(profile)


def sync_environment(profile):
    environment = profile["environment"]
    for sensor in profile["sensors"]:
        kind = sensor["kind"]
        if kind in ENV_BINDINGS:
            sensor["baseline"] = environment[ENV_BINDINGS[kind]]
        elif kind == "altimeter_setting":
            conditions = profile["test_conditions"] if profile["schema_version"] == 3 else environment
            sensor["baseline"] = conditions["altimeter_centi_inhg"] / 100
        if profile["schema_version"] == 3:
            if kind == "altitude":
                sensor["baseline"] = profile["test_conditions"]["altitude_m"]
            elif kind == "engine_rpm":
                sensor["baseline"] = profile["test_conditions"]["engine_rpm"] * 2 * math.pi / 60
        if kind == "gust_speed":
            sensor["enabled"] = environment["gust_enabled"]


def upgrade_profile(document):
    """Preserve legacy fixtures except incompatible independent wind components."""
    if document.get("schema_version") in (2, 3):
        result = copy.deepcopy(document)
        validate_profile(result)
        return _migrate_configuration(result) if result["schema_version"] == 2 else result
    if set(document) != {"schema_version", "name", "category", "sensors"} or document["schema_version"] != 1:
        raise ValueError("Expected profile schema 1, 2 or 3")
    result = _version_two_profile()
    result["name"] = document["name"]
    result["sensors"] = []
    for original in document["sensors"]:
        kind = original["kind"]
        if kind not in list(CHANNELS)[:9]:
            raise ValueError("Legacy schema has an unsupported channel kind")
        allowed = {"id", "name", "kind", "unit", "interval_ns", "seed", "baseline", "slope", "transform",
                   "noise_stddev", "missing_probability", "invalid_probability", "forced_fault"}
        if set(original) - allowed:
            raise ValueError("Unknown legacy sensor field")
        sensor = sensor_template(kind)
        sensor.update(copy.deepcopy(original))
        values = sensor["baseline"] if isinstance(sensor["baseline"], list) else [sensor["baseline"]]
        sensor["range_min"] = min(sensor["range_min"], min(values))
        sensor["range_max"] = max(sensor["range_max"], max(values))
        result["sensors"].append(sensor)
        if kind in ENV_BINDINGS:
            result["environment"][ENV_BINDINGS[kind]] = sensor["baseline"]
    validate_profile(result)
    return _migrate_configuration(result)


def _number(value):
    return type(value) in (float, int) and math.isfinite(value)


def _validate_profile(p):
    def require(condition, message):
        if not condition:
            raise ValueError(message)
    def text(value, limit):
        return isinstance(value, str) and 0 < len(value.encode("utf-8")) <= limit
    require(isinstance(p, dict), "Profile must be an object")
    version = p.get("schema_version")
    extra = {"specifications", "engine_configuration", "test_conditions"} if version == 3 else set()
    require(set(p) == {"schema_version", "profile_id", "name", "identification", "category", "engine_type",
                       "engine_count", "display_units", "sensors", "environment"} | extra, "Unknown or missing profile fields")
    require(type(version) is int and version in (2, 3), "Expected profile schema 2 or 3")
    require(text(p["profile_id"], 128) and text(p["name"], 256) and text(p["identification"], 128), "Invalid profile identity")
    require(p["category"] in CATEGORIES and text(p["engine_type"], 64), "Invalid category or engine type")
    require(type(p["engine_count"]) is int and 0 <= p["engine_count"] <= 16, "Engine count must be 0..16")
    require(p["display_units"] in DisplayUnits.SYSTEMS, "Unknown display unit system")
    e = p["environment"]
    limits = dict(wind_direction_deg=(0, 359.999999999), wind_speed_mps=(0, 200), temperature_k=(173.15, 373.15),
                  pressure_pa=(10000, 120000), gust_speed_mps=(0, 100))
    require(isinstance(e, dict) and set(e) == {*limits, "gust_enabled"} | ({"altimeter_centi_inhg", "demonstration"} if version == 2 else set()), "Invalid environmental fields")
    for key, (low, high) in limits.items():
        require(_number(e[key]) and low <= e[key] <= high, f"Environmental {key} exceeds bounds")
    t = p["test_conditions"] if version == 3 else e
    require(type(t["altimeter_centi_inhg"]) is int and 2500 <= t["altimeter_centi_inhg"] <= 3500, "Altimeter setting must be 25.00..35.00 inHg")
    require(type(e["gust_enabled"]) is bool and (version == 3 or e["demonstration"] in ("custom", "headwind", "tailwind", "crosswind")), "Invalid gust or demonstration setting")
    if version == 3:
        for section, bounds in {
            "specifications": dict(weight_kg=(.001, 1e6), fuel_capacity_l=(.001, 1e6), fuel_consumption_lph=(0, 1e6)),
            "engine_configuration": dict(rated_horsepower=(0, 1e6), rpm_min=(0, 100000), rpm_max=(0, 100000)),
        }.items():
            require(isinstance(p[section], dict) and set(p[section]) == set(bounds), f"Invalid {section} fields")
            for key, (low, high) in bounds.items():
                require(_number(p[section][key]) and low <= p[section][key] <= high, f"Invalid {key}")
        g = p["engine_configuration"]
        require(g["rpm_min"] < g["rpm_max"], "Engine RPM range must increase")
        require(set(t) == {"altitude_m", "engine_rpm", "heading_deg", "altimeter_centi_inhg"}, "Invalid test condition fields")
        require(_number(t["altitude_m"]) and -500 <= t["altitude_m"] <= 20000, "Invalid test altitude")
        require(_number(t["engine_rpm"]) and g["rpm_min"] <= t["engine_rpm"] <= g["rpm_max"], "Test RPM exceeds engine range")
        require(t["heading_deg"] is None or (_number(t["heading_deg"]) and 0 <= t["heading_deg"] < 360), "Heading must be absent or 0 <= degrees < 360")
    require(isinstance(p["sensors"], list) and 1 <= len(p["sensors"]) <= 256, "Profile needs 1..256 sensors")
    ids = set()
    for sensor in p["sensors"]:
        required = {"id", "name", "kind", "unit", "interval_ns", "seed", "baseline", "enabled", "range_min", "range_max"}
        allowed = required | {"slope", "transform", "noise_stddev", "warning_min", "warning_max", "missing_probability", "invalid_probability", "forced_fault"}
        require(isinstance(sensor, dict) and required <= set(sensor) <= allowed, "Unknown or missing sensor fields")
        require(text(sensor["id"], 128) and sensor["id"] not in ids and text(sensor["name"], 256), "Invalid or duplicate sensor identity")
        ids.add(sensor["id"])
        kind = sensor["kind"]
        require(kind in CHANNELS and sensor["unit"] == CHANNELS[kind][1], "Invalid sensor kind/canonical unit")
        require(type(sensor["enabled"]) is bool, "Sensor enabled must be boolean")
        require(type(sensor["interval_ns"]) is int and 0 < sensor["interval_ns"] <= 2**63-1, "Invalid sampling interval")
        require(type(sensor["seed"]) is int and 0 <= sensor["seed"] <= 2**32-1, "Invalid seed")
        low, high = sensor["range_min"], sensor["range_max"]
        require(_number(low) and _number(high) and low < high, "Sensor range must be finite and increasing")
        vector = kind in ("accelerometer", "gyroscope")
        for key in ("baseline", "slope"):
            value = sensor.get(key, [0., 0., 0.] if vector else 0.)
            values = value if vector else [value]
            require(isinstance(values, list) and len(values) == (3 if vector else 1) and all(_number(x) for x in values), f"Invalid {key} shape/value")
            if key == "baseline":
                require(all(low <= x <= high for x in values), "Baseline exceeds configured range")
            if kind == "gps_status":
                require(value in (0, 1) if key == "baseline" else value == 0, "Boolean signal must be 0/1 without slope")
        transform = sensor.get("transform", [[1,0,0],[0,1,0],[0,0,1]])
        require(isinstance(transform, list) and len(transform) == 3 and all(isinstance(row, list) and len(row) == 3 and all(_number(x) for x in row) for row in transform), "Transform must be finite 3x3")
        require(vector or transform == [[1,0,0],[0,1,0],[0,0,1]], "Scalar transform must be identity")
        require(_number(sensor.get("noise_stddev", 0)) and sensor.get("noise_stddev", 0) >= 0, "Invalid noise")
        require(kind != "gps_status" or sensor.get("noise_stddev", 0) == 0, "Boolean channels cannot have numeric noise")
        a, b = sensor.get("missing_probability", 0), sensor.get("invalid_probability", 0)
        require(_number(a) and _number(b) and a >= 0 and b >= 0 and a+b <= 1 and sensor.get("forced_fault", "none") in ("none", "missing", "invalid"), "Invalid fault configuration")
        for key in ("warning_min", "warning_max"):
            require(sensor.get(key) is None or (_number(sensor[key]) and low <= sensor[key] <= high), "Warning threshold exceeds range")
        require(sensor.get("warning_min") is None or sensor.get("warning_max") is None or sensor["warning_min"] <= sensor["warning_max"], "Warning thresholds are reversed")
        if kind in ENV_BINDINGS:
            require(abs(sensor["baseline"] - e[ENV_BINDINGS[kind]]) <= 1e-9, "Environmental default and channel baseline disagree")
        if kind == "altimeter_setting":
            require(abs(sensor["baseline"] - t["altimeter_centi_inhg"] / 100) <= 1e-9, "Altimeter default and channel baseline disagree")
        if version == 3:
            if kind in RELATIVE_WIND:
                require(sensor["baseline"] == 0 and sensor.get("slope", 0) == 0 and sensor.get("noise_stddev", 0) == 0, "Relative wind is derived; independent settings are forbidden")
            if kind == "altitude":
                require(abs(sensor["baseline"] - t["altitude_m"]) <= 1e-9, "Test altitude and channel baseline disagree")
            if kind == "engine_rpm":
                require(abs(sensor["baseline"] - t["engine_rpm"] * 2 * math.pi / 60) <= 1e-9, "Test RPM and channel baseline disagree")
        if kind == "gust_speed":
            require(sensor["enabled"] == e["gust_enabled"], "Gust enable and environmental setting disagree")
    require(len(json.dumps(p, allow_nan=False).encode("utf-8")) <= 262144, "Managed profile exceeds 256 KiB")


def validate_profile(profile):
    try:
        _validate_profile(profile)
    except (KeyError, TypeError, OverflowError, RecursionError) as error:
        raise ValueError(f"Malformed profile: {error}") from error


class ProfileRepository:
    """JSON persistence independent of widgets and backend connection state."""
    def __init__(self, folder: Path):
        self.folder = Path(folder)

    def _path(self, profile_id):
        if not isinstance(profile_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", profile_id):
            raise ValueError("Library profile ID must use letters, digits, hyphen or underscore")
        return self.folder / f"{profile_id}.json"

    def list(self):
        if not self.folder.exists():
            return []
        return [self.load(path.stem) for path in sorted(self.folder.glob("*.json"))]

    def load(self, profile_id):
        return read_profile(self._path(profile_id))

    def save(self, profile):
        validate_profile(profile)
        destination = self._path(profile["profile_id"])
        self.folder.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(".tmp")
        try:
            temporary.write_text(json.dumps(profile, indent=2, allow_nan=False), encoding="utf-8")
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)

    def duplicate(self, profile):
        result = copy.deepcopy(profile)
        result.update(profile_id=str(uuid.uuid4()), name=f"{profile['name'][:240]} (copy)")
        self.save(result)
        return result

    def delete(self, profile_id):
        self._path(profile_id).unlink()

    def import_file(self, path):
        result = read_profile(path)
        # Import is always a new library record; never overwrite an existing ID.
        result["profile_id"] = str(uuid.uuid4())
        self.save(result)
        return result

    def export_file(self, profile, path):
        validate_profile(profile)
        Path(path).write_text(json.dumps(profile, indent=2, allow_nan=False), encoding="utf-8")


def read_profile(path):
    with Path(path).open("rb") as source:
        raw = source.read(1024*1024 + 1)
    if len(raw) > 1024*1024:
        raise ValueError("Profile exceeds 1 MiB")
    try:
        return upgrade_profile(json.loads(raw))
    except (KeyError, TypeError, OverflowError, RecursionError) as error:
        raise ValueError(f"Malformed profile: {error}") from error
