# AeroTest

A Windows desktop workstation for **synthetic** flight-test instrumentation and
offline engineering analysis, using a C++20 backend and Python GUI. The complete
product requirements are in [PROJECT_REQUIREMENTS.md](PROJECT_REQUIREMENTS.md).

Current scope: Phases 1 through 6.1, including Phase 5.1 refinement. The C++ backend supports configurable, seeded synthetic
sensors, JSON aircraft profiles, deterministic sampling, bounded acquisition and
basic Eigen vector/matrix operations. Phase 3 adds start/pause/resume/stop, optional
steady-clock pacing, validation findings, bounded overflow policies, batch consumption
and acquisition statistics by extending the existing DAQ classes. Phase 4 adds a
loopback TCP server, versioned bounded JSON telemetry, lifecycle commands and a
widget-independent asynchronous Qt client with a headless end-to-end demonstration.
Phase 5 adds the live PySide6 desktop: metadata-driven measurement cards, sensor
monitoring, bounded PyQtGraph histories, confirmed acquisition controls, statistics
and events. Phase 5.1 adds centralized SI/aviation display units and precision,
XYZ/component plots, separate validity/freshness, duration explanations, responsive
scrolling and an owned Windows launcher. Phase 6 adds functional aircraft JSON library
management, nine educational category presets, sensor configuration and independently
prescribed environmental/air-data settings through backend-acknowledged configuration.
Phase 6.1 separates aircraft specifications and engine limits from test/environment
inputs, adds explicit measurement roles and read-only instrumentation, and requires
true heading for backend-derived steady relative wind. Legacy profiles remain
readable; editable drafts migrate to schema 3. See [profile management](docs/PROFILE_MANAGEMENT.md)
for units, migration, formulas and the limits of the static synthetic measurements.
Database, full flight instruments, coordinated environmental models, replay and report generation remain
planned. See [PROGRESS.md](PROGRESS.md) for verification results and remaining work.

## Design and documentation

- [System architecture, diagram, module ownership, protocol and database design](docs/ARCHITECTURE.md)
- [Development roadmap and phase acceptance criteria](docs/ROADMAP.md)
- [Dependency versions, compatibility, and management](docs/DEPENDENCIES.md)
- [Testing procedure and initial requirements traceability](docs/TESTING.md)
- [Sensor architecture, file purposes, profile contract, formulas and limitations](docs/SENSOR_SIMULATION.md)
- [DAQ producer-consumer diagram, classes, concurrency, lifecycle API, counters and testing](docs/DAQ.md)
- [Implemented communication protocol, UML/sequence diagrams, bounds, recovery, commands and demo](docs/COMMUNICATION_PROTOCOL.md)
- [Live dashboard classes, quality semantics, resource bounds, commands and verification](docs/DASHBOARD.md)
- [Aircraft library, profile schema, sensor/environment editing, configuration ownership and units](docs/PROFILE_MANAGEMENT.md)

The architecture uses a C++ acquisition/processing backend, localhost JSON messages,
an asynchronous PySide6 frontend, a Python SQLite recording worker, and independent
NumPy/Pandas offline analysis. Eigen provides backend linear algebra; GoogleTest and
Pytest provide tests. Mathematical formulas, SI units, timestamp conventions, and
planned schema boundaries are documented in the architecture. Phase 2 implements
the synthetic acquisition foundation and basic mathematics; Phase 3 extends DAQ.

## Existing Windows prerequisites

Reuse Visual Studio Community 2022 with its installed x64 MSVC toolset/Windows SDK,
CMake 3.25+ (the installed 3.31.6-msvc6 is sufficient), Git, and CPython 3.14 x64
available via `py`. VS Code's existing C/C++ and Python extensions are sufficient.
**Do not install another C++ compiler.** No global `python` command is required.

Run the commands below in PowerShell at this repository's root. They use Visual
Studio's existing bundled CMake without adding CMake or `cl` to the global PATH.
The VS 2022 x64 CMake generator loads the existing compiler environment. The shared
VS Code tasks use the same existing Community installation under Program Files.

## Python environment and dependencies

For a fresh checkout, create the local environment once (do not recreate an
already configured `.venv`):

```powershell
py -3.14 -m venv .venv
```

Install the hash-locked binary dependencies and the local editable project:

```powershell
& .\.venv\Scripts\python.exe -m pip install --only-binary=:all: --require-hashes -r requirements\windows-py314.lock.txt
& .\.venv\Scripts\python.exe -m pip install --no-deps --no-build-isolation -e .
& .\.venv\Scripts\python.exe -m pip check
```

