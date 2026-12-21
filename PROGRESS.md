# AeroTest Development Progress

## Project Status
Phases 1 and 2 are implemented and verified on Windows x64.
Phase 2 work is on `feature/phase-2`, uncommitted for review; no merge performed.

## Current Phase
Phase 2 - Synthetic acquisition foundation (complete).
Phase 3 local communication and first dashboard remains the next authorized task.

## Build task correction (2026-12-21)

- Follow-up for `measurement_math.hpp:2`: Eigen/Core exists in the configured
  dependency tree and the Problems API reports no current header diagnostic.
  A regenerated default active-file task was present again without Eigen include
  paths. Removed it and restored the CMake Debug build as default. Left the header
  and pre-existing source edits unchanged. Debug compilation (including
  `measurement_math.cpp`) and all 34 CTest cases passed; header/tasks diagnostics
  are empty. The task API still returned `No invocation context`; the underlying
  build needed approved access to Windows SDK metadata. The original diagnostic
  text and interactive task UI remain unverified. Use the project build task
  (Ctrl+Shift+B) for this multi-file CMake project.

- Investigated the reported line-1 problem in `measurement_math.cpp`. The Problems
  API reported no current diagnostic; the exact original message was unavailable.
- Found a generated default active-file `cl.exe` task without project include paths,
  Eigen dependency configuration or C++20 flags. Removed that task and restored the
  existing CMake Debug build as the default. Restored the standard project header
  include in `measurement_math.cpp`; CMake already supplies its include directory.
- Verified Debug compilation/linking and all 34 CTest cases, including both
  MeasurementMath tests. Problems API reports no errors in the source or tasks JSON.
- VS Code task API returned `No invocation context`; ran its underlying build command
  directly. Build required approved execution outside the sandbox to read Windows SDK
  metadata. Interactive task UI behavior and the original diagnostic are unverified.

## Phase 2 implementation (2026-12-21)

Reviewed AGENTS, full requirements, progress, architecture, roadmap, existing sources,
build/dependency configuration, editor tasks/settings and Git history before editing.
Confirmed clean `feature/phase-2` at `c8bffdf`. The roadmap includes generic profile
loading and bounded acquisition in addition to the user's sensor focus; this scope
difference was identified before implementation. A development plan was stated before
code changes. Existing Phase 1 startup code and all its tests were retained.

Implemented:
- Typed channel metadata and optional scalar/Eigen-vector/boolean payloads with
  sensor ID, session-relative nanosecond time, canonical units, frame, sequence,
  validity and separate injected-fault provenance.
- A shared sensor interface and composed validated signal/noise/fault settings for
  altitude, airspeed, engine angular speed, temperature, pressure, fuel fraction,
  accelerometer, gyroscope and GPS fix status.
- Per-sensor seeded MT19937 streams, explicit uniform/Box-Muller conversion,
  configurable integer sampling intervals, constant/linear synthetic signals,
  Gaussian noise, probabilistic or forced missing/invalid samples.
- Validated version 1 generic JSON profile loading and a nine-channel example;
  pinned SHA-256-verified nlohmann/json 3.12.0 via existing CMake archive-cache pattern.
- Deterministic event scheduling, stable tie order, global sequence slots, exclusive
  duration endpoint, run limits and overflow-safe interval arithmetic.
- Bounded synchronized queue with blocking backpressure and explicit reject-newest
  API/counters; RAII acquisition worker, close/wakeup/drain, stop/join and error propagation.
- Finite-checked Eigen vector magnitude, dot/cross products and matrix mapping.
- Independent offline `--simulate PROFILE` CLI, bounded options, explicitly synthetic
  local JSON diagnostic output and acquisition statistics; no frontend changes.
- Three new GoogleTest files, one executable simulation smoke test, per-file purpose
  guide, sensor class diagram, formulas/assumptions, profile contract, run instructions
  and SYN-01 through SYN-11 requirement-to-test mapping.

