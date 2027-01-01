# Aircraft configuration and instrumentation (Phase 6.1)

This section supersedes the historical Phase 6 independent instrument/environment
editing contract retained below. All values are synthetic and educational.

## Configuration ownership

Schema 3 extends the existing profile loader, repository and configure_profile
transaction. Schemas 1 and 2 remain readable by C++; Python explicitly migrates
them for editing. Loading/migrating a draft never changes active measurements.
The original sensor IDs, channel availability, display unit preference, ranges,
seeds, faults and non-wind fixture signals are retained. Legacy independent
head/tail/crosswind baselines/slopes/noise are discarded during migration; heading
starts absent. Legacy backend wind-component samples are unavailable until a
schema 3 configuration with heading is applied. Generic specification defaults
are editable educational assumptions, not data inferred for a real aircraft.

| Component | Canonical configuration / meaning |
| --- | --- |
| specifications | weight_kg (configured mass), fuel_capacity_l, fuel_consumption_lph (descriptive nominal rate) |
| engine_configuration | rated_horsepower (mechanical hp per engine), rpm_min, rpm_max |
| test_conditions | altitude_m (initial static altitude fixture), engine_rpm (RPM), heading_deg (nullable), altimeter_centi_inhg (integer hundredths) |
| environment | wind_direction_deg, wind_speed_mps, temperature_k (OAT), pressure_pa (raw pressure), gust_enabled, gust_speed_mps |
| sensors | Existing declared instrumentation channels, canonical units, enabled state, sampling, fixture/noise/fault and range metadata |
| instrumentation | Backend-owned Measurement records; values are never filled from frontend configuration |

Aircraft identity, engine type/count and display_units remain on the existing
profile. The sensors array is the single supported-channel inventory; no duplicate
availability list is maintained. Environment/condition inputs are bound to existing
sensor baselines only for channels declared by the profile. Conflicting files are
rejected by both validators, rather than silently overriding either representation.
The GUI updates these bindings in one draft operation. Configured test RPM must lie
inside the aircraft engine range. This range constrains the configured input, not
future noisy/faulty measured samples. Absolute structural bounds are specified in
[profile-v3.schema.json](../schemas/profile-v3.schema.json); cross-field constraints
and finite/type checks also run in C++ and Python. Existing size/scheduling limits apply.

## Frontend workflow and output access

Aircraft Management has five sections: Aircraft Specifications, Engine Configuration,
Flight Test Conditions, Environmental Conditions, and Read-only Instrumentation
Outputs. Specifications include weight, fuel capacity and nominal hourly consumption;
engine settings include rated power and RPM range. Test altitude, RPM, heading and
altimeter setting are adjustable conditions; OAT and wind belong to the environment.
Output rows show airspeed/IAS/TAS, groundspeed, remaining fuel, indicated altitude
and relative wind directly from the same DashboardModel samples as the dashboard,
with active catalog units and quality/freshness. Unsaved drafts cannot overwrite
these readings. The output table has no editable items or measurement commands.

Sensor Management retains advanced diagnostic fixture editing for sensor tests;
normal output baselines are disabled unless the explicit advanced fixture checkbox
is enabled. It edits next-session configuration only, never received Measurement
values. Relative wind has no independent baseline, slope or noise controls, even
in advanced mode. Sensor enable/disable, sampling, ranges, warning thresholds and
fault configuration continue to use the existing interfaces.

The centralized DisplayUnits service supports SI and aviation inputs/outputs,
including kg/lb, L/US gallon, L/h/US gallon per hour, kW/mechanical hp and rad/s/RPM.
Conversions use 1 lb = 0.45359237 kg, 1 US gallon = 3.785411784 L and
1 mechanical hp = 745.6998715822702 W. Existing m/ft, m/s/kt, K/°C and inHg/hPa
conversions remain. Switching units retains full canonical values until edited.
Altimeter input units remain independently selectable with integer-hundredth storage.

## Measurement semantics and processing boundary

Catalogs and samples carry explicit role, reference, angle_convention, dependencies,
model_version and access=read_only. Roles distinguish configured_input (environment
and pressure setting observations), recorded_measurement (synthetic sensor readings),
and derived_output (heading-relative wind). "Recorded" identifies measurement
provenance; it does not claim SQLite recording is implemented. All telemetry values,
including configured-input observations, are read-only on the receiving side.

The existing ISimulatedSensor -> Simulation -> InstrumentationProcessor ->
MeasurementValidator -> Acquisition -> telemetry server path is reused.
InstrumentationProcessor is a pure per-sample processing boundary composed with
an immutable configuration snapshot. instrumentation_metadata provides matching
catalog/sample semantics. Subsequent processing modules can consume Measurement
plus the explicit dependencies without creating a second GUI calculation engine.

Heading and wind direction are degrees clockwise from true north in [0,360).
Wind direction is meteorological FROM; heading 0 means north and is distinct from
an absent heading. There is no magnetic variation/track assumption. For heading h,
wind FROM d and steady wind speed V, let a=(d-h)*pi/180. Signed headwind is
H=V*cos(a); headwind=max(H,0), tailwind=max(-H,0), crosswind=-V*sin(a).
Crosswind is positive TOWARD the aircraft's right, so wind FROM its right is negative.
Values below 1e-12 m/s in magnitude are rounded to zero to suppress trigonometric
cardinal-angle residue. Heading absence yields null/missing wind-component samples,
even in calm conditions; no classification is inferred from direction alone.
Independent headwind/tailwind/crosswind configuration and old indication presets
are rejected in schema 3. Gust remains a separate fixed diagnostic channel and
is explicitly excluded from this steady-wind projection.

This is an architecture correction only. Airspeed/IAS/TAS/groundspeed remain
independent synthetic sensor fixtures; no performance, wind-addition, density or
flight dynamics model is implied by power/weight inputs. Remaining fuel remains
the measured fraction, not capacity minus a simulated burn. Indicated altitude is
the static synthetic altitude measurement without an atmospheric/setting correction;
setting changes do not yet alter it. No heading instrument or scenario engine is
added. Later physical/atmospheric processing retains its original phase ownership.

Verification covers schema 1/2/3 compatibility, configuration validation and
persistence, read-only UI/metadata, real backend projection and heading absence,
units, catalog revisions and dashboard synchronization. Actual executed results
and remaining limitations are recorded in [PROGRESS.md](../PROGRESS.md).

## Historical Phase 6 contract (superseded where corrected above)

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
