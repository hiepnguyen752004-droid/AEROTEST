# Development roadmap

Phases 1 through 6.1 (including 5.1) are implemented; Phase 7 coordinated scenario control is next. Phase numbers below establish the development order
for the complete [specification](../PROJECT_REQUIREMENTS.md); later phases require
a subsequent implementation task. Finish, test, document, and update
[progress](../PROGRESS.md) before moving to the next phase.

| Phase | Deliverables | Acceptance evidence and dependencies | Specification sections |
| --- | --- | --- | --- |
| 1. Project initialization | Tool inventory, architecture, folder layout, C++20/MSVC/CMake setup, Eigen and test dependencies, Python 3.14 venv and wheel compatibility, pinned dependencies, startup entry points, build/run docs, ignore rules | Actual CMake configure/build, CTest, Python import/syntax checks, Pytest, Qt startup/event-loop smoke; no telemetry or IPC | 2, 16-19 |
| 2. Synthetic acquisition foundation | Typed samples/channel metadata, configurable sensors, deterministic seed and simulation clock, generic aircraft profile loading, bounded thread-safe acquisition, basic Eigen operations | Golden samples, seed reproducibility, units, sample timing/sequence, queue overflow, race/shutdown checks; backend CLI synthetic run | 3, 7-9, 17 |
| 3. Data acquisition system | Extend Phase 2 sensors/scheduler/queue with lifecycle, optional pacing, overflow policies, validation, batch consumption and statistics | Mixed-rate sampling, pause/resume/full-buffer shutdown, concurrent queue use, missing/invalid/replayed data and regressions | 9, 17 |
| 4. Local communication | Versioned JSON schemas, loopback TCP, async Python client, command acknowledgments | Framing/invalid/oversized message tests, disconnect/reconnect, command errors; end-to-end C++ to Python samples | 10 |
| 5. First dashboard | Minimal responsive dashboard with real backend data | End-to-end samples, disconnected/stale state, responsive GUI | 6, 15 |
| 5.1. Dashboard refinement | Centralized SI/aviation display, precision, XYZ/component graphs, responsive scrolling, lifecycle/duration explanations, owned Windows launcher; preserve physics | Conversion/format/unit consistency, resize/quality/lifecycle/launcher tests, C++/Python regressions and native rendered inspection; see progress | 6, 15, 17-18 |
| 6. Aircraft, sensor and environmental management | Profile JSON CRUD/import/export, nine educational categories, static prescribed air-data/environment values, sensor enable/configuration/ranges/thresholds, backend ACK/revision and shared display units | Version 1 compatibility, version 2 validation/round trips, transactional idle configuration, actual telemetry and dynamic pages; see progress and profile management guide | 3, 7, 20 |
| 6.1. Configuration/instrumentation correction | Schema 3 separates aircraft/engine specifications, test conditions and environment; backend read-only output metadata, heading-required steady wind projection and five-section management UI | Schemas 1/2 compatibility, schema 3 validation/persistence, missing heading/cardinal wind, immutable outputs, units and dashboard synchronization | 3, 6, 16, 20 |
| 7. Manual scenario control and faults | Start/pause/resume/stop/reset, phases, altitude/vertical speed/airspeed/engine/attitude targets, noise and fault scheduling | Deterministic phase transitions including climb target to cruise, stopped simulated clock on pause, all nine fault types distinguished from findings | 4, 7, 9 |
| 8. Recording and session browser | SQLite migrations/repositories/writer, sessions/samples/events/notes, recording controls, CSV/JSON exports and filtering | Transaction rollback/interruption recovery, idempotency, database counts versus sequences, indexes, GUI responsiveness under writes | 11 |
| 9. Automatic scenarios | Scenario CRUD, sequenced phases, eight example scenarios, expected results, recording preferences, 0.5x/1x/2x/5x/10x | Fixed-seed executions, event ordering, pause/terminate, identical simulated values at all speeds, automatic completion summary | 5 |
| 10. Engineering dashboard completion | All applicable gauges, 2D horizon/heading, chart selection/zoom/pan/cursors/windows, warnings/health/statistics, navigation/settings | Real backend data in every instrument, dynamic profiles, resize and load checks, clear stale/recording states; functional controls only | 6, 15 |
| 11. Offline and mathematical analysis | NumPy/Pandas datasets/statistics, Eigen covariance/projection/calibration/residual services, matrix/vector displays and before/after comparison | Known references, dimensional checks, rank-deficient input, invalid/missing rows, absolute/relative numeric tolerances and independent validation | 8, 17 |
| 12. Recorded flight replay | Session selection, timeline/events/notes, pause/speed/seek, channel comparison, interval exports | Original samples reproduced exactly, boundary seeking, warning jumps, all speeds; replay never calls random generators | 12 |
| 13. Verification and validation workstation | Requirement registry/procedures/results, traceability, coverage and failures, cross-process/database integration suite | Sampling, timestamps, missing/invalid data, math/calibration, communication, recording, transitions, faults, replay and disconnect requirements executed | 13 |
| 14. Engineering reports and release hardening | HTML/PDF/CSV/JSON outputs, graphs/statistics/events/V&V/notes/limitations, screenshots, error handling, documentation | Export content against fixture sessions, PDF visual checks, complete traceability, clean setup/build on supported Windows target and final regression | 14, 18 |