Architectural decisions:
- One configurable concrete sensor avoids nine duplicate class implementations;
  `unique_ptr` owns interface instances; each acquisition worker owns mutable state.
- Eigen is public on the core target because public contracts contain Eigen types;
  JSON is private. Existing C++20/CMake/MSVC setup is reused.
- Offline acquisition runs as fast as possible with lossless backpressure. Simulation
  time and random streams do not depend on wall-clock scheduling or queue capacity.
- Missing/invalid slots remain explicit records; numeric overflow produces observed
  invalidity without claiming it was injected. No NaN payloads are emitted.
- Engine RPM-named channels store rad/s; fuel stores a fraction and GPS a boolean.
  Synthetic XYZ is a documented right-handed educational frame.

Verification actually executed on 2026-12-21:

| Check | Result |
| --- | --- |
| Configure `windows-msvc` | Passed with existing SDK/MSVC and cached hash-verified dependencies |
| Debug compile/link | Passed, including all backend and GoogleTest targets; no compiler warnings reported |
| Debug CTest | 34/34 passed (31 GoogleTests, 3 actual executable tests), including all 5 Phase 1 C++ checks |
| Release compile/link and CTest | Passed; 34/34 tests passed, no compiler warnings reported |
| Actual Debug CLI, 1000 simulated ms, capacity 16 | 84 records, accepted=84, consumed=84, rejected=0, high-watermark=16 |
| Pytest | 9/9 existing Phase 1 tests passed on project venv CPython 3.14.2 |
| Python syntax and dependency consistency | `compileall -q frontend` exit 0; `pip check`: no broken requirements |
| Normal Windows GUI smoke | Exit 0; visible-window timer/event-loop and shutdown logs confirmed |
| Final review | Git diff whitespace check passed; settings JSON parsed; branch/HEAD retained; no commit/merge |
| Editor diagnostics | Initially zero; later two JSON-header IntelliSense include errors resolved by explicit dependency/compiler paths; final Problems API reports zero; original five messages unavailable |

The first sandbox configure could not read installed Windows SDK metadata; initial
Python commands could not access the venv's base interpreter. Approved direct
execution outside the sandbox resolved both. The VS Code task API again returned
`No invocation context`; saved commands were executed directly. The initial archive
download needed approved network access; subsequent configuration used the local cache.

Diagnostics investigation: pre-existing commit `c8bffdf` already corrected the editor
C++20 setting and MSVC language-version assertion and added a fallback version macro.
These explain possible earlier language-mode/editor-only symptoms, but no per-entry
cause is claimed without the five messages. See [TESTING.md](docs/TESTING.md) for the
evidence and limits of this investigation.
The final refresh did expose two new JSON-header IntelliSense errors (include error
and cannot-open-header). CMake already supplied the correct dependency to the real
compiler, but the installed C/C++ extension lacked equivalent editor include paths;
no CMake Tools extension is installed. Shared settings now specify the verified
MSVC x64 compiler, the existing preset's Eigen/JSON/GoogleTest include directories
and test fixture macro. These settings require configuration to populate the build
tree and must follow toolset/build-directory changes. No Python setting changes
from environment-tool side effects were retained.

Known limitations and remaining work:
- Signals are independent linear demonstrations, not aircraft dynamics or control.
  No wall-clock pacing, scenario transitions, runtime profile CRUD, pause/restart,
  advanced fault scheduling, or range/anomaly detection is included.
- Queue/lifecycle tests passed; no race detector, long-duration load benchmark,
  hardware validation, cross-platform or cross-toolchain certification was performed.
  Exact floating-point transcendental results across toolchains are not guaranteed.
- Profiles are limited to 256 sensors, 1 MiB and depth 16; sessions to 24 simulated
  hours/10 million slots; queues to 1 million slots. Lifecycle calls have one owner;
  `finish()` requires the active queue to have been drained by a consumer.
- IPC schemas/server/client, dashboard integration, persistence, advanced analysis,
  replay and reporting remain later phases; local JSON output is not an IPC contract.
