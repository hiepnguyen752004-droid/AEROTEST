# AeroTest Development Progress

## Project Status
Phase 1 completed and verified on Windows x64 on 2026-12-17.
Only project initialization is implemented. Phase 2 has not started.

## Current Phase
Phase 1 - Project Initialization (complete)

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
