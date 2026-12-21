# Dependencies and Windows environment

This is the full-system dependency plan. Exact Phase 1 installation and test results
are recorded in [progress](../PROGRESS.md). Runtime packages are declared in
[pyproject.toml](../pyproject.toml); the resolved Windows CPython 3.14 lock will live
under [requirements](../requirements/).

## Existing tools verified before implementation

| Tool | Observed version/location | Decision |
| --- | --- | --- |
| Visual Studio Community 2022 | 17.14.16, installed under Program Files | Reuse VS 2022 x64 generator and existing Windows SDK |
| MSVC compiler | 19.44.35217, x64; toolset directory 14.44.35207 | Require C++20, no compiler installation |
| CMake / CTest | Bundled CMake 3.31.6-msvc6 | Use installed VS CMake path; generic shell PATH currently lacks CMake |
| Git | 2.56.0.windows.4 | Repository clean on `master` before changes; retain current branch |
| VS Code | C/C++, Python, Pylance, Python environments and debugger extensions listed | Existing extensions sufficient; no additional extension installation |
| CPython | 3.14.2, regular GIL build, 64-bit AMD64, available via `py` | Project-local `.venv`; do not require global `python` PATH |
| pip | 25.3 in project venv | Keep existing pip; binary wheels only for third-party Python packages |

`cl /Bv` displayed the installed compiler version; its no-source diagnostic was
expected for that inventory command. The actual compile is a separate acceptance
check. The documented direct CMake commands do not assume a developer-shell PATH.

## C++ dependencies

| Dependency | Purpose | Acquisition and phase |
| --- | --- | --- |
| Standard library, Windows SDK, MSVC runtime | C++20 containers, concurrency, RAII; later Winsock local TCP | Existing VS installation; Windows system `ws2_32` library added with IPC |
| Eigen 3.4.0 | Required linear algebra | Prefer `find_package(Eigen3 3.4 CONFIG)`; fallback hash-verified source archive in ignored build tree, no global installation |
| GoogleTest 1.17.0 | Required C++ tests | Test-only, pinned/hash-verified archive; disabled when `BUILD_TESTING=OFF` |
| nlohmann/json 3.12.0 | Phase 2 JSON profile parsing and local diagnostic serialization | Pinned SHA-256 verified `json-3.12.0.tar.xz` via existing archive cache/FetchContent; private backend dependency, upstream tests/install disabled |

Use CMake imported/interface targets rather than hardcoded include paths. Do not
vendor compiler binaries or add a second toolchain. First configure may need network
access for absent headers/test sources; cached or pre-supplied source directories
support subsequent offline builds. Application runtime will be entirely local.

## Python dependencies

| Distribution | Required role | Phase 1 policy |
| --- | --- | --- |
| PySide6-Essentials | PySide6.QtCore / QtGui / QtWidgets desktop GUI | Install the official Essentials subset, providing the `PySide6` namespace; avoid meta-package's unused Addons/WebEngine/PDF dependencies |
| shiboken6 | PySide6 binding runtime | Exact transitive match to Essentials |
| pyqtgraph | Interactive telemetry charts | Verify import against PySide6 and NumPy; no telemetry charts implemented yet |
| numpy | Independent numerical validation and offline linear algebra | Verify wheel/import; engineering algorithms deferred |
| pandas | Offline tables/statistics | Verify wheel/import; analysis features deferred |
| pytest | Python test runner | Development only |
| setuptools | Editable package build backend | Development/build only; no new environment manager |
| sqlite3, json, socket, logging, argparse, pathlib | Storage, protocol, diagnostics, configuration | Python standard library; never pip-install `sqlite3` |

The binary-only dry run found CPython 3.14 Windows AMD64 wheels for NumPy/Pandas,
ABI3 Windows wheels for Qt, and universal wheels for PyQtGraph/Pytest. Thus there is
no current reason to replace Python 3.14. Final compatibility also requires successful
installation, imports, and Qt startup; see recorded results rather than assuming
wheel availability proves application behavior. The initial supported target is
`>=3.14,<3.15`; older/newer interpreters are unverified, not silently certified.

If a future required package lacks a compatible 3.14 wheel, do not try an accidental
source build or replace the compiler. Identify the failing package/version and use
a separately selected Python 3.13 x64 venv after checking its wheels, then regenerate
and retest that environment's lock. No Python downgrade is needed for Phase 1.

## Dependency management and limitations

The Phase 1 runtime resolution is NumPy 2.5.5, Pandas 3.1.2,
PySide6-Essentials/shiboken6 6.12.1, and PyQtGraph 0.14.0. Development tooling is
Pytest 9.2.0 and setuptools 84.2.1. The lock includes all transitive versions and
SHA-256 hashes for their selected wheels. pip 25.3 was retained.

To regenerate intentionally, first update the explicit versions in
`pyproject.toml`, then run the binary-only resolver in a clean target venv:

```powershell
& .\.venv\Scripts\python.exe -m pip install --dry-run --ignore-installed --only-binary=:all: --report build\python-lock-report.json '.[dev]' setuptools==84.2.1
```

For each third-party `install` entry in that report, write
`metadata.name==metadata.version --hash=sha256:download_info.archive_info.hashes.sha256`
to the lock, sorted by name. Exclude the local `aerotest-workstation` source entry.
Ensure every entry is a wheel, review the complete change, install with
`--require-hashes --only-binary=:all:`, and rerun the checks in the README. The
resolver report and downloads are ignored build artifacts, not committed locks.

- Commit source manifests, CMake source hashes, and a fully resolved Python lock;
  ignore `.venv`, build trees, package caches, local databases, and generated reports.
- Install Python packages into `.venv` only. Use pip's `--require-hashes` and
  `--only-binary=:all:` for the target lock; install the local project editable with
  `--no-deps --no-build-isolation` after build tooling is installed.
- Upgrades are deliberate: resolve in a fresh target venv, regenerate hashes from
  actual wheel metadata, run checks, and update this record. Do not run broad upgrades.
- SQLite does not need a separate server. PDF export will use Qt printing modules
  when introduced; do not install a report toolkit before it is needed.
- Dependency licenses must be reviewed before distribution, including Qt LGPLv3 /
  commercial terms, Eigen MPL2, GoogleTest BSD-3-Clause, and scientific Python
  dependencies. Phase 1 does not package an installer or make a distribution claim.
