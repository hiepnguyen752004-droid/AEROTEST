# Verification procedures and initial traceability

Phase 1 verifies toolchain configuration, dependency availability, argument handling,
and process/GUI startup. It does not verify planned flight-test functionality.
Observed run results belong in [PROGRESS.md](../PROGRESS.md).

## Commands

Run from the repository root using the existing Visual Studio installation:

```powershell
$cmake = 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe'
& $cmake --preset windows-msvc
& $cmake --build --preset windows-msvc-debug --parallel
& 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\ctest.exe' --preset windows-msvc-debug
& .\.venv\Scripts\python.exe -m pytest
& .\.venv\Scripts\python.exe -m compileall -q frontend
& .\.venv\Scripts\python.exe -m pip check
& .\build\windows-msvc\backend\Debug\aerotest_backend.exe
& .\.venv\Scripts\python.exe -m aerotest --smoke-test
```

The CMake generator checks the actual MSVC compiler and Windows SDK. The backend
uses `std::span` and a C++20 language-level static assertion, and includes Eigen.
The startup output reports the compiled Eigen version. GoogleTest exercises the
startup library; CTest also launches the executable itself. These checks demonstrate
dependency linkage/configuration, not numerical algorithms.

Pytest checks imports of NumPy, Pandas, PySide6 QtWidgets, PyQtGraph, and standard
library SQLite; installed package metadata; version CLI output; rejection of unknown
CLI arguments; and a subprocess Qt window/event-loop startup. The subprocess uses
`QT_QPA_PLATFORM=offscreen` with a 30-second timeout and must report a visible window
when its 250 ms event-loop timer fires. Normal Windows platform startup is tested
separately with `--smoke-test`; success is not a visual inspection claim.

No new pytest-qt dependency is needed for a process-level initialization test.
Future tests should use deterministic synthetic datasets and actual component
boundaries rather than mocking away the integration being verified.

## Phase 1 requirement mapping

| Internal ID | Requirement / specification source | Check | Expected result |
| --- | --- | --- | --- |
| INIT-01 | Existing MSVC/CMake, C++20 (§2) | Tool inventory, CMake configure, real build; language assertion | Existing MSVC x64 selected; compile and link succeed |
| INIT-02 | Modular backend/Eigen (§2, §16) | BackendStartup.* GoogleTest and CTest backend_cli_* | Startup/version exit 0; unsupported arguments exit 2; no telemetry starts |
| INIT-03 | Python environment/dependencies (§2) | Binary-only resolver, hashed install, pip check, test_required_dependency_imports | Compatible wheels, imports work, no broken package requirements |
| INIT-04 | Python GUI entry point (§15-16, Phase 1 scope) | test_qt_application_starts_and_processes_events and Windows --smoke-test | Actual Qt event loop runs and exits 0 |
| INIT-05 | Packaging and CLI | test_installed_package_version, test_application_version, test_application_rejects_unknown_arguments; compileall | Version agrees, invalid CLI rejected, syntax compiles |
| INIT-06 | Documentation and staged development (§18-19) | Review architecture/roadmap/dependencies/README/progress and Git diff | Commands and limitations documented; no Phase 2 implementation |

## Later requirements coverage (not executed)

| Specification | Planned evidence |
| --- | --- |
| §3 aircraft profiles | Validation, CRUD/import/export round trips, dynamic channel fixtures |
| §4-5 manual/automatic tests | Seeded scenario state transitions, targets, pause/reset, scheduled faults and speed invariance |
| §6-7 instruments/sensors | Actual backend samples, per-channel units/rates, fault and health behavior, UI interactions |
| §8 mathematics | Eigen and independent NumPy golden vectors/matrices, tolerance and rank-deficiency checks |
| §9 acquisition | Sequence/timing/gap detection, queue limits/overflow, thread lifecycle and shutdown |
| §10 communication | Real TCP framing, invalid payloads, oversize frames, disconnect/reconnect, responsive GUI |
| §11 recording | SQLite constraints/transactions, recovery, exact sequence counts, CSV/JSON exports |
| §12 replay | Sample equality, timeline seeking, event jumps, speed and interval exports |
| §13 V&V | Executed requirement IDs, expected/actual results, pass/fail/not-run totals and coverage |
| §14 reports | Fixture-derived contents, statistics/graphs, export round trips and PDF inspection |
| §15-18 quality/documentation | UI resizing/readability, no ineffective controls, logging/errors, units/formulas, screenshots when available |

This is an initial traceability plan, not a completed V&V registry. Split requirements
into atomic acceptance criteria and link individual tests as each phase is implemented.