The lock covers Windows x64 CPython 3.14 and includes runtime, testing, and editable
build tooling. No pip upgrade or extra package manager is needed. PySide6 Essentials
is the official subset providing the `PySide6` QtCore/QtGui/QtWidgets modules used
here; the larger PySide6 meta-package is unnecessary. The installed Qt version,
NumPy, Pandas, and PyQtGraph must be retested after dependency upgrades. Other Python
versions and free-threaded builds have not been certified.

Activation is optional; all commands use the explicit venv interpreter. The commands
do not execute PowerShell script files and work with the current restricted script
execution policy. No machine-wide policy change is needed.

## C++ configure, build, and run

```powershell
$cmake = 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe'
& $cmake --preset windows-msvc
& $cmake --build --preset windows-msvc-debug --parallel
& .\build\windows-msvc\backend\Debug\aerotest_backend.exe
& .\build\windows-msvc\backend\Debug\aerotest_backend.exe --version
& .\build\windows-msvc\backend\Debug\aerotest_backend.exe --simulate config/profiles/generic_demo.json --duration-ms 1000 --queue-capacity 16
```

For a Release build, use `--preset windows-msvc-release` in the build command and
run the `backend\Release` executable. See progress for verified configurations.
In VS Code, the **AeroTest: Build C++ (MSVC Debug)**
task depends on configuration. Task UI execution is unverified because the task API
was unavailable in this session; the underlying commands were executed directly.

To run the C++ checks after building:

```powershell
& 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\ctest.exe' --preset windows-msvc-debug
```

CMake first looks for installed Eigen 3.4+, otherwise downloads hash-verified Eigen
3.4.0 headers, GoogleTest 1.17.0 test sources and nlohmann/json 3.12.0 into the ignored build tree. This is
not a global installation. Internet is needed on the first uncached configure.
For offline setup, pre-copy the exact `eigen-3.4.0.tar.gz` and
`googletest-1.17.0.tar.gz` and `json-3.12.0.tar.xz` archives into `build/downloads`, or set
`-DAEROTEST_DEPENDENCY_CACHE_DIR=...` during configure; hashes are checked either way.
Existing populated build directories need no network for ordinary rebuilds. See
[dependency configuration](cmake/Dependencies.cmake) for URLs and hashes.

Shared VS Code C/C++ settings target the verified MSVC x64 toolset and this preset's
backend/Eigen/JSON/GoogleTest include paths. Run configure before relying on editor
diagnostics on a fresh checkout. Update editor paths when changing the installed
toolset, build directory or dependency source overrides; CMake remains the authority
for compilation. Diagnostic investigation details are in [TESTING.md](docs/TESTING.md).

## Python application startup

After initial setup/build, double-click [Start-AeroTest.cmd](Start-AeroTest.cmd) to
start the existing backend and desktop together. It never rebuilds. It selects the
most recently built Debug/Release executable, port 45454 and a five-minute synthetic
acquisition duration. Click **Start** after readiness. Closing the desktop gracefully
stops only the backend started by this launcher. Port conflicts are reported without
attaching to or terminating another process. Choose a free port or another duration:

```powershell
.\Start-AeroTest.cmd --port 0 --duration-ms 60000
& .\.venv\Scripts\python.exe -m aerotest.launcher --backend build/windows-msvc/backend/Release/aerotest_backend.exe --port 0
```

Missing environment/executable/dependencies and startup errors report setup guidance.
Use the original standalone desktop below for independently started backends.
Close an old backend's original terminal session before rebuilding its locked
executable; the launcher never terminates unrelated processes.

```powershell
& .\.venv\Scripts\python.exe -m aerotest --connect --port 45454
```

Close the window normally to exit. For an automated visible startup check that
creates the window, processes Qt events, and exits automatically:

```powershell
& .\.venv\Scripts\python.exe -m aerotest --smoke-test
& .\.venv\Scripts\python.exe -m aerotest --version
```

The installed console entry point `.\.venv\Scripts\aerotest.exe` is also available.
The default desktop starts disconnected. `--connect` enables automatic connection
to the existing loopback server, never automatic acquisition. Click Start after
the backend confirms readiness. Without a backend, connection failures/retries are
logged and lifecycle controls remain disabled; Disconnect cancels retries.
See [dashboard startup and tests](docs/DASHBOARD.md) for complete instructions.

The dashboard's **SI Engineering Units / Aviation Units** selector updates cards,
tables, tooltips and graph units together. Quantity-specific precision defaults
can be overridden with **Decimals** (0–6); backend samples/history remain at original
precision. Pressure remains raw pressure and airspeed remains unqualified airspeed.
These independent demonstration channels do not form a coupled aircraft model.

