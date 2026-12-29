"""Bounded presentation state for validated synthetic telemetry; no Qt widgets."""
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
import math
import time
from aerotest.display_units import DisplayUnits


@dataclass
class ChannelState:
    metadata: dict
    sample: dict | None = None
    received_at: float | None = None
    history: deque = field(default_factory=lambda: deque(maxlen=1024))


def format_value(value: object) -> str:
    if value is None:
        return "—"
    if type(value) is bool:
        return "True" if value else "False"
    if isinstance(value, list):
        return " / ".join(f"{x:.4g}" for x in value)
    return f"{value:.7g}"


class DashboardModel:
    MAX_CHANNELS = 256
    MAX_EVENTS = 500

    def __init__(self) -> None:
        self.channels: dict[str, ChannelState] = {}
        self.connection = "disconnected"
        self.acquisition = "unknown"
        self.session_id: str | None = None
        self.stream_drained = True
        self.statistics: dict = {}
        self.samples = 0
        self.sequence_gaps = 0
        self.out_of_order = 0
        self.last_sequence: int | None = None
        self.latest_time = 0.0
        self.history_seconds = 30
        self.events: deque = deque(maxlen=self.MAX_EVENTS)
        self.event_number = 0
        self.catalog_revision = 0
        self.revision = 0
        self.stale_ids: set[str] = set()
        self.display = DisplayUnits()
        self.duration_ns: int | None = None
        self.last_error = ""
        self.active_profile: dict | None = None
        self.config_revision = 0

    def status_text(self) -> str:
        if self.connection != "connected":
            state = "Disconnected" if self.connection == "disconnected" else "Connecting"
            values = "last received values" if self.samples else "no measurements received"
            return f"{state} · {values}" + (f" · Error: {self.last_error}" if self.last_error else "")
        state = "Error" if self.acquisition == "failed" else "Connected" if self.acquisition == "unknown" else self.acquisition.title()
        reason = {"running": "measurements updating", "paused": "last values held; simulation clock paused",
                  "completed": "configured duration reached; last values held",
                  "stopped": "acquisition stopped; last values held", "ready": "awaiting Start",
                  "failed": "backend acquisition failed; last values held"}.get(self.acquisition, "synchronizing backend state")
        duration = self.display.time(self.duration_ns) if self.duration_ns is not None else "unknown (backend did not report)"
        return f"{state} · {reason} · Duration: {duration}"

    def freshness(self, key: str, now: float | None = None) -> str:
        quality = self.quality(key, now)
        if quality == "disabled":
            return "Disabled · no acquisition"
        if quality == "awaiting data":
            return "Awaiting data"
        if quality.startswith("stale"):
            return "Stale · last received"
        return "Held · last received" if "held" in quality else "Live · updating"

    def event(self, severity: str, detail: str) -> None:
        self.event_number += 1
        stamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        self.events.append((self.event_number, stamp, severity, detail[:500]))

    def warning_status(self, key: str) -> str:
        state = self.channels[key]
        if not state.sample or state.sample["value"] is None:
            return ""
        value = state.sample["value"]
        values = value if isinstance(value, list) else [value]
        lower, upper = state.metadata.get("warning_min"), state.metadata.get("warning_max")
        if lower is not None and any(x < lower for x in values):
            return "warning below threshold"
        if upper is not None and any(x > upper for x in values):
            return "warning above threshold"
        return ""

    def catalog(self, channels: list[dict]) -> None:
        previous = self.channels
        self.channels = {}
        for metadata in channels[:self.MAX_CHANNELS]:
            key = metadata["sensor_id"]
            state = previous.get(key)
            if state is None or state.metadata != metadata:
                state = ChannelState(dict(metadata))
            self.channels[key] = state
        self.catalog_revision += 1
        self.revision += 1

    def begin_session(self, session_id: str | None) -> None:
        if self.session_id == session_id:
            return
        self.session_id = session_id
        self.stream_drained = session_id is None
        self.samples = self.sequence_gaps = self.out_of_order = 0
        self.last_sequence = None
        self.latest_time = 0.0
        self.statistics = {}
        self.stale_ids.clear()
        for state in self.channels.values():
            state.sample = None
            state.received_at = None
            state.history.clear()
        self.revision += 1

    def set_acquisition(self, state: str) -> None:
        if state != self.acquisition:
            self.acquisition = state
            self.event("ACQUISITION", f"Backend confirmed {state}")

    def ingest(self, session_id: str, samples: list[dict], now: float | None = None) -> None:
        if session_id != self.session_id:
            self.event("WARNING", "Ignored telemetry from an unconfirmed session")
            return
        now = time.monotonic() if now is None else now
        for sample in samples:
            if self.active_profile is not None and sample["config_revision"] != self.config_revision:
                self.event("WARNING", "Ignored telemetry from a different configuration revision")
                continue
            key = sample["channel"]["sensor_id"]
            if key not in self.channels:
                if len(self.channels) >= self.MAX_CHANNELS:
                    continue
                self.channels[key] = ChannelState(dict(sample["channel"]))
                self.catalog_revision += 1
            sequence = sample["sequence"]
            if self.last_sequence is not None and sequence <= self.last_sequence:
                self.out_of_order += 1
                continue
            self.sequence_gaps += max(0, sequence - (self.last_sequence + 1 if self.last_sequence is not None else 0))
            self.last_sequence = sequence
            state = self.channels[key]
            old_quality = state.sample["validity"] if state.sample else None
            if sample["validity"] != old_quality and (old_quality is not None or sample["validity"] != "valid"):
                self.event("WARNING" if sample["validity"] != "valid" else "SENSOR",
                           f"{key}: {sample['validity']} (fault: {sample['injected_fault']})")
            state.sample = sample
            state.received_at = now
            timestamp = sample["sim_time_ns"] / 1e9
            self.latest_time = max(self.latest_time, timestamp)
            value = sample["value"] if sample["validity"] == "valid" else None
            values = tuple(value) if isinstance(value, list) else (float(value),) if value is not None else (math.nan,)
            state.history.append((timestamp, values))
            self.samples += 1
        self.prune()
        self.revision += 1

    def prune(self) -> None:
        cutoff = self.latest_time - self.history_seconds
        for state in self.channels.values():
            while state.history and state.history[0][0] < cutoff:
                state.history.popleft()

    def quality(self, key: str, now: float | None = None) -> str:
        state = self.channels[key]
        if not state.metadata.get("enabled", True):
            return "disabled"
        if state.sample is None:
            return "awaiting data"
        now = time.monotonic() if now is None else now
        interval = state.metadata.get("interval_ns", 0) / 1e9
        # Pausing stops simulation time; its held values are explicitly labeled.
        stale = self.connection != "connected" or (self.acquisition == "running" and
                state.received_at is not None and now - state.received_at > max(2.0, 3 * interval))
        quality = state.sample["validity"]
        if stale:
            return f"stale · {quality}"
        return f"{quality} · held" if self.acquisition in ("paused", "stopped", "completed", "failed") else quality

    def update_staleness(self, now: float | None = None) -> None:
        stale = {key for key in self.channels if self.quality(key, now).startswith("stale")}
        for key in stale - self.stale_ids:
            self.event("WARNING", f"{key}: stale measurement")
        self.stale_ids = stale
