# AeroTest

A Windows desktop workstation for **synthetic** flight-test instrumentation and
offline engineering analysis, using a C++20 backend and Python GUI. The complete
product requirements are in [PROJECT_REQUIREMENTS.md](PROJECT_REQUIREMENTS.md).

Current scope: Phase 1 project initialization. The backend prints startup/version
information and exits. The Python application opens a minimal, resizable dark
initialization window. There is no sensor simulation, dashboard, communication,
database, replay, or report generation yet. See [PROGRESS.md](PROGRESS.md) for actual
verification results and remaining work. No screenshots have been captured yet.

## Design and documentation

- [System architecture, diagram, module ownership, protocol and database design](docs/ARCHITECTURE.md)
- [Development roadmap and phase acceptance criteria](docs/ROADMAP.md)
- [Dependency versions, compatibility, and management](docs/DEPENDENCIES.md)
- [Testing procedure and initial requirements traceability](docs/TESTING.md)

The architecture uses a C++ acquisition/processing backend, localhost JSON messages,
an asynchronous PySide6 frontend, a Python SQLite recording worker, and independent
NumPy/Pandas offline analysis. Eigen provides backend linear algebra; GoogleTest and
Pytest provide tests. Mathematical formulas, SI units, timestamp conventions, and
planned schema boundaries are documented in the architecture, not implemented as
engineering functionality in Phase 1.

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
```

For a Release build, use `--preset windows-msvc-release` in the build command and
run the `backend\Release` executable. Release configuration is provided but has not
been compiled or tested in Phase 1. In VS Code, the **AeroTest: Build C++ (MSVC Debug)**
task depends on configuration. Task UI execution is unverified because the task API
was unavailable in this session; the underlying commands were executed directly.

To run the C++ checks after building:

```powershell
& 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\ctest.exe' --preset windows-msvc-debug
```

CMake first looks for installed Eigen 3.4+, otherwise downloads hash-verified Eigen
3.4.0 headers and GoogleTest 1.17.0 test sources into the ignored build tree. This is
not a global installation. Internet is needed on the first uncached configure.
For offline setup, pre-copy the exact `eigen-3.4.0.tar.gz` and
`googletest-1.17.0.tar.gz` archives into `build/downloads`, or set
`-DAEROTEST_DEPENDENCY_CACHE_DIR=...` during configure; hashes are checked either way.
Existing populated build directories need no network for ordinary rebuilds. See
[dependency configuration](cmake/Dependencies.cmake) for URLs and hashes.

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
The backend and frontend are independent initialization processes in Phase 1;
starting one does not establish a connection to the other.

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

Only initialization is implemented. All operational features in the full specification
remain planned. No mathematical processing, IPC, SQLite schema, sensors, recording,
or production navigation pages are implemented or verified. The startup checks do
not certify instrument accuracy, performance, prolonged execution, or aircraft use.
Dependencies are pinned to the verified Windows/Python target; updates require
fresh resolution and testing. Qt licensing needs review before redistribution.
