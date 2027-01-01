# AeroTest system architecture

Status: full-system design; Phases 1 through 6.1 (including 5.1) are implemented. Later components remain planned.
The complete [project specification](../PROJECT_REQUIREMENTS.md) was reviewed before
application code was written. See [roadmap](ROADMAP.md), [dependencies](DEPENDENCIES.md),
and [progress](../PROGRESS.md) for implementation and verification status.

## Scope and boundaries

AeroTest is a Windows x64, local desktop engineering workstation for synthetic
instrumentation and offline analysis. It is not a flight dynamics simulator or an
aircraft control system. All sessions, exports, and reports must identify synthetic
data. Aircraft profiles determine available channels; no aircraft model is built
into the GUI. C++20 owns acquisition and online processing; Python owns presentation,
persistence, independent analysis, replay, and reports.

## Components and data flow

Phase 6.1 separates AircraftSpecifications, EngineConfiguration, TestConditions
and EnvironmentSettings inside the existing immutable AircraftProfile snapshot.
The sensors inventory remains the sole supported-channel declaration. C++ owns
read-only Measurement outputs; the GUI edits configuration rather than live samples.
The composed InstrumentationProcessor projects configured steady wind relative to
an explicitly supplied true heading, emitting missing values when heading is absent.
The shared instrumentation_metadata function labels configured-input observations,
recorded synthetic measurements and derived outputs consistently in catalogs and
samples, with read-only access and explicit dependencies/model provenance.
Both GUI output sections consume the same DashboardModel sample state; Python
performs display-unit conversions only. Schema 3 migrates legacy drafts while the
existing schemas 1/2, sensor interfaces, acquisition and wire schema 1 remain usable.
The normative configuration boundaries, formulas, migration behavior and limitations
are in [profile management](PROFILE_MANAGEMENT.md). Historical Phase 6 independent
wind/input descriptions below are superseded by that correction. No Phase 7
air-data, atmosphere, fuel-burn or scenario model is included.

```mermaid
flowchart LR
  Profiles[Aircraft and scenario JSON] --> Engine[C++ scenario engine]
  Engine --> Sensors[Synthetic sensor interfaces]
  Sensors --> DAQ[Acquisition and bounded buffers]
  DAQ --> Math[Eigen processing and validation]
  Math --> Server[Local TCP server]
  Server <-->|Versioned newline-delimited JSON| Client[Python asynchronous client]
  Client --> UI[PySide6 GUI and PyQtGraph]
  Client --> Writer[SQLite writer worker]
  Writer --> DB[(SQLite)]
  DB --> Replay[Recorded-data replay]
  DB --> Analysis[NumPy and Pandas analysis]
  Replay --> UI
  Analysis --> Reports[HTML PDF CSV JSON reports]
  Analysis --> UI
```

The diagram describes the full target system. Phase 2 implements JSON profile
loading, synthetic sensors, bounded acquisition and basic Eigen operations, described
in [sensor simulation](SENSOR_SIMULATION.md). Backend and Python entry points remain
independent by default. Phase 4 `--serve` opens a loopback socket and the separate
Qt telemetry client connects asynchronously; neither creates a database.

