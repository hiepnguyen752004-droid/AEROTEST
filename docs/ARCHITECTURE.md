# AeroTest system architecture

Status: full-system design; Phases 1 through 3 are implemented. Later components remain planned.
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
independent; neither opens a telemetry socket or creates a database yet.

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

Phase 3 extends the existing acquisition coordinator with lifecycle controls, optional pacing, validation and statistics. Its implemented producer-consumer boundary and synchronization are documented in [DAQ.md](DAQ.md). Communication and GUI integration remain future work.

## Runtime lifecycle and threading (planned integration)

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