For Phase 6, open **Aircraft Management** after connecting. Create or load a profile,
edit Aircraft / Environment / Prescribed instruments, then **Save defaults locally**
and/or **Apply to backend**. Stop acquisition and wait for stream drain before Apply;
Start then uses the acknowledged profile. **Sensor Management** edits scalar, XYZ
and Boolean channels, enabled status, frequency, ranges, noise and warning thresholds.
Use **Update draft** before saving defaults; its Apply button stages and submits the
selected sensor edit. Unapplied edits can be cancelled, and factory defaults restored.
The active aircraft and configuration revision appear on the dashboard. Disabled
channels remain labeled and never show invented values. See the
[management guide](docs/PROFILE_MANAGEMENT.md) for persistence, JSON import/export,
altimeter entry in inHg/hPa and all validation/Phase 7 boundaries.

The sensor CLI emits one local JSON diagnostic record per scheduled measurement
to stdout and acquisition counts to stderr, then exits. Values are explicitly
synthetic. Time starts at zero in integer simulation nanoseconds; runs execute as
fast as possible. Missing/invalid slots have null values and explicit quality/fault
status. Engine speed is rad/s; fuel is a fraction. Profile editing, seeds, intervals,
noise and faults are documented in [SENSOR_SIMULATION.md](docs/SENSOR_SIMULATION.md).

## Local telemetry demonstration (Phase 4)

For the Phase 5 graphical desktop, use the same server command below and run
`python -m aerotest --connect --port 45454` through the explicit project venv instead
of the headless demonstration. Both clients use the same Phase 4 transport; the
server supports one controlling client at a time.

In PowerShell terminal 1, from the repository root:

```powershell
& .\build\windows-msvc\backend\Debug\aerotest_backend.exe --serve config/profiles/generic_demo.json --port 45454 --duration-ms 30000 --queue-capacity 256
```

In terminal 2, from the same root:

```powershell
& .\.venv\Scripts\python.exe -m aerotest.telemetry_demo --port 45454
```

The finite client requests metadata/status, starts real synthetic acquisition,
receives scalar/vector/boolean telemetry, pauses and checks statistics, resumes,
stops, verifies accepted sample count/sequence/time ordering and disconnects. Success
prints `demo_complete` with exit code 0. The server remains available for a new client;
Ctrl+C stops it, or add `--server-ms 15000` for a timed clean shutdown. Only
`127.0.0.1` is supported, with one controlling client. See
[communication documentation](docs/COMMUNICATION_PROTOCOL.md) for all options,
protocol/schema details, concurrency, recovery behavior and limitations.

## Verification

```powershell
& 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\ctest.exe' --preset windows-msvc-debug
& .\.venv\Scripts\python.exe -m pytest
& .\.venv\Scripts\python.exe -m compileall -q frontend
& .\.venv\Scripts\python.exe -m pip check
```

Also build and test Release, and run the Python integration suite against that binary:

```powershell
& $cmake --build --preset windows-msvc-release --parallel
& 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\ctest.exe' --preset windows-msvc-release
$env:AEROTEST_BACKEND = (Resolve-Path .\build\windows-msvc\backend\Release\aerotest_backend.exe).Path
& .\.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:AEROTEST_BACKEND
```

Python communication tests require a built backend. The default is the Debug binary;
`AEROTEST_BACKEND` selects another build. Tests spawn real loopback servers and Qt
clients, compare complete telemetry to the offline CLI, and exercise lifecycle,
timeouts, errors, reconnect, bounded backpressure and graceful shutdown.

Pytest runs its GUI smoke test in a subprocess with Qt's offscreen platform; the
separate `--smoke-test` invocation above uses the normal Windows platform. Neither
check proves future telemetry functionality or visual correctness. More test details
and requirement IDs are in [TESTING.md](docs/TESTING.md).

## Limitations

Synthetic signals are independent constant/linear demonstrations with Gaussian noise
and missing/invalid faults; no aircraft dynamics or operational control is included.
SQLite, scenarios, advanced faults, calibration/analysis, recording and the full
instrument suite remain later phases. The ten planned navigation modules are labeled
with their implementation phases. Concurrency tests do not constitute race-detector
coverage or long-duration performance certification. Exact random transcendental
results across toolchains are not guaranteed. Session duration/sample and queue
limits are documented in the sensor guide. No aircraft-use accuracy is claimed.
Dependencies are pinned to the verified Windows/Python target; updates require
fresh resolution and testing. Qt licensing needs review before redistribution.
Phase 4 is Windows-only, single-client and loopback-only. Reconnect starts ready;
there is no durable delivery, automatic command replay or resumed acquisition.
Fatal error/shutdown messages are best-effort if a connection is already unusable.