| Module | Owner and responsibilities | Interface and constraints |
| --- | --- | --- |
| Aircraft configuration | Backend validated profile snapshot; Python editor and repository | Versioned JSON; immutable snapshot per session; channel IDs, units, ranges, thresholds |
| Scenario management | C++ state machine | Manual commands or timed automatic steps; one simulation clock and seed; ground through shutdown; target-altitude transition |
| Sensor simulation | C++ sensor abstraction and composed noise/fault models | Samples with sensor ID, simulated time, value, units, quality; injectable random seed; sampling rate per sensor |
| Acquisition | C++ acquisition coordinator | Sequence tracking, finite bounded queues, backpressure statistics, batch handoff |
| Mathematical processing | C++ Eigen service | Pure vector/matrix, projection, covariance, calibration, and residual operations; units and frames explicit |
| Validation | C++ online rules; Python independent offline validators | Injected fault events and observed validation findings are different records |
| Communication | C++ server and Python Qt-network client | Loopback-only TCP; bounded newline-delimited JSON; correlated commands and explicit errors |
| Recording | Python repository and dedicated SQLite writer | Transactions, migrations, idempotent measurement keys; never write on GUI thread |
| GUI | PySide6 main thread and PyQtGraph | Eleven specified navigation pages added only when functional; bounded chart history |
| Analysis | Python NumPy/Pandas services | Query recorded datasets; independent numerical reference calculations |
| Replay | Python replay controller | Read-only recorded measurements, seek/event navigation, explicit replay label; no random generator |
| Verification | GoogleTest, Pytest, integration harness | Requirement IDs, expected/actual results, timestamps, coverage, failure detail |
| Reports | Python report service | Shared analysis results; HTML first, Qt PDF export later; synthetic-data labels and limitations |

Use composition for services. Use inheritance only for real shared abstractions such
as simulated sensors. Keep entry points limited to argument parsing and lifecycle.
Do not duplicate production mathematics in the frontend; independent NumPy calculations
serve offline validation and analysis.

Phase 3 extends the existing acquisition coordinator with lifecycle controls, optional pacing, validation and statistics. Its implemented producer-consumer boundary and synchronization are documented in [DAQ.md](DAQ.md).
Phase 4 composes that coordinator with a Winsock server, bounded outbound queue,
dedicated DAQ consumer and widget-independent Qt client. Ownership, implemented
class/sequence diagrams, error behavior and wire contracts are documented in
[COMMUNICATION_PROTOCOL.md](COMMUNICATION_PROTOCOL.md). Phase 5 GUI integration is
implemented by MainWindow, reusable navigation/status/workspace widgets, a
widget-independent DashboardController and bounded DashboardModel. The existing
TelemetryClient receives actual backend telemetry; a 10 Hz timer paints the latest
state and one selected PyQtGraph channel independently of acquisition rates. See
[DASHBOARD.md](DASHBOARD.md) for class ownership, stale/held quality, bounded history,
confirmed controls, high-DPI behavior, startup, tests and visual verification.

## Runtime lifecycle and threading (planned integration)

Phase 6 configuration integration is implemented by the existing server I/O owner:
candidate validation plus acquisition bounds check, idle/drained snapshot replacement,
configuration revision, ACK then full catalog. Worker-owned sensors are never edited
concurrently. The existing scheduler skips disabled SensorConfig records. New scalar
kinds reuse SyntheticSensor's baseline/slope/noise model. Python ProfileRepository
owns local JSON CRUD, ProfileDraft owns checkpoints, AircraftManagement and the
reusable EnvironmentPanel edit prescribed defaults, and SensorManagement edits
individual scalar/vector/Boolean settings. Existing MainWindow, DashboardController,
DashboardModel, TelemetryClient, unit service and widgets remain composed together.
The initial active legacy profile is editable without changing the backend until
Apply. See [profile management](PROFILE_MANAGEMENT.md) for schema/ownership/sequence
and explicit independent-measurement semantics. The lifecycle list below describes
the full future integration; recording/scenario workers remain unimplemented.

1. Python loads settings and starts its event loop; backend is independently launched.
2. Backend validates profile/scenario data, binds exclusively to `127.0.0.1`, and
   accepts a version handshake before a session may start.
3. A C++ acquisition worker uses a monotonic scheduler. A processing worker drains
   bounded batches; an IPC worker transmits results. Use RAII, `std::thread`,
   `std::mutex`, `std::condition_variable`, and `std::atomic` for ownership and shutdown.
   Never busy-wait. Make queue capacity and overflow policy explicit and observable.