- Exact attribution of the five reported Problems entries remains unresolved because
  the API exposes none. No diagnostic fixes are claimed solely from source inspection.

Next: review this uncommitted implementation, then implement Phase 3 only when
authorized. Detailed file inventory, mathematics and commands:
[SENSOR_SIMULATION.md](docs/SENSOR_SIMULATION.md).

## Historical Phase 1 record

The sections below retain the Phase 1 completion record as of 2026-12-17. Statements
about unimplemented features and uncommitted work describe that historical state;
the current Phase 2 status and evidence are above.

## Completed Features
- Read the complete AGENTS.md, PROJECT_REQUIREMENTS.md, and original progress before
  implementing application code; inspected existing files and Git first.
- Confirmed a clean `master` branch at `468fd3d` before modifications; retained the
  branch. Changes remain uncommitted for review.
- Documented the full system architecture, module ownership, runtime/threading
  boundaries, synthetic data conventions, proposed message/database contracts,
  mathematical formulas/units/assumptions, folder structure, complete dependency
  plan, twelve-phase roadmap, and initial requirements/test traceability.
- Verified existing Visual Studio Community 2022 17.14.16, x64 MSVC 19.44.35217
  (toolset directory 14.44.35207), CMake/CTest 3.31.6-msvc6, Git
  2.56.0.windows.4, and installed VS Code C/C++ and Python tooling.
- Configured C++20, the Visual Studio 2022 x64 generator, Debug/Release presets,
  modular backend startup library/CLI, Eigen headers, GoogleTest, and CTest.
- Added pinned SHA-256-verified Eigen 3.4.0 and GoogleTest 1.17.0 source acquisition
  with optional local archive cache. No C++ compiler or global package manager was
  installed. CMake/CTest use the existing Visual Studio installation directly.
- Created and selected `.venv` using existing regular x64 CPython 3.14.2; retained
  pip 25.3. The global `python` PATH is not needed.
- Verified Windows CPython 3.14 wheel availability, installed minimal runtime/test
  dependencies into `.venv`, and installed AeroTest 0.1.0 editable. Added source
  manifests and a fully pinned, hash-locked dependency file for review.
- Added a Python package/console entry point and minimal resizable dark PySide6
  initialization window with a real event-loop startup smoke mode. No dashboard
  controls or telemetry values are fabricated.
- Added shared VS Code tasks/interpreter/test settings, `.gitignore`, build/run/setup
  instructions, and automated startup tests.

## Architectural Decisions
- C++ owns future synthetic sensors, scenario timing, acquisition, online Eigen
  processing/validation, and local telemetry serving. Python owns GUI, asynchronous
  client, SQLite recording worker, NumPy/Pandas analysis, recorded replay, and reports.
- Planned IPC: loopback-only TCP with bounded newline-delimited versioned JSON,
  correlated commands, explicit quality/error states, and asynchronous GUI handling.
  IPC is designed, not implemented in Phase 1.
- Planned data contracts use explicit channel IDs, SI units, coordinate frames,
  monotonic simulation nanoseconds, sequence numbers, UTC provenance, immutable
  session configurations, and deterministic seeds. Fault injections and observed
  validation findings are distinct records. SQLite schema remains a design only.
- PySide6-Essentials supplies the required QtCore/QtGui/QtWidgets modules. Avoided
  unused PySide6 Addons/WebEngine/PDF installations. JSON, SQLite, logging, and local
  socket functionality will use standard/system facilities where practical.
- Verified target is Windows x64 regular CPython `>=3.14,<3.15`. Runtime versions:
  NumPy 2.5.5, Pandas 3.1.2, PySide6-Essentials/shiboken6/Qt 6.12.1, PyQtGraph 0.14.0;
  development versions: Pytest 9.2.0 and setuptools 84.2.1. SQLite runtime is 3.50.4.
- Use direct CMake executable commands and process-based VS Code tasks because
  Windows PowerShell script execution is restricted. No execution-policy changes
  or activation scripts are required. Default generator uses existing MSVC v143.