The 2026-12-22 DAQ request supersedes the former combined Phase 3 communication/dashboard scope. Phase 2 remains the reusable foundation; DAQ is Phase 3, communication is Phase 4 and the first dashboard is Phase 5. Later phases shift by two. No communication or dashboard implementation is included in Phase 3.

## Aviation extension allocation (planned)

Added 2026-12-24 for [requirements Section 20](../PROJECT_REQUIREMENTS.md#20-additional-synthetic-aviation-instrumentation-and-environment).
No phase is restarted, renumbered, or marked complete by this documentation change.
Phases 1-3 remain the implemented foundation. Phase 4 transport/schema capacity is now
implemented and verified; Phase 5 now provides the live dashboard, and Phase 6 is next. Implement only one authorized phase at a
time. The allocations below extend
the deliverables and acceptance evidence in the existing phase table. All proposed
test references below are planning identifiers, not existing or executed tests.

| Requirement | Existing phases and implementation responsibilities | Planned acceptance / test reference |
| --- | --- | --- |
| ATT-01: pitch, roll/bank, yaw, heading, vertical speed, ground track; configurable synthetic attitude | 4: channel/frame/schema capacity; 6: profile/sensor configuration; 7: backend synthetic state, targets, rates, noise/faults and derived vertical speed/track; 9: scripted histories; 10: attitude/heading/VSI presentation; 11: independent math checks | Planned ATT-REF: signs, wrapping, yaw/heading reference, roll/bank alias, deterministic histories, physical vertical speed, undefined stationary track, invalid dependency propagation |
| ENV-01: wind direction degrees, speed knots, gusts, OAT, pressure, RH and standard atmosphere | 4: environmental catalog/config contracts; 6: ranges/units/defaults; 7: backend local conditions, ISA preset, wind/gust generation and explicit prescribed/derived modes; 9: timed weather scenarios; 10: environmental readouts; 11: atmosphere/wind reference analysis | Planned ENV-REF: ISA sea-level constants, dry lapse profile, humidity bounds/unsupported regimes, deterministic gusts, meteorological from-direction and knots conversion; local pressure distinct from setting |
| ALT-01: interactive setting in inHg/hPa, 0.01 inHg steps, 29.92/29.95/30.05 | 4: distinct setting command/state/revision contract; 6: default/range/unit configuration; 7: backend acknowledged setting changes and exact step handling; 10: interactive 2D altimeter/control; 11: conversion reference checks | Planned ALT-STEPS: exact hundredth steps and bounds, hPa entry, unit-toggle round trips, async acknowledgment/error/stale behavior; no cumulative decimal drift |
| ALT-02: indicated, pressure, density and actual altitudes; immutable physical altitude on setting changes | 7: C++ atmosphere/altitude service and state separation; 8: persist applied settings and all altitude types; 10: four labeled altitude displays; 11: independent NumPy validation; 12: seek restores recorded setting and altitudes | Planned ALT-INVARIANTS: fixed actual altitude/pressure/temperature/RH while 29.92 -> 29.95 -> 30.05 raises indicated altitude only; pressure/density altitude and physical VSI unchanged; exact ISA reference separate from rounded 29.92 |
| AIR-01: IAS, TAS, groundspeed, head/tail/crosswind and track | 4: typed/unit/frame contracts; 6: input-source/range configuration; 7: Eigen ground-velocity addition/projections and density airspeed correction; 9: repeatable wind scenarios; 10: airspeed/wind/track presentation; 11: NumPy vector/air-data checks | Planned AIR-REF: calm/cardinal/head/tail/cross winds, heading versus track, horizontal GS versus 3D TAS, source-mode consistency, low-speed assumptions, near-zero track invalidity |
| MATH-AVI-01: linear algebra, trigonometry, atmosphere, formulas/assumptions | 7: shared C++20/Eigen production calculations with component tests and formula documentation before use; 11: NumPy independent offline checks and analysis displays; 13: V&V registry and coverage; 14: model limitations in reports | Planned AVI-MATH: rotation invariants, known vectors, dimensional/round-trip ISA checks, singular/domain limits, missing/nonfinite inputs and documented absolute/relative tolerances |
| INST-01: horizon, heading, adjustable altimeter, airspeed, VSI, turn coordinator and engine instruments | 5: minimal live dashboard using supported channels only; 6: profile-driven ranges/channel availability; 7: backend turn-rate/slip-skid and other instrument inputs; 10: all listed functional 2D instruments, including existing engine channels | Planned INST-UI: actual backend data, usable controls, correct units/ranges/signs, heading wrap in turn-rate display, independent slip/skid, resize/load, disconnected/stale/missing states |
| TEL-AVI-01: future attitude/environment telemetry within Phase 4 | 4: versioned extensible catalog and sample/config/command schemas, units/frames/quality/provenance/revisions, capability negotiation; 7: enable later producer/control capabilities without a parallel protocol | Planned AVI-SCHEMA: synthetic future-channel fixture round trips, scalar/vector/status and null quality, unknown optional channels, absent/unsupported capabilities, major-version rejection, unsupported commands, size bounds; no future feature implementation required in Phase 4 |
| DATA-AVI-01: recording, replay, analysis, validation and reports | 8: schema/migrations/catalog, state snapshots and timed configuration changes; 9: automatic scenarios share the same backend semantics; 11: offline analysis; 12: exact recorded state replay; 13: requirement-linked executed evidence; 14: reports/exports with model provenance and limitations | Planned AVI-DATA: revision/sample consistency, same-time event ordering, deterministic scenarios at all playback speeds, setting-aware seek, no random regeneration, export/report distinction among altitude types |

### Dependencies and phase completion rules for this extension

- Phase 4 reserves and validates compatible contracts; it does not implement weather,
  attitude, air-data mathematics or instrument controls. Keep existing strict profile
  validation until a versioned extension is implemented in Phase 6. Test contracts
  with synthetic fixtures, not unsupported production sensor declarations.
- Phase 6 introduces profile/sensor configuration and validation only; runtime
  control and derived aviation calculations belong to Phase 7. Retain existing
  `Simulation`, sensor interfaces, acquisition/validation/buffering and regression
  tests; compose the new state and math services into that flow.
- Phase 7 implements and unit-tests required production math before its telemetry
  is consumed by later phases. Do not defer numerical correctness to Phase 11 or
  Phase 13. Phase 11 adds independent NumPy evidence; Phase 13 consolidates coverage.
- Phase 8 records configuration revisions/settings as well as values so Phase 12
  can reproduce instruments exactly. Phase 9 reuses manual control/state semantics
  for deterministic environment/attitude/altimeter scenarios; it adds no second engine.
- Phase 10 completes the interactive instruments. Phase 5 remains a minimal live
  dashboard and must not claim completion of the additional instrument suite.
- Each owning phase adds real test names/results to the existing
  [testing traceability](TESTING.md), compiles/tests affected components, documents
  formula domains and unresolved limitations, and updates [progress](../PROGRESS.md).
  No new feature has been tested by this planning update.

## Phase 5 first dashboard (2026-12-27)

Implemented the authorized Phase 5 desktop scope: reusable PySide6 shell/navigation/
status/workspace, metadata-driven cards/table, bounded selected-channel PyQtGraph
history, lifecycle controls driven by Phase 4 ACK/status, statistics/events, explicit
future-module labels, unavailable-backend handling and graceful desktop disconnect.
One-second polling and 10 Hz rendering remain asynchronous. No backend, protocol,
physical model, persistence or later-page implementation was introduced. Existing
client changes only expose communication counters.

Native C++ builds/regressions, Python/dashboard regressions, actual GUI/backend
integration, resize/high-DPI tests and visual inspection evidence are recorded in
[progress](../PROGRESS.md). Classes, limits and exact launch/test commands are in
[DASHBOARD.md](DASHBOARD.md). Full instruments remain Phase 10; profile/sensor CRUD
remains Phase 6. Do not proceed to the next phase without authorization.

## Phase 4 execution and completion (2026-12-24)

Inspected the completed Phase 1-3 contracts before implementation. Added pure wire
serialization/validation, an RAII Winsock server and bounded queue consumer composed
with existing Acquisition, then a QTcpSocket client and real headless demonstration.
The only DAQ extension is a nonblocking drain API for batching. No measurements or
sensor interfaces were replaced; existing CLI behavior and regression tests remain.

Phase 4 includes generic future channel/catalog metadata, capability negotiation,
unsupported-command rejection and fixed configuration revision zero. Environmental
models, dynamic attitude/pressure controls, recording and full instruments remain
assigned to their existing later phases. No Phase 5 GUI work is included.

Debug/Release builds and CTest, Python regression/integration checks against both
configurations, real two-process telemetry and limitations are recorded in
[progress](../PROGRESS.md). See [protocol](COMMUNICATION_PROTOCOL.md) for class/sequence
diagrams, execution commands, failure/recovery semantics and bounded resource ownership.
Actual requirement-to-test mapping is in [testing](TESTING.md#phase-4-requirement-mapping).

## Phase 3 execution plan (before implementation)

1. Inspect requirements, progress, architecture, roadmap, sensor contracts, queue, CLI and tests; identify the phase mismatch.
2. Extend existing acquisition and queue classes; reuse Simulation and SyntheticSensor without replacement sensor implementations.
3. Add bounded stream validation, lifecycle/pacing, explicit overflow and observable statistics.
4. Compile and run deterministic DAQ tests, concurrency/lifecycle checks and all existing C++/Python regressions.
5. Document classes, concurrency, timing/counter assumptions, run/test instructions and verified limitations; update progress.

## Phase 1 execution plan (written before application code)

1. Inspect Git branch and existing files; read all requirements and current progress.
2. Verify existing Visual Studio MSVC, SDK, bundled CMake/CTest, Git, VS Code
   extensions, Python launcher/interpreter/pip. Reuse them; install no compiler.
3. Resolve all required Python packages using binary-only pip dry-run for Windows
   x64 CPython 3.14. Prefer PySide6 Essentials for the QtCore/QtGui/QtWidgets shell;
   defer Addons/WebEngine/PDF modules until a feature needs them.
4. Pin minimal runtime/test/build dependencies, configure a local venv and editable
   Python package, and record exact resolved versions for repeatable setup.
5. Configure CMake's VS 2022 x64 generator and C++20 requirements. Find an existing
   Eigen package first or fetch a verified pinned archive locally under the build;
   GoogleTest is test-only. No global C++ package manager or compiler install.
6. Add a reusable backend startup module and CLI, and a Python application module
   with a minimal truthful initialization window and automated close option.
7. Add startup checks, CMake presets/tasks, `.gitignore`, and build/run docs using
   direct executable commands compatible with restricted PowerShell script policy.
8. Actually configure, compile, execute CTest, import dependencies, run Pytest,
   compile Python syntax, and start the Qt window/event loop. Record exact outcomes,
   unresolved limitations, and next tasks. Stop at the Phase 1 boundary.

## Cross-phase rules

- Preserve module ownership from the [architecture](ARCHITECTURE.md); reuse services.
- Version JSON and database schemas before persistent interoperability is introduced.
- Each feature needs a requirement ID, acceptance criterion, test reference, and
  explicit implementation status. The initial matrix is in [testing](TESTING.md).
- Use synthetic fixtures only; document formulas, units, coordinate conventions,
  seeds, tolerances, time semantics, and exclusions with each math feature.
- A phase remains incomplete if required checks cannot execute; do not infer success.