4. Python uses Qt asynchronous socket notifications and timers; the GUI never waits
   for an acknowledgment. A database worker owns its SQLite connection. Analysis and
   report jobs run outside the GUI thread and return signals with immutable results.
5. Stop acquisition, wake queues, drain accepted records with a timeout, mark session
   completion/interruption, disconnect clients, and join all workers. Commands are
   acknowledged or explicitly rejected. Pause stops simulated time, not responsiveness.

Wall-clock transport timing and simulation timing are separate. Playback speed
changes wall-clock pacing (0.5, 1, 2, 5, 10 times), never sample values or simulation
timestamps. Reproducibility records seed, schema, scenario, profile, and software
versions; thread scheduling must not change the PRNG draw order.

## Message contract proposal (Phase 4 implementation)

Implemented Phase 4 contract: [COMMUNICATION_PROTOCOL.md](COMMUNICATION_PROTOCOL.md)
and [JSON Schema](../schemas/communication-v1.schema.json). Those documents and runtime
validators define current names (`hello`, `hello_ack`, `ack`, `status`, etc.). The
paragraphs below retain the original broader proposal for future scenario/recording
events and controls; they are not a claim that those later features exist.

One UTF-8 JSON object per line; protocol version starts at 1. Initial maximum frame
size: 1 MiB, configurable downward. Reject oversized frames before unbounded allocation.
Envelope fields: `schema_version`, `type`, `message_id`, `session_id` (nullable before
start), `sent_at_utc` (ISO 8601 UTC), and `payload`. Commands also carry `request_id`;
acknowledgments and errors echo it. Never serialize NaN or infinity: use null with
an explicit quality/error flag. Define JSON schemas and framing tests in Phase 4.

Planned message types: hello/status, telemetry_batch, command, acknowledgment,
error, warning, session_event. Commands cover profile/scenario/sensor configuration,
manual targets, faults, start/pause/resume/stop/reset, and recording. Telemetry includes
monotonic integer `sequence`, integer `sim_time_ns`, channel ID, finite value or null,
unit, and quality. Distinguish transport loss, disabled channels, and intentional
missing-data faults. Reset begins a new session/sequence domain. Reconnect uses
bounded exponential backoff and requires state resynchronization; no silent command
retry for non-idempotent operations. Disconnect marks the UI stale and records gaps.

## Data model proposal (recording phase)

SQLite tables: schema_migrations, aircraft_profiles, scenarios, sessions, channels,
measurements, phase_events, injected_faults, warning_events, validation_results,
engineering_notes, and requirement_results. Sessions retain immutable configuration
snapshots and software versions even if a profile is edited later. Measurements use
`UNIQUE(session_id, sequence, channel_id)` and indexes on `(session_id, sim_time_ns)`;
events carry simulation time and UTC provenance. Enable foreign keys, use WAL with
one writer, commit bounded batches, and recover unfinished sessions as interrupted.
CSV/JSON export and reports share a repository query layer. Database replay reads
the original values and timestamps. Store databases under ignored local data paths.

## Units and mathematical conventions

Canonical values use SI: seconds/nanoseconds for time, metres, metres per second,
pascals, kelvin, volts, radians, radians per second, and metres per second squared.
RPM, percentages, knots, feet, degrees, and Celsius are named display units with
explicit conversions at system boundaries. Sensor channel metadata includes units
and coordinate frame. Calibration input and output units are documented together.
Educational frame transformations are not navigation or flight-control algorithms.

Magnitude, dot/cross products and basic matrix mapping are implemented in Phase 2.
The remaining formulas below are design requirements for later mathematical processing:

- Magnitude: `||v|| = sqrt(v^T v)`; component units must agree. Dot product is `a^T b`;
  cross product assumes a documented right-handed three-dimensional frame.
- Frame conversion: `v_target = R v_source`, with a documented rotation order and
  `R^T R = I`, `det(R) = +1`. Angles use radians internally.