## Test Results
All results below were actually executed on 2026-12-17:

| Check | Result |
| --- | --- |
| Tool inventory | Existing MSVC x64 compiler, VS installation, bundled CMake/CTest, Git, launcher, Python/pip and VS Code extensions confirmed |
| Binary-only dependency dry-run | Required Windows/CPython 3.14-compatible wheels resolved, including NumPy/Pandas cp314 and Qt ABI3 wheels |
| Hash-locked Python installation and editable project | Succeeded inside `.venv`; `pip check`: no broken requirements |
| CMake configure (`windows-msvc`) | Passed; selected MSVC 19.44.35217.0 and Windows SDK 10.0.26100.0 |
| Debug build (`windows-msvc-debug`) | Compiled and linked `aerotest_core`, `aerotest_backend`, GoogleTest, and `aerotest_backend_tests`; C++20 assertion passed |
| CTest (`windows-msvc-debug`) | 5/5 passed, 0 failed: 3 GoogleTest startup/CLI cases and 2 actual backend executable launches |
| Pytest via VS Code test controller | 9/9 passed, 0 failed: 5 dependency imports, package/version, CLI, offscreen Qt event loop, and invalid arguments |
| Python syntax (`compileall -q frontend`) | Passed, exit 0 |
| Normal Windows Qt startup (`python -m aerotest --smoke-test` using explicit venv path) | Passed, exit 0; logged `gui_started`, `gui_smoke_completed window_visible=True`, and `gui_stopped exit_code=0` |
| Runtime version probe | Confirmed Python 3.14.2, Qt 6.12.1, SQLite 3.50.4 and installed dependency versions listed above |
| Final static/configuration checks | VS Code reported no diagnostics; task/settings/preset JSON parsed; Git diff whitespace check passed; venv and build downloads are ignored |

Commands and detailed procedures are in [README.md](README.md) and
[docs/TESTING.md](docs/TESTING.md). The frontend/backend are intentionally independent
startup programs; no communication test is claimed. The GUI smoke checks exercise
startup and event processing, not visual correctness or future instrumentation.

## Known Issues
- `cl`, `cmake`, and `ctest` are not on the ordinary shell PATH. This is handled by
  using the VS generator and full installed CMake/CTest paths; no PATH changes needed.
- Windows restricted PowerShell execution policy blocked an initial helper-script
  attempt. The helper was removed; documentation and tasks now use direct executable
  commands. Policy was left unchanged. The direct configure/build/test succeeded.
- The VS Code create/run task API returned `No invocation context` before starting
  the build. Underlying commands were executed successfully in the terminal instead.
  Saved task definitions are provided, but execution through the VS Code task UI
  has not been verified.
- A compiler inventory call `cl /Bv` without a source printed the expected D8003
  missing-source diagnostic after its version output. Actual compilation subsequently
  passed. CMake's unsuccessful pthread probes are normal Windows detection; Threads
  was found and configuration/tests passed.
- First uncached dependency setup requires internet or exact pre-supplied archives
  and wheels. Ordinary builds with populated dependencies and application startup
  are local; no runtime cloud services are required.
- Release presets are configured but Release compilation/testing has not been run.
  Other operating systems, Python versions, free-threaded builds, prolonged GUI use,
  visual layout inspection, packaging/installer behavior, and engineering algorithms
  are not verified. Qt licensing requires review before redistribution.
- No unresolved initialization compile or Python test errors remain. There is no
  real acquisition, networking, persistence, replay, or engineering reporting yet.

## Next Tasks
- Stop after this verified Phase 1; do not implement Phase 2 in this task.
- When the next phase is authorized, follow [docs/ROADMAP.md](docs/ROADMAP.md):
  begin typed synthetic sensor/channel/profile contracts, a deterministic clock/seed,
  bounded acquisition buffers, basic Eigen processing, and their tests.
- Implement and verify local IPC and a first dashboard only in the subsequent
  communication phase, before advanced features. All remaining specification
  sections are tracked in the roadmap and testing traceability plan.
