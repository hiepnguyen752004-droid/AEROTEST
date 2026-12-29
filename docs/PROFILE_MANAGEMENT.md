# Phase 6 aircraft, sensor and environmental management

Phase 6 extends the existing C++20 acquisition/sensor classes and Python dashboard.
All values are educational synthetic instrumentation. IAS, TAS, groundspeed and
wind component readings are independent prescribed signals, not a validated
aircraft, atmosphere, air-data or guidance solution. No Phase 7 flight scenario,
runtime target tracking, coordinated wind behavior or new sensor engine is added.

## Working with profiles

Launch with the existing [Windows launcher](../Start-AeroTest.cmd), connect and
open Aircraft Management or Sensor Management from navigation. The initial backend
profile is loaded into an editable draft once, without applying a change. Version 1
profiles are explicitly migrated for editing while the original backend snapshot
and existing measurement values remain intact until an accepted Apply.
The existing nine-channel legacy profile keeps exactly those nine channels;
choose Create with a category preset or Add channel to declare the additional
air-data/environment instruments. Editing environmental defaults alone does not
invent undeclared channels.

Aircraft Management offers nine configurable category presets: single-engine and
multi-engine propeller, turboprop, commercial passenger, business jet, cargo,
helicopter, research/experimental and custom educational. Create selects the current
category preset. Edit name, identification, engine type/count, preferred dashboard
units, prescribed instrument values and environmental defaults. The presets are
demonstration settings, not aircraft-specific performance data. Instrument availability,
input/display ranges, thresholds, frequency and noise live in the sensor configuration.

- **Save defaults locally** validates and atomically saves a JSON library record.
- **Apply to backend** submits the complete draft with the expected configuration
  revision, then displays the acknowledgment or rejection. Stop and drain acquisition
  first; Apply never starts acquisition automatically. Start uses the accepted snapshot.
- **Load saved** and **Load active** explicitly choose the source of an editable draft.
- **Cancel draft edits** restores the last loaded, saved or acknowledged checkpoint,
  including sensor edits staged since that checkpoint.
- **Restore factory** places category defaults in the draft, preserving its name,
  identification and profile ID. Save/Apply is still required.
- Duplicate and import create new library IDs; import never silently overwrites an
  existing record. Export writes the current validated draft. Delete confirms removal
  of the selected local record; an already active backend snapshot remains available.

Defaults are stored under ignored `data/local/profiles` beside the project. Set
`AEROTEST_PROFILE_DIR` to choose another directory. File names accept only letters,
digits, hyphen and underscore; no profile ID can escape that directory. Saves use
a temporary file and `os.replace`. Disk errors/invalid files are surfaced by the page.
The library is local JSON, not the future telemetry recording database. Active
configuration is retained in server memory across connections, not across server
restart. The Windows launcher continues using the existing startup profile; select
and Apply another saved profile after connection when desired.

## Ownership and command sequence

```mermaid
flowchart LR
  Library[ProfileRepository / local JSON] <--> Draft[ProfileDraft / editor checkpoint]
  Aircraft[AircraftManagement / EnvironmentPanel] --> Draft
  Sensors[SensorManagement] --> Draft
  Draft --> Controller[Existing DashboardController]
  Controller -->|configure_profile + expected_revision| Client[Existing TelemetryClient / TCP JSON]
  Client --> Server[Existing C++ TelemetryServer]
  Server --> Validate[load_profile + validate_profile + Acquisition bounds]
  Validate -->|idle commit| Snapshot[Accepted profile + revision]
  Snapshot --> Acquisition[Existing Acquisition / Simulation / SyntheticSensor]
  Snapshot -->|ACK then catalog| Model[DashboardModel / existing cards and graphs]
```

Python owns local CRUD and draft presentation. C++ is authoritative for acquisition
configuration. `configure_profile` takes exactly `profile` and `expected_revision`.
The existing schema-version-1 command/ACK/error envelopes and request correlation
are reused; profile schema version 2 is independent of wire schema version 1.
The capability is advertised in `hello_ack`. Old backends leave Apply unavailable.

Configuration is rejected while running, paused or still draining. The server I/O
owner parses/validates a candidate and constructs an unstarted Acquisition to check
duration/sample-slot limits. Only after validation does it join the finished consumer,
release the old acquisition, replace the profile, increment the revision and reset
the session to null/ready. It sends ACK, then full metadata and ready status. No
worker's mutable sensor state is edited concurrently. Failed validation leaves the
previous profile, revision and held measurements intact.

Every subsequent telemetry sample carries the committed revision. The dashboard
clears old session/history data on accepted configuration, rebuilds cards/table/graph
choices from the new catalog and ignores mismatched revisions. Disabled channels
remain explicitly visible as disabled, have no fabricated samples, and are omitted
from graph choices. All-disabled configuration may be saved/applied, but Start is
rejected until at least one sensor is enabled. Existing reconnect, pending command,
duplicate request, stop/drain and bounded history semantics remain in force. Unknown
command results are never automatically replayed; reconnect/Load active resynchronizes.

## Profile schema and validation

The formal structural contract is [profile-v2.schema.json](../schemas/profile-v2.schema.json).
Production validation also enforces cross-field semantics that JSON Schema cannot
express directly. Strict version 1 loading is preserved; new fields/channel kinds
require version 2. Existing version 1 signals, seeds, noise, slopes and transforms
are retained during explicit migration to an editable version 2 document.