- Calibration: `y = A x + b`; solve overdetermined least squares with QR or SVD,
  avoiding explicit inversion. Report rank deficiency and input/output units.
- Residual: `r = y_reference - y_calibrated`; units match output channels.
- Sample covariance: `C = sum((x_i - mean)(x_i - mean)^T)/(N-1)`, `N >= 2`;
  entries have product units. Missing/invalid rows follow an explicit exclusion policy.
- Standard deviation uses the same `N-1` sample convention unless a report explicitly
  requests population statistics. Comparisons use absolute and relative tolerances.

Phase 2 tests known Eigen vector/matrix references and reproducible sensor fixtures.
Calibration datasets and independent NumPy validation remain Phase 11 work. Phase 1
checks only dependency availability and initialization.

## Aviation extension integration (planned)

The requirements in [Section 20](../PROJECT_REQUIREMENTS.md#20-additional-synthetic-aviation-instrumentation-and-environment)
extend the existing modules. Phase 4 implements generic transport serialization,
catalog semantics, capability negotiation and static revision-zero contracts; future
channel fixtures verify extensibility. Environmental/attitude production models,
dynamic configuration commands/events and instruments in this section remain planned,
not implemented or numerically verified. See the [phase allocation](ROADMAP.md#aviation-extension-allocation-planned)
and [current wire contract](COMMUNICATION_PROTOCOL.md).

### State and module ownership

- Scenario management owns a synthetic physical state (actual altitude and
  air-relative velocity/orientation), an environmental configuration (pressure
  reference or prescribed local static pressure, temperature, humidity, mean wind,
  gust schedule/seed), and a separate instrument configuration (selected altimeter
  setting). One simulation clock drives them. Profile defaults are copied into
  versioned session configuration; acknowledged manual changes form timed events.
- Sensor simulation composes existing sensor and noise/fault abstractions with
  those states. Reuse `ISimulatedSensor`, `SyntheticSensor`, channel metadata and
  deterministic scheduling; extend types/validation when their phase needs it.
  No second acquisition loop or replacement sensor family is planned. Physical
  reference channels and noisy measurements have distinct provenance and IDs.
- C++ mathematical processing computes atmospheric state, ideal air data, rotations,
  wind projections, and derived altitudes from consistent timestamped inputs. Use
  Eigen for vector/matrix operations and reusable pure functions for atmosphere.
  Physical truth can supply reference results while instrument-derived channels use
  the documented measurement inputs; faults must not mutate physical truth.
- Acquisition retains its current lifecycle, validation, bounded buffers, sequence
  semantics, and regression tests. Related derived channels carry input times and a
  state/configuration revision. Do not combine mixed revisions or silently use stale
  samples; Phase 7 defines bounded alignment/age limits and dependency quality rules.
- Python sends asynchronous commands and renders backend results. Phase 10 owns
  the functional gauges; Phase 11 NumPy analysis independently checks recorded
  calculations. Frontend unit conversion is presentation only.

Scenario configuration declares either an atmosphere-derived mode (compute pressure
and ISA temperature at physical altitude from a reference atmosphere, with explicit
temperature deviation) or a prescribed-local-conditions mode (use configured local
pressure and temperature directly). Humidity is independently configured in either
mode. Prescribed conditions need not agree with actual altitude; label this as a
synthetic discrepancy. Changing altimeter setting affects neither mode's environment.
Configured targets, measured values, and derived results remain distinguishable.

### Phase 4 extensible communication contract

Retain the proposed envelope, framing limits, sequence/time semantics, nullable
invalid payloads, and correlated acknowledgment/error handling. Phase 4 must define
and test the following design contracts before future producers/controls exist:

- A versioned channel catalog with stable semantic IDs, value shape (scalar/vector/
  status), canonical unit, coordinate frame and reference datum, angle convention,
  source/derived/reference role, dependency IDs and model/version metadata. Candidate
  semantics include pitch, roll/bank, yaw, true heading, physical vertical speed,
  true track, mean/instantaneous wind, gusts, OAT, local static pressure, relative
  humidity, IAS/TAS/groundspeed, wind components, four altitude types, applied
  altimeter setting, turn rate and synthetic slip/skid. Roll/bank uses one channel.
- Preserve typed scalar/vector/status samples, original validity, injected-fault
  provenance and validation findings rather than flattening them into one number or
  generic error. Catalog and batch schemas associate measurements with configuration
  revisions and source simulation times; distinguish missing, stale, unsupported,
  and invalid values. Angle values are radians on the wire; RH is a fraction.
- Distinct payload fields/semantics for local static pressure, atmospheric reference
  pressure, and selected setting (all canonical Pa); conversion controls also carry
  entered unit/resolution so exact inHg steps survive round trips. Configuration
  snapshots and change events carry revision and effective `sim_time_ns`.
- Versioned command payloads for future attitude/environment targets, ISA preset,
  and altimeter setting. Validate finite values, unit/range, session state and
  revision; acknowledgments return the applied value/revision/effective time.
  Rejected commands leave state unchanged. Capability negotiation declares supported
  channel and command sets; reject unsupported commands explicitly. An extensible
  catalog does not imply that existing strict profile parsers accept unknown fields.
- Document compatible additive catalog evolution and rejection of unsupported major
  schemas. Clients skip unknown optional channels safely, and mark absent required
  capabilities unavailable; unknown required fields/types are errors. Compatibility
  tests use synthetic future-channel fixtures without adding their source models.

Phase 4 implements only transport/schema/capability handling. Profile configuration
arrives in Phase 6 and runtime producers, calculations and commands in Phase 7.
Phase 5 may show only supported data; it must not invent future instrument readings.

### Recording and replay extension

Phase 8 migrations store the catalog, model/constants version, immutable physical/
environment/instrument configuration, seed, dependency quality, and configuration
events alongside measurements. Store the applied setting at each revision, not
only a session's final setting. Preserve sample/revision association and order
events deterministically at a shared timestamp. Exports retain units and provenance.
Phase 9 schedules the same state changes in reproducible automatic scenarios.
Phase 12 renders recorded values and applied settings, including invalid states;
seeking restores the applicable revision without generating random data or applying
current live settings. Phase 14 reports distinguish all four altitude quantities
and disclose the selected model and simplifying assumptions.

### Aviation mathematical design

These formulas are a proposed bounded educational model for Phase 7 production
calculations and Phase 11 independent NumPy verification. Phase 13 collects their
executed evidence. Choose and document tested numeric ranges/tolerances during
implementation; the formulas here are not evidence of correctness in executable code.

**Frames and attitude.** Use a right-handed local North-East-Down (NED) frame and
body forward-right-down axes for these channels. Existing generic educational XYZ
channels retain their own frame labels and require an explicit mapping before reuse.
Roll `phi` is positive right-bank, pitch `theta` positive nose-up, yaw `psi` positive
clockwise from true north. Body-to-NED rotation is
`R = Rz(psi) Ry(theta) Rx(phi)`, where each matrix is the standard right-handed active
axis rotation. Require `R^T R = I` and `det(R) = +1` within tolerance. In this simplified
shared reference, heading equals wrapped yaw; retain separate semantics to permit
future sensor offsets. Heading/track/wind direction wrap to [0, 2*pi); display degrees.
Euler attitude is singular at pitch +/-90 degrees: reject unsupported input ranges
or explicitly flag ambiguity; do not claim globally valid Euler extraction.
Vertical speed is `dh_actual/dt`, positive upward, with documented discrete derivative
and endpoint behavior. A pressure-setting jump must not create a physical climb.

**Wind and air data.** All velocities below use m/s internally. For wind speed `W`
and meteorological from-direction `d`, horizontal wind toward components are
`w_N = -W cos(d)`, `w_E = -W sin(d)`. Gusts are seeded/time-indexed perturbations
in this vector space; reported instantaneous direction/speed derive from the resulting
vector (direction undefined for calm wind). For heading `H`, forward horizontal
unit vector `f = (cos(H), sin(H))`, right vector `r = (-sin(H), cos(H))`:
`headwind = -w dot f`, `tailwind = w dot f`, `crosswind_right = w dot r`.
Compute `v_ground_NED = R v_air_body + w_NED`, with zero vertical wind in the initial
model. `TAS = ||v_air_body||`, horizontal `GS = hypot(v_ground_N, v_ground_E)`,
`track = wrap(atan2(v_ground_E, v_ground_N))`. Track is null/flagged below a chosen
documented GS threshold. The configured air-relative body vector defines air motion;
do not equate pitch to flight-path angle unless an explicit zero-angle-of-attack/
zero-sideslip scenario sets `v_air_body = (TAS, 0, 0)`. Otherwise attitude and scripted
physical altitude need not describe consistent dynamics; flag/document that limitation.

For an ideal, low-speed incompressible pitot/static instrument,
`q = 0.5 rho TAS^2` and `IAS = sqrt(2 q / rho0) = TAS sqrt(rho/rho0)`;
inverse `TAS = IAS sqrt(rho0/rho)` is allowed when IAS is the configured source.
Choose one source per scenario, never solve a circular dependency. This equates IAS
to equivalent airspeed by assuming zero instrument/position error and negligible
compressibility. It excludes calibrated-air-speed corrections and high-Mach use.

**Atmosphere and altitudes.** Initial scope is the ISA tropospheric lapse model,
geopotential altitude `0 <= h <= 11000 m`, constant gravity and dry-air gas constants:
`T0 = 288.15 K`, `p0 = 101325 Pa`, `L = 0.0065 K/m`,
`g0 = 9.80665 m/s^2`, `Rd = 287.05287 J/(kg K)`, `Rv = 461.5 J/(kg K)`.
Treat scenario altitude as geopotential altitude above the synthetic MSL datum;
ignore geometric/geopotential differences within this model. Let `n = g0/(Rd L)`.
ISA uses `T_ISA(h) = T0 - L h`, `p_ISA(h) = p0 (1 - L h/T0)^n`,
`rho_ISA(h) = (p0/(Rd T0)) (1 - L h/T0)^(n-1)`.
In atmosphere-derived mode replace `p0` by the configured sea-level reference
pressure to compute local pressure; configured temperature deviation affects local
density but does not silently change this simplified pressure-height law. This is
not a full nonstandard hydrostatic atmosphere solver. Prescribed mode uses local
pressure/temperature directly. ISA preset chooses zero deviation, RH and wind.

Define `A(p, p_ref) = (T0/L) [1 - (p/p_ref)^(1/n)]` for positive pressures.
`h_indicated = A(p_static, p_setting)`; `h_pressure = A(p_static, p0)`.
`h_actual` remains scenario-owned. Raising `p_setting` at fixed `p_static` raises
indicated altitude only. This is a simplified QNH-style instrument model; no QFE,
terrain, airport elevation, magnetic variation or operational altimetry correction
is implied. Reject/flag results outside supported model ranges; never silently clamp
them. A setting is not a measurement of the local atmosphere.

For moist-air density let `u` be RH in [0,1], `Tc = T - 273.15`, and
`e_sat = 611.2 exp(17.67 Tc/(Tc + 243.5)) Pa` (Magnus liquid-water approximation,
initial supported OAT range 0 to 50 degrees C). Then `e = u e_sat` and
`rho = (p_static-e)/(Rd T) + e/(Rv T)`. Require finite inputs, `T > 0`,
`p_static > 0`, `0 <= e < p_static`, and the documented temperature range; reject
unsupported moist-air/ice regimes. Dry ISA checks (`u=0`) use the dry gas law directly
over the tropospheric range, including temperatures below zero. The ISA preset's
dry humidity is explicit. With `rho0 = p0/(Rd T0)`, define density altitude by
`h_density = (T0/L) [1 - (rho/rho0)^(1/(n-1))]`, the inverse dry ISA density law.
Humidity changes local density, not the ISA reference. Negative or above-troposphere
derived altitudes are unavailable in this initial bounded model and require a later
documented extension rather than extrapolation. Physical truth can remain displayed.

**Pressure controls and numerical checks.** `1 inHg = 3386.389 Pa`,
`1 hPa = 100 Pa`, `1 kt = 1852/3600 m/s`, `1 ft = 0.3048 m`,
`1 ft/min = 0.3048/60 m/s`. Store inHg steps as integer hundredths and convert at
the boundary; avoid adding 0.01 repeatedly in binary floating point. hPa entry uses
0.1 hPa resolution, retaining the canonical applied Pa value rather than repeatedly
rounding on unit toggles. A subsequent inHg step snaps once to the nearest hundredth
then applies +/-1 step; use round-half-up for positive settings. Profile validation
defines the accepted setting range, and boundary steps are explicitly rejected.
Display conversions never overwrite canonical state. `29.92 * 3386.389` is
approximately 101320.8 Pa, so use exact `p0` for pressure altitude even when the
standard setting display rounds to 29.92. Test all three requested settings,
bidirectional stepping/unit toggles, monotonicity and ALT-02 invariants, wind signs,
angle wraps, inverse ISA formulas, invalid states and recorded revision replay.

Turn-coordinator presentation uses a documented synthetic heading-turn-rate channel
and separate slip/skid indication; compute rate from unwrapped heading over simulation
time or provide an explicitly configured rate. Do not estimate coordination from
bank alone. All formulas exclude real sensor certification, navigation, aerodynamic
force integration, and operational atmospheric prediction.

## Repository structure

```text
AeroTest/
  AGENTS.md, PROJECT_REQUIREMENTS.md, PROGRESS.md
  README.md, CMakeLists.txt, CMakePresets.json, pyproject.toml, .gitignore
  .vscode/                  build, test, and startup tasks; venv selection
  cmake/                    pinned C++ dependency configuration
  backend/
    include/aerotest/        public backend headers
    src/                    startup, sensors, profiles, acquisition, basic math and CLI
    tests/                  GoogleTest initialization and synthetic acquisition tests
  config/profiles/          versioned synthetic aircraft profile fixtures
  frontend/
    aerotest/               Python package, entry point, GUI application module
    tests/                  Pytest startup and dependency checks
  requirements/             Windows CPython 3.14 dependency lock
  docs/                     architecture, roadmap, dependencies, verification
  build/                    ignored CMake output and downloaded dependencies
  .venv/                    ignored project-local Python environment
```

As later phases need them, add backend modules under `include/aerotest/` and `src/`
for configuration, scenario, sensors, acquisition, math, validation, and transport;
add Python packages for UI, transport, storage, analysis, replay, validation, reports,
and configuration. Add `config/`, `schemas/`, `data/fixtures/`, `tests/integration/`,
and database migrations when their implementations begin. Do not create empty
feature classes, fake controls, or speculative duplicate services in Phase 1.

## Failure handling and quality

Keep errors structured with component, UTC timestamp, severity, session/request ID,
and actionable detail; logging must not block acquisition or the GUI. Limit incoming
message lengths, queues, chart buffers, and query batches. Validate profile/scenario
schemas, sampling rates, finite values, units, ranges, timestamp order, and sequence
continuity. Show disconnected/stale state instead of invented readings. Injected
faults, detected anomalies, and acceptance criteria remain separate concepts.

Every phase requires executable evidence and a progress update. No phase is certified
by source inspection alone. Hardware acquisition, operational flight use, 3D graphics,
high-fidelity aerodynamics, and external network services are outside this design.
