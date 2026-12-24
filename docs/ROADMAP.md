# Development roadmap

Phases 1 through 3 are implemented; Phase 4 communication is the next development task. Phase numbers below establish the development order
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
| 6. Aircraft and sensor management | Profile CRUD/import/export, category-driven channels, sensor settings/status and validation limits, unit display conversions | Multiple generic aircraft fixtures change UI channels; profile validation and round trips; no single-aircraft assumptions | 3, 7 |
| 7. Manual scenario control and faults | Start/pause/resume/stop/reset, phases, altitude/vertical speed/airspeed/engine/attitude targets, noise and fault scheduling | Deterministic phase transitions including climb target to cruise, stopped simulated clock on pause, all nine fault types distinguished from findings | 4, 7, 9 |
| 8. Recording and session browser | SQLite migrations/repositories/writer, sessions/samples/events/notes, recording controls, CSV/JSON exports and filtering | Transaction rollback/interruption recovery, idempotency, database counts versus sequences, indexes, GUI responsiveness under writes | 11 |
| 9. Automatic scenarios | Scenario CRUD, sequenced phases, eight example scenarios, expected results, recording preferences, 0.5x/1x/2x/5x/10x | Fixed-seed executions, event ordering, pause/terminate, identical simulated values at all speeds, automatic completion summary | 5 |
| 10. Engineering dashboard completion | All applicable gauges, 2D horizon/heading, chart selection/zoom/pan/cursors/windows, warnings/health/statistics, navigation/settings | Real backend data in every instrument, dynamic profiles, resize and load checks, clear stale/recording states; functional controls only | 6, 15 |
| 11. Offline and mathematical analysis | NumPy/Pandas datasets/statistics, Eigen covariance/projection/calibration/residual services, matrix/vector displays and before/after comparison | Known references, dimensional checks, rank-deficient input, invalid/missing rows, absolute/relative numeric tolerances and independent validation | 8, 17 |
| 12. Recorded flight replay | Session selection, timeline/events/notes, pause/speed/seek, channel comparison, interval exports | Original samples reproduced exactly, boundary seeking, warning jumps, all speeds; replay never calls random generators | 12 |
| 13. Verification and validation workstation | Requirement registry/procedures/results, traceability, coverage and failures, cross-process/database integration suite | Sampling, timestamps, missing/invalid data, math/calibration, communication, recording, transitions, faults, replay and disconnect requirements executed | 13 |
| 14. Engineering reports and release hardening | HTML/PDF/CSV/JSON outputs, graphs/statistics/events/V&V/notes/limitations, screenshots, error handling, documentation | Export content against fixture sessions, PDF visual checks, complete traceability, clean setup/build on supported Windows target and final regression | 14, 18 |

The 2026-12-22 DAQ request supersedes the former combined Phase 3 communication/dashboard scope. Phase 2 remains the reusable foundation; DAQ is Phase 3, communication is Phase 4 and the first dashboard is Phase 5. Later phases shift by two. No communication or dashboard implementation is included in Phase 3.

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