| Field | Contract |
| --- | --- |
| schema_version | Integer 2; version 1 remains accepted by the original loader |
| profile_id / identification / name | Nonempty; 128 / 128 / 256 UTF-8 bytes; library IDs additionally have a safe filename alphabet |
| category | One of the nine documented educational category tokens |
| engine_type / engine_count | Descriptive type up to 64 bytes; integer count 0..16 |
| display_units | SI Engineering Units or Aviation Units |
| sensors | 1..256 unique IDs; disabled records retained as declared availability |
| environment | Complete per-profile prescribed defaults below |

Managed configuration payloads are limited to 256 KiB. Files are read with the
existing 1 MiB bound; C++ profile nesting remains limited to 16. TCP frames remain
limited to 1 MiB. The Qt transmit queue is bounded at 2 MiB so a complete managed
profile fits without introducing another transport. The existing 64 outstanding
request bound, backend buffers and 10-million scheduled-slot / 24-hour limits remain.

Each sensor retains original ID/name/kind/canonical unit, interval in integer ns,
32-bit seed, scalar or XYZ baseline/slope, optional 3×3 transform, noise and fault
configuration. Version 2 adds Boolean `enabled`, finite increasing `range_min` /
`range_max` and optional `warning_min` / `warning_max`. Baseline components must lie
within the configured range; thresholds must lie inside it and be ordered. Units
must match kind, transforms are identity for scalar/status channels, GPS baseline
is numeric 0/1 with no slope/noise, and probabilities remain nonnegative with sum ≤1.

Disabled sensors are skipped by the existing scheduler, so they consume neither
scheduled slots nor sequence numbers. Effective observed validity now includes
`out_of_range` for post-transform/noise samples outside configured validation bounds.
The original value and source validity remain available. Warning thresholds are
presentation advisories, separate from observed invalidity, injected faults and
receipt freshness. Range and threshold values appear in sensor configuration and
converted dashboard tooltips; live graphs retain their existing automatic scaling.

## Environmental and measurement semantics

Environment settings bind to the corresponding **prescribed baseline** channels.
Saving or applying a profile requires agreement between environmental defaults and
those baselines; neither source silently overrides a conflicting document. The
editor updates both representations as one draft operation. No atmospheric value
is inferred from altitude, and changing the setting does not change altitude.

| Environmental field | Stored unit / bound | Editor |
| --- | --- | --- |
| wind_direction_deg | degrees from-direction, 0 ≤ value < 360 | degrees |
| wind_speed_mps | m/s, 0..200 | knots |
| temperature_k | K, 173.15..373.15 | °C, labeled outside air temperature |
| pressure_pa | Pa, 10000..120000 | inHg, explicitly raw atmospheric pressure |
| altimeter_centi_inhg | integer 2500..3500 | inHg or hPa; canonical resolution 0.01 inHg |
| gust_enabled / gust_speed_mps | Boolean and m/s 0..100 | optional fixed independent gust indication in knots |
| demonstration | custom/headwind/tailwind/crosswind | independent indication preset |

Settings 29.92, 29.95 and 30.05 are stored as 2992, 2995 and 3005 hundredths. hPa
entry converts with `1 inHg = 33.86389 hPa` and rounds once to integer hundredths.
Unit switching without editing preserves the original value. Raw pressure and
altimeter setting are distinct kinds, quantities and labels. Gust speed is a fixed
independent demonstration value in Phase 6; time-varying gust models remain Phase 7.

The headwind/tailwind/crosswind preset writes the chosen independent indication
to the entered wind speed and the other two to zero. This is a documented UI preset,
not a heading-relative vector projection. Custom permits separate signed crosswind
and nonnegative headwind/tailwind readings. IAS, TAS, groundspeed and unqualified
airspeed have separate channels and arbitrary prescribed baselines. Their equality
in some factory presets is a chosen input, not a calculated air-data relationship.

Canonical speed channels use m/s, wind direction degrees, outside-air temperature K
and the explicit setting channel inHg. [DisplayUnits](../frontend/aerotest/display_units.py)
extends the Phase 5.1 centralized conversions to all new speed/temperature channels.
Cards, graphs and table readings share SI/aviation conversion. Sensor ranges/noise/
threshold editors explicitly use raw units; each label identifies them. Numerical
controls use appropriate display precision while retaining the original full-precision
raw number unless edited. Vector inputs and values have separate X/Y/Z rows; Boolean
channels use a check box. Later aircraft dynamics, atmosphere, density corrections,
wind-vector addition, attitude and scripted scenarios remain Phase 7 or their other
existing owning phases.

## Verification

[test_profiles.py](../frontend/tests/test_profiles.py) covers category presets, CRUD,
imports/exports, validation, environmental bounds/settings, aviation conversions,
revision/ACK/error handling, scheduling rejection, disabled sensors and real backend
samples. [management_checks.py](../frontend/tests/management_checks.py) runs isolated
QApplication acceptance and native captures with actual acquisition, legacy and new
profiles, save/apply/cancel/restore, scalar/XYZ/Boolean editing, dynamic catalogs and
960×640 resizing. C++ profile tests cover version 2 round trips, new kinds, settings,
disabled scheduling and observed range invalidity. All earlier C++/Python regressions
remain required. Actual results, graphical inspection and limits are in
[PROGRESS.md](../PROGRESS.md); do not infer certification beyond those executed checks.
