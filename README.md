# AeroTest

A Windows desktop workstation for **synthetic** flight-test instrumentation and
offline engineering analysis, using a C++20 backend and Python GUI. The complete
product requirements are in [PROJECT_REQUIREMENTS.md](PROJECT_REQUIREMENTS.md).

Current scope: Phases 1 through 3. The C++ backend supports configurable, seeded synthetic
sensors, JSON aircraft profiles, deterministic sampling, bounded acquisition and
basic Eigen vector/matrix operations. Phase 3 adds start/pause/resume/stop, optional
steady-clock pacing, validation findings, bounded overflow policies, batch consumption
and acquisition statistics by extending the existing DAQ classes. The Python application retains its independent
initialization window. Dashboard, communication, database, replay and report generation
remain planned. See [PROGRESS.md](PROGRESS.md) for actual
verification results and remaining work. No screenshots have been captured yet.

## Design and documentation

- [System architecture, diagram, module ownership, protocol and database design](docs/ARCHITECTURE.md)
- [Development roadmap and phase acceptance criteria](docs/ROADMAP.md)
- [Dependency versions, compatibility, and management](docs/DEPENDENCIES.md)
- [Testing procedure and initial requirements traceability](docs/TESTING.md)
- [Sensor architecture, file purposes, profile contract, formulas and limitations](docs/SENSOR_SIMULATION.md)
- [DAQ producer-consumer diagram, classes, concurrency, lifecycle API, counters and testing](docs/DAQ.md)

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

```powershell
& .\.venv\Scripts\python.exe -m aerotest
```

Close the window normally to exit. For an automated visible startup check that
creates the window, processes Qt events, and exits automatically:

```powershell
& .\.venv\Scripts\python.exe -m aerotest --smoke-test
& .\.venv\Scripts\python.exe -m aerotest --version
```

The installed console entry point `.\.venv\Scripts\aerotest.exe` is also available.
The backend and frontend remain independent processes through Phase 3;
starting one does not establish a connection to the other.

The sensor CLI emits one local JSON diagnostic record per scheduled measurement
to stdout and acquisition counts to stderr, then exits. Values are explicitly
synthetic. Time starts at zero in integer simulation nanoseconds; runs execute as
fast as possible. Missing/invalid slots have null values and explicit quality/fault
status. Engine speed is rad/s; fuel is a fraction. Profile editing, seeds, intervals,
noise and faults are documented in [SENSOR_SIMULATION.md](docs/SENSOR_SIMULATION.md).

## Verification

```powershell
& 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\ctest.exe' --preset windows-msvc-debug
& .\.venv\Scripts\python.exe -m pytest
& .\.venv\Scripts\python.exe -m compileall -q frontend
& .\.venv\Scripts\python.exe -m pip check
```

Pytest runs its GUI smoke test in a subprocess with Qt's offscreen platform; the
separate `--smoke-test` invocation above uses the normal Windows platform. Neither
check proves future telemetry functionality or visual correctness. More test details
and requirement IDs are in [TESTING.md](docs/TESTING.md).

## Limitations

Synthetic signals are independent constant/linear demonstrations with Gaussian noise
and missing/invalid faults; no aircraft dynamics or operational control is included.
IPC, SQLite, scenarios, advanced faults, calibration/analysis, recording and functional
dashboard pages remain later phases. Concurrency tests do not constitute race-detector
coverage or long-duration performance certification. Exact random transcendental
results across toolchains are not guaranteed. Session duration/sample and queue
limits are documented in the sensor guide. No aircraft-use accuracy is claimed.
Dependencies are pinned to the verified Windows/Python target; updates require
fresh resolution and testing. Qt licensing needs review before redistribution.
