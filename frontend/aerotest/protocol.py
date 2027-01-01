"""Version 1 wire validation and bounded incremental framing, independent of Qt."""

import json
import math
import uuid
from datetime import datetime, timezone

MAX_FRAME_BYTES = 1024 * 1024
MAX_BATCH_SAMPLES = 256
QUALITIES = {"valid", "missing", "invalid"}
FINDINGS = ("duplicate_sequence", "invalid_timestamp", "non_finite", "unknown_sensor",
            "invalid_metadata", "invalid_payload")


class ProtocolError(ValueError):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code


def require(condition: bool, detail: str) -> None:
    if not condition:
        raise ProtocolError("invalid_message", detail)


def text(value: object, *, empty: bool = False) -> bool:
    return isinstance(value, str) and (empty or bool(value)) and len(value.encode("utf-8")) <= 256


def natural(value: object) -> bool:
    return type(value) is int and 0 <= value <= 2**64 - 1


def number(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def validate_channel(channel: dict) -> None:
    require(isinstance(channel, dict), "Channel must be an object")
    if "access" in channel:
        require(channel["access"] == "read_only", "Instrumentation measurements must be read-only")
    if "enabled" in channel:
        require(type(channel["enabled"]) is bool, "Invalid channel enable state")
    for key in ("range_min", "range_max", "warning_min", "warning_max"):
        if key in channel:
            require(channel[key] is None or number(channel[key]), "Invalid channel range/threshold")
    for key in ("sensor_id", "name", "kind", "unit", "value_type"):
        require(text(channel.get(key)), f"Invalid channel {key}")
    for key in ("frame", "role", "reference", "angle_convention", "model_version"):
        require(text(channel.get(key), empty=True), f"Invalid channel {key}")
    require(channel["value_type"] in ("scalar", "vector3", "boolean"), "Invalid value shape")
    dependencies = channel.get("dependencies")
    require(isinstance(dependencies, list) and len(dependencies) <= 256
            and all(text(item, empty=True) for item in dependencies), "Invalid dependencies")


def validate_sample(sample: dict) -> None:
    require(isinstance(sample, dict), "Sample must be an object")
    validate_channel(sample.get("channel"))
    for key in ("sequence", "sim_time_ns", "config_revision"):
        require(natural(sample.get(key)), f"Invalid sample {key}")
    require(sample.get("validity") in ("valid", "missing", "invalid"), "Invalid validity")
    require("source_validity" in sample and sample["source_validity"] in (None, "valid", "missing", "invalid"),
            "Invalid source validity")
    require(sample.get("injected_fault") in ("none", "missing", "invalid"), "Invalid fault")
    findings = sample.get("findings")
    require(isinstance(findings, dict), "Missing findings")
    require(all(type(findings.get(key)) is bool for key in FINDINGS)
            and natural(findings.get("missing_before")), "Invalid findings")
    if "out_of_range" in findings:
        require(type(findings["out_of_range"]) is bool, "Invalid range finding")
    require("value" in sample, "Missing value")
    value = sample["value"]
    if value is None:
        require(sample["validity"] != "valid", "Valid sample requires value")
    elif sample["channel"]["value_type"] == "scalar":
        require(number(value), "Invalid scalar")
    elif sample["channel"]["value_type"] == "boolean":
        require(type(value) is bool, "Invalid boolean")
    else:
        require(isinstance(value, list) and len(value) == 3 and all(number(x) for x in value), "Invalid vector")


def validate(message: dict) -> None:
    def check_tree(value: object, level: int = 0) -> None:
        require(level <= 32, "JSON nesting exceeds 32")
        if type(value) is float:
            require(math.isfinite(value), "Nonfinite JSON number")
        if isinstance(value, dict):
            for child in value.values():
                check_tree(child, level + 1)
        elif isinstance(value, list):
            for child in value:
                check_tree(child, level + 1)
    check_tree(message)
    require(isinstance(message, dict) and type(message.get("schema_version")) is int, "Missing protocol version")
    if message["schema_version"] != 1:
        raise ProtocolError("unsupported_version", "Only schema_version 1 is supported")
    for key in ("type", "message_id", "sent_at_utc"):
        require(text(message.get(key)), f"Invalid envelope {key}")
    require("session_id" in message and (message["session_id"] is None or text(message["session_id"])), "Invalid session")
    payload = message.get("payload")
    require(isinstance(payload, dict), "Payload must be an object")
    kind = message["type"]
    if kind == "hello":
        versions = payload.get("versions")
        require(isinstance(versions, list) and 1 <= len(versions) <= 8
                and all(type(v) is int for v in versions), "Invalid versions")
    elif kind == "hello_ack":
        require(type(payload.get("version")) is int and payload["version"] == 1
                and isinstance(payload.get("capabilities"), list) and len(payload["capabilities"]) <= 64
                and all(text(v) for v in payload["capabilities"])
                and natural(payload.get("max_frame_bytes")), "Invalid handshake response")
    elif kind == "command":
        require(text(message.get("request_id")) and text(payload.get("name"))
                and isinstance(payload.get("arguments"), dict), "Invalid command")
    elif kind == "ack":
        require(text(message.get("request_id")) and text(payload.get("name")) and text(payload.get("state"))
                and isinstance(payload.get("result"), dict), "Invalid acknowledgment")
        if payload["name"] == "configure_profile":
            result = payload["result"]
            require(natural(result.get("config_revision")) and isinstance(result.get("profile"), dict), "Invalid configuration acknowledgment")
            validate_profile_document(result["profile"])
    elif kind == "error":
        require(text(payload.get("code")) and text(payload.get("detail")) and type(payload.get("fatal")) is bool,
                "Invalid error")
        require("request_id" not in message or text(message["request_id"]), "Invalid error correlation")
    elif kind == "telemetry":
        validate_sample(payload.get("sample"))
    elif kind == "telemetry_batch":
        samples = payload.get("samples")
        require(isinstance(samples, list) and 1 <= len(samples) <= MAX_BATCH_SAMPLES, "Invalid batch")
        for sample in samples:
            validate_sample(sample)
    elif kind == "sensor_metadata":
        if "profile" in payload:
            validate_profile_document(payload["profile"])
        if "config_revision" in payload:
            require(natural(payload["config_revision"]), "Invalid catalog revision")
        if "acquisition_duration_ns" in payload:
            require(type(payload["acquisition_duration_ns"]) is int and
                    0 < payload["acquisition_duration_ns"] <= 86400000000000, "Invalid acquisition duration")
        channels = payload.get("channels")
        require(isinstance(channels, list) and len(channels) <= 256, "Invalid catalog")
        for channel in channels:
            validate_channel(channel)
    elif kind == "statistics":
        require(all(natural(payload.get(k)) for k in ("total", "valid", "invalid", "missing", "duplicates", "dropped"))
                and isinstance(payload.get("buffer"), dict), "Invalid statistics")
    elif kind == "status":
        require(text(payload.get("connection")) and text(payload.get("state")), "Invalid status")
    elif kind == "heartbeat":
        require(type(payload.get("reply")) is bool, "Invalid heartbeat")
    else:
        raise ProtocolError("invalid_message", "Unknown message type")


def validate_profile_document(profile):
    from aerotest.profiles import upgrade_profile
    try:
        upgrade_profile(profile)
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise ProtocolError("invalid_message", f"Invalid profile document: {error}") from error


def envelope(kind: str, payload: dict, session_id: str | None = None) -> dict:
    return {"schema_version": 1, "type": kind, "message_id": str(uuid.uuid4()),
            "sent_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "session_id": session_id, "payload": payload}


def encode(message: dict) -> bytes:
    validate(message)
    line = json.dumps(message, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    if len(line) > MAX_FRAME_BYTES:
        raise ProtocolError("frame_too_large", "Frame exceeds 1 MiB")
    return line + b"\n"


def decode(line: bytes) -> dict:
    if len(line) > MAX_FRAME_BYTES:
        raise ProtocolError("frame_too_large", "Frame exceeds 1 MiB")
    def constant(_: str) -> None:
        raise ProtocolError("malformed_json", "Nonfinite JSON constant")
    try:
        message = json.loads(line.decode("utf-8"), parse_constant=constant)
        validate(message)
        return message
    except (UnicodeError, json.JSONDecodeError, RecursionError, OverflowError) as error:
        raise ProtocolError("malformed_json", "Invalid JSON document") from error


class LineFramer:
    def __init__(self) -> None:
        self.pending = bytearray()

    def feed(self, chunk: bytes) -> list[bytes]:
        if len(chunk) > 65536:
            raise ProtocolError("frame_too_large", "Read chunk exceeds 65536 bytes")
        lines = []
        parts = chunk.split(b"\n")
        for index, part in enumerate(parts):
            if len(self.pending) + len(part) > MAX_FRAME_BYTES:
                raise ProtocolError("frame_too_large", "Frame exceeds 1 MiB")
            self.pending.extend(part)
            if index < len(parts) - 1:
                lines.append(bytes(self.pending))
                self.pending.clear()
        return lines
