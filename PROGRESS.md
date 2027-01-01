# AeroTest Development Progress

## Project Status
Phases 1 through 6.1, including Phase 5.1 refinement, are implemented and verified on Windows x64.
Phase 6.1 changes remain uncommitted on the existing branch;
no commit, branch change, merge or push was performed.

## Current Phase
Phase 6.1 - Aircraft Configuration and Instrumentation Architecture Correction (complete).
Phase 7 coordinated manual scenarios and full environmental models is next; it has not been started.

## Phase 6.1 implementation and verification (2027-01-01)

Read AGENTS, requirements, progress, existing architecture/profile/protocol/dashboard
documentation and Phase 6 source/tests before implementation. The development plan
was to separate versioned configuration components, expose explicit measurement
semantics and backend-only relative wind, reorganize the existing management page,
then compile, regress and document. Existing profile CRUD, sensors, acquisition,
communication, units, dashboard model and controller were reused. No commits,
pushes, branch changes, new dependencies or Phase 7 scenario/model work were performed.

Implemented:

- Profile schema 3 separates AircraftSpecifications (weight as configured mass,
  capacity, nominal fuel consumption), EngineConfiguration (rated mechanical hp per
  engine, RPM range), TestConditions (altitude, RPM, nullable true heading, integer
  altimeter setting) and EnvironmentSettings (wind, OAT, raw pressure, fixed gust).
  The existing sensors inventory and display_units remain authoritative for
  supported channels and canonical/presentation units. Bounds, finite/type checks,
  engine/test RPM consistency and channel/input agreement run in C++ and Python.
- Schemas 1/2 retain backend loading; the editable local library migrates to schema
  3 explicitly without changing active backend data. Compatible legacy fixtures,
  sensor interfaces and persistence/import/export/duplicate behavior are reused.
  Independent legacy wind component baselines/slopes/noise are intentionally
  discarded during migration; true heading starts absent. Relative wind samples
  from legacy profiles are missing until a schema 3 heading is applied.
- Aircraft Management has Aircraft Specifications, Engine Configuration, Flight
  Test Conditions, Environmental Conditions and Read-only Instrumentation Outputs.
  Normal airspeed/groundspeed/fuel/altitude/wind output editors are removed. The
  output table has no editable items and reads the same active DashboardModel
  samples, unit conversions, quality and freshness as dashboard cards. Unsaved
  draft edits cannot overwrite telemetry. Sensor diagnostic fixture editing
  requires an explicit advanced checkbox for normal output channels; it configures
  the next idle session only. Relative wind cannot be independently edited.
- Channel metadata in catalogs and samples now carries read_only access and
  configured_input, recorded_measurement or derived_output roles, retaining the
  existing reference, convention, dependency and model-version fields. Legacy
  metadata remains readable. Recorded measurement denotes sample provenance, not
  a claim that the future recording database exists.
- A composed C++ InstrumentationProcessor provides a pure per-sample boundary
  between existing synthetic sensors and validation/acquisition. The shared
  instrumentation_metadata function supplies consistent catalog/sample semantics.
  Steady wind projects from meteorological FROM direction against true heading;
  headwind and tailwind are mutually exclusive nonnegative components, crosswind
  is positive toward the right. Missing heading yields null/missing outputs even
  for calm wind. Formula/sign/reference assumptions are documented. Existing
  noise/fault machinery remains; injected faults are never promoted to valid.
- SI/aviation support extends the shared unit service to kg/lb, L/US gal,
  L/h/US gal/h, mechanical hp/kW and configured RPM/rad/s. Existing altitude,
  speed, temperature and separate inHg/hPa setting controls remain. Unit toggles
  preserve unedited canonical precision. Multiple instruments bound to one test
  condition synchronize together.
- Updated requirements, architecture, profile/protocol/dashboard documentation,
  roadmap, testing guide, README and the formal schema. New architecture tests
  extend existing suites; Phase 6 tests deliberately retain schema 2 fixtures.

Verification actually executed with MSVC 19.44, CMake, Eigen and project CPython 3.14.2:

| Check | Result |
| --- | --- |
| Isolated Debug configure/build | Passed in build/phase61, using the existing preset/toolchain and cached dependency sources |
| Debug CTest | 56/56 passed, including all 54 previous C++ checks and two new configuration/wind tests |
| Full Python regressions | 157/157 passed against the isolated backend, including all 133 earlier checks and initial 24 Phase 6.1 cases |
| Final focused architecture suite | 28/28 passed after adding multiple-instrument binding and calm/missing-heading cases; covers the final binding correction |
| Native Windows GUI/backend acceptance | Passed with three accepted revisions, real samples, five sections, specification unit toggles, immutable output/draft separation, heading/wind inputs, sensor edits, save/apply/cancel/restore and 960×640 resizing |
| Visual inspection | Native Qt captures inspected for specifications, engine, conditions, environment and read-only outputs; offscreen captures had unreadable font glyphs and were replaced by native captures |
| Python syntax / dependency consistency | compileall passed; pip check: no broken requirements |
| Editor / whitespace | Problems API reported no errors; git diff --check passed |

The task API returned its existing No invocation context failure; underlying saved
CMake commands were run directly. Initial sandbox checks could not access the base
Python interpreter or Windows SDK metadata and were rerun with approved access.
The standard Debug build compiled but linking failed with LNK1168 because an older
backend process still holds the normal executable. That pre-existing process was
left running; complete configure/build/CTest and Python/GUI integration verification
used the isolated output instead. To use the new code through the normal launcher,
stop the old backend and rebuild the standard preset, or pass the isolated backend
explicitly to the existing launcher. No source compile errors remain. A visual
acceptance run exposed a test-harness timing race: Stop could be clicked while
statistics polling temporarily disabled it. The harness now waits for enablement;
native acceptance and the full Python suite then passed.

Known limitations:

- Specifications are editable generic educational assumptions, not certified real
  aircraft performance data. Rated horsepower/weight do not drive airspeed.
- Airspeed, IAS, TAS and groundspeed remain independent backend synthetic fixtures;
  indicated altitude is the static synthetic altitude reading without atmosphere
  or pressure-setting correction. Remaining fuel is a measured fraction; capacity
  and nominal consumption do not add a fuel-burn model.
- Relative wind uses static configured true heading and steady configured wind,
  not measured attitude/track or time-varying weather. The separate fixed gust
  indication is excluded from that projection. No scenario/runtime target engine,
  atmospheric solver, full flight instrument suite or SQLite recording was added.
- This phase was compiled/tested in Debug only. Release compilation, race detection,
  long-duration load, hardware and other platforms/toolchains were not verified.
- The normal executable remains the older running build until it can be replaced;
  all new backend integration evidence refers to build/phase61.

Next: review these uncommitted Phase 6.1 changes. Do not start Phase 7 without a
separate authorized task. The historical Phase 6 record below is superseded where
its independent editable-instrument/environment semantics conflict with this phase.

## Phase 6 implementation and verification (2026-12-28)

Read AGENTS, project requirements, progress, README, architecture, roadmap, dashboard,
sensor/protocol documentation and the existing source/tests before implementation.
The authorized plan was to extend versioned profile configuration and existing
sensor/DAQ contracts, add local CRUD/draft management and native pages, compose
transactional ACK/revision handling into the existing transport/dashboard, then
compile, regress, visually inspect and document. No new simulation engine,
communication system, dependencies, operational guidance or Phase 7 dynamics were added.

Implemented:

- Dedicated Aircraft Management and Sensor Management navigation/pages while
  preserving the existing dashboard shell, controls, graphs, units, statistics,
  event logging, history bounds and Windows launcher.
- Local JSON profile creation/editing/duplication/deletion/import/export, nine
  configurable civilian educational category presets, name/identification,
  engine type/count, default display units and profile-driven sensor availability.
  Atomic saves use safe IDs under ignored data/local/profiles; imports/duplicates
  receive new IDs. Saved defaults, editor checkpoints and active backend snapshots
  are separate. Cancel restores the last loaded/saved/acknowledged checkpoint;
  factory restore requires explicit Save/Apply. A deleted local record does not
  silently destroy an active backend snapshot.
- Strict profile schema 2 with environmental defaults, enabled channels, finite
  per-sensor ranges and warning thresholds. Existing schema 1 files/CLI behavior
  remain accepted and retain signals/seeds/noise/slopes/transforms. The initial
  legacy profile is immediately editable and its current values visible on Sensor
  Management without first replacing it; migration changes no backend state until ACK.
- Reusable environmental/numeric controls for wind from-direction, wind speed,
  OAT, raw pressure, separate altimeter setting in inHg/hPa, independent headwind/
  tailwind/crosswind presets and optional fixed gust indication. Integer hundredths
  retain settings 29.92/29.95/30.05. Numeric editors retain original raw precision
  unless edited; source units and converted input units are explicit.
- Separate prescribed IAS, TAS, groundspeed, wind/component, OAT, setting and fixed
  gust scalar kinds using the original SyntheticSensor implementation. No physical
  coupling, ISA/density/wind-vector calculations, attitude integration, scripted
  phases or runtime target control. Altitude is unchanged by setting edits.
- Sensor name, baseline, XYZ/Boolean value, enabled state, sampling frequency,
  noise, range and threshold editing; channel add/remove; draft/apply/cancel paths.
  Existing scheduler skips disabled sensors; all-disabled Start is rejected.
  Configured validation ranges detect post-noise out_of_range without overwriting
  source validity or values. Advisory warning thresholds are distinct from validity
  and freshness. Raw ranges/noise/threshold units are labeled; cards show converted
  limits in tooltips and preserve live/held/stale semantics.
- Existing wire schema 1 capability `configure_profile` with expected revision,
  complete candidate validation and acquisition scheduling-bound checks before
  idle/drained snapshot replacement. ACK then catalog/ready status, monotonic
  server-lifetime revision in samples and catalogs, session/history reset on accepted
  configuration, stale revision/invalid request rejection without partial mutation.
  No worker-owned configuration is mutated while running or paused.
- Managed profile limit 256 KiB; existing 1 MiB wire frame bound retained. Qt queued
  TX bytes bounded at 2 MiB to accommodate full profiles. Existing socket, request,
  command correlation, reconnect and acquisition components remain in use.
- Updated requirements, roadmap, architecture, schema, communication, dashboard,
  testing and management documentation with ownership, units, validation and Phase 7
  boundaries. The original startup profile remains the nine-channel demo; category
  creation or adding channels declares the new instruments explicitly.

Verification actually executed using the existing MSVC/CMake/Eigen and Python 3.14.2 venv:

| Check | Result |
| --- | --- |
| Standard Debug build / CTest | Passed; 54/54, including all 52 previous tests |
| Isolated Release build / CTest | Passed; 54/54, same compiler/options/cached dependencies |
| Full Python suite against Debug | 133/133 passed, including all 90 previous checks |
| Full Python suite against Release | 133/133 passed |
| New Python profile/configuration coverage | 43/43: categories, JSON CRUD/round trips, schema and environment/sensor validation, exact settings, units, real TCP ACK/revisions/rejections, disabled/over-scheduled configuration, warnings, malformed ACKs and schemas |
| Actual native GUI/backend acceptance | Passed against Debug and isolated Release; legacy/current readings, create/save/Apply ACK, environment units, scalar/XYZ/Boolean edits, disabled channels, profile switching, dynamic dashboard and 960×640 resizing |
| Graphical verification | Inspected native QWidget captures of Aircraft, Environment, Prescribed instruments, live dashboard, Sensor editor/table and compact right/lower details; reachable validity/freshness/threshold columns |
| Existing Windows batch launcher smoke | Start-AeroTest.cmd --port 0 --smoke-test exit 0; native window visibility/event loop/normal closure and owned shutdown preserved |
| Python syntax / dependencies | compileall passed; pip check found no broken requirements |
| Editor / whitespace | Problems API reported no errors; Git diff whitespace check passed |

Native inspection found excessive decimals and incorrect generic units on raw
sensor-limit editors. Fixed by using quantity-specific display precision with
unedited raw-value retention, explicit raw units, and hiding inapplicable scalar/
vector/Boolean rows. The first GUI integration test used exact equality for a
feet-to-metres conversion and then checked between ACK and following metadata;
it now uses a 1e-12 relative tolerance and waits for the catalog/render revision.
A C++ local-shadow warning was corrected; final builds emitted no compiler warnings.
One stale initial editor diagnostic in the profile test cleared after compilation;
the final Problems check is clean. No executed test failure remains unresolved.

Build/environment limitations and remaining technical work:

- A pre-existing standard Release backend (PID 43624, port 45454, original managed
  launcher session) locks its executable. It was inspected read-only and left running.
  Release verification used build/phase6 with the existing MSVC preset and cached
  dependency sources. Standard Debug was successfully updated. The launcher chooses
  the newest standard Debug/Release executable, so its smoke used the updated Debug.
  Close the old Release session before rebuilding that normal path; do not treat its
  still-running binary as updated by this work.
- Task API returned No invocation context; the same CMake commands ran directly.
  Approved execution was required for installed Windows SDK/base Python access.
  The environment tool's unrelated editor settings edit was reverted. No packages
  or compilers were installed/upgraded; no branch/commit/merge/push was performed.
- Configuration requires Stop/drain, not paused/live mutation. Fixed independent
  gust indication and manual component presets are not coordinated environmental
  behavior. Wind-vector/atmospheric/IAS-TAS mathematics, timed gusts, full Manual Test
  Mode and scripted scenario transitions remain Phase 7 or their later owning phases.
- Active configuration is server-memory state; local defaults persist in JSON but
  are not automatically reapplied after server restart. Telemetry recording remains
  Phase 8. Phase 6 adds no database or replay persistence.
- Compact pages intentionally use table/editor/workspace scrolling. Native QTest/
  QWidget inspection is not OS mouse-gesture certification. No 256-channel load,
  long-duration soak, concurrent multi-editor library merge, forced crash/atomic-disk
  durability or physical multi-monitor DPI-transition certification was performed.

Files created:

- [profiles.py](frontend/aerotest/profiles.py): profile validation, factory presets,
  explicit legacy migration and atomic JSON repository.
- [configuration_widgets.py](frontend/aerotest/configuration_widgets.py): reusable
  precision-preserving measurement inputs and EnvironmentPanel.
- [management.py](frontend/aerotest/management.py): ProfileDraft and functional
  AircraftManagement/SensorManagement pages.
- [test_profiles.py](frontend/tests/test_profiles.py),
  [management_checks.py](frontend/tests/management_checks.py)
- [profile-v2.schema.json](schemas/profile-v2.schema.json),
  [PROFILE_MANAGEMENT.md](docs/PROFILE_MANAGEMENT.md)

Files modified:

- [measurement.hpp](backend/include/aerotest/measurement.hpp),
  [profile.hpp](backend/include/aerotest/profile.hpp), [sensor.hpp](backend/include/aerotest/sensor.hpp)
- [acquisition.cpp](backend/src/acquisition.cpp), [measurement.cpp](backend/src/measurement.cpp),
  [measurement_validator.cpp](backend/src/measurement_validator.cpp), [profile.cpp](backend/src/profile.cpp),
  [protocol.cpp](backend/src/protocol.cpp), [sensor.cpp](backend/src/sensor.cpp),
  [telemetry_server.cpp](backend/src/telemetry_server.cpp), [profile_test.cpp](backend/tests/profile_test.cpp)
- [dashboard_controller.py](frontend/aerotest/dashboard_controller.py),
  [dashboard_model.py](frontend/aerotest/dashboard_model.py),
  [dashboard_widgets.py](frontend/aerotest/dashboard_widgets.py),
  [display_units.py](frontend/aerotest/display_units.py), [gui.py](frontend/aerotest/gui.py),
  [protocol.py](frontend/aerotest/protocol.py), [telemetry_client.py](frontend/aerotest/telemetry_client.py),
  [dashboard_checks.py](frontend/tests/dashboard_checks.py),
  [communication-v1.schema.json](schemas/communication-v1.schema.json)
- [README.md](README.md), [PROGRESS.md](PROGRESS.md), [PROJECT_REQUIREMENTS.md](PROJECT_REQUIREMENTS.md),
  [ARCHITECTURE.md](docs/ARCHITECTURE.md), [ROADMAP.md](docs/ROADMAP.md),
  [COMMUNICATION_PROTOCOL.md](docs/COMMUNICATION_PROTOCOL.md), [DASHBOARD.md](docs/DASHBOARD.md),
  [TESTING.md](docs/TESTING.md)

Isolated Release verification commands after configuration/build:

```powershell
& 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\ctest.exe' --test-dir build/phase6 -C Release --output-on-failure
$env:AEROTEST_BACKEND = (Resolve-Path build/phase6/backend/Release/aerotest_backend.exe).Path
& .\.venv\Scripts\python.exe -m pytest -q
& .\.venv\Scripts\python.exe frontend/tests/management_checks.py visual
Remove-Item Env:AEROTEST_BACKEND
```

The sections below retain previous phase execution records and their historical status.

## Phase 5.1 implementation and verification (2026-12-27)

Read the development instructions, requirements, progress, README, roadmap and
dashboard/sensor/protocol documentation; inspected the existing backend sensor,
acquisition and communication contracts, frontend components and tests. Reused
the existing C++20/Python architecture, DAQ, protocol/client, model/controller,
widgets, dependencies and lifecycle. No Phase 6 work, sensor physics changes,
atmospheric model, commits, merges or pushes were introduced.

Implemented:

- Central `DisplayUnits` / immutable `DisplaySpec` affine conversion/formatting
  service keyed by original kind/unit. SI and aviation selectors update cards,
  tooltips, sensor table and graph labels/data consistently. Quantity-specific
  precision plus optional 0–6 decimal override; simulation time always seconds
  with three decimals. Raw samples and bounded histories retain full precision.
- Separate XYZ lines and smaller vector typography; all-axis or individual graph
  component selection; decimal axes without automatic SI prefixes; original
  follow-live, automatic scaling, pan/zoom and bounded history preserved.
- Reflow on card viewport resizing, removal of old grid slots, wrapping validity/
  identity labels, multiline sensor rows, separate validity/freshness columns and
  complete raw metadata tooltips. Compact windows scroll the workspace while
  preserving graph/table heights. All nine existing channels remain accessible.
- Lifecycle status explanations for disconnected/connecting/connected/ready/
  running/paused/completed/stopped/error; updating versus held/stale last values;
  configured duration and duration-reached completion explanation. Existing
  backend-confirmed controls and stream-drained restart guard remain authoritative.
- Optional backwards-compatible catalog `acquisition_duration_ns`, validated in
  C++, Python and JSON schema. Older backends display unknown duration. No sample
  values, units, fields, sensor production logic or lifecycle commands changed.
- Windows batch launcher and small Python owner around the existing server and
  desktop entry points. Missing venv/executable/profile/dependency guidance,
  newest built Debug/Release selection, explicit executable/duration/free-port
  options, bounded readiness wait, exclusive-bind collision reporting and owned
  graceful shutdown. Opt-in `--managed-stdin 1` pipe EOF reuses server stop/RAII;
  standalone server startup remains supported. No automatic rebuild/acquisition
  or takeover/termination of unrelated backend processes.
- Reviewed and documented all nine independent synthetic profiles, shared clock,
  per-sensor noise/seeds/faults and vector transforms. UI labels independent
  demonstrations. Pressure remains raw pressure; airspeed is not relabeled IAS/TAS.

Verification actually executed with the existing MSVC/CMake and Python 3.14.2 venv:

| Check | Result |
| --- | --- |
| Release C++ build / CTest | Passed; 52/52 including new optional-duration validation test |
| Isolated Debug C++ build / CTest | Passed; 52/52 using cached dependencies, no downloads |
| Full Python regressions, Release | 90/90 passed |
| Full Python regressions, isolated Debug | 90/90 passed |
| Final targeted UI / launcher regressions | 33/33 passed after clearing previous-session tooltips and empty-catalog freshness labels |
| Unit / formatting / switching / XYZ / graph consistency | Nine numeric references, both modes, precision, boolean/null/future-unit fallback, unmodified raw history and actual widgets passed |
| Lifecycle / stale / held / dynamic / resize / DPI | Passed pure state tests, real backend GUI controls/reconnect, repeated 960×640 / 1380×920 / 1100×740 resizing and 1.5× Qt scale |
| Launcher / integration | Missing executable/profile/venv, actual desktop startup, free port, duplicate rejection without touching owner, configured duration/natural completion, port reuse and clean shutdown while running passed |
| Native graphical acceptance | Real Windows QApplication/backend sequence exit 0; SI/aviation, vectors, normal/compact/lower workspace, statistics/events and disconnected captures visually inspected |
| Native launcher smoke | Real desktop visible/event loop/normal close exit 0; backend ownership cleanup completed |
| Actual Windows batch launcher | `Start-AeroTest.cmd --port 0 --smoke-test` exit 0; native GUI start/event loop/normal close observed |
| Python syntax / dependencies / editor | compileall passed; pip check found no broken requirements; Problems API reported no errors |

Final Git whitespace check passed. Created/modified file inventory below includes
all 23 source, test, launcher, schema and documentation files; build artifacts and
native inspection images remain ignored build outputs.

The original five dashboard tests passed first. Native captures exposed graph
text overlap when compact panels compressed; fixed via minimum readable panel
heights and workspace scrolling. The high-DPI check then caught a long unwrapped
plot help label forcing horizontal expansion; wrapping it restored the expected
responsive columns. All final executed regressions pass.

Build/environment details and remaining limits:

- The default Debug executable was locked by an already-running backend (PID
  51100, port 45454). It was left untouched. Debug was instead configured in
  `build/phase51` using existing cached source dependencies, compiled and tested.
  The standard Release executable was updated successfully; launcher default
  selection uses the newest executable. Close the original Debug session before
  rebuilding that normal path. Do not treat its old binary as updated by this work.
- The task API returned No invocation context; underlying CMake commands ran
  directly. Sandbox base-Python/SDK restrictions required approved execution.
  The environment tool's unrelated editor settings change was reverted.
- Computer Use found the target app but activation failed with “foreground window
  did not report a process id”; the timed harness then closed normally. Visual
  acceptance used the actual native application's QWidget captures, not a claim
  of successful helper activation or OS-level mouse/gesture certification.
- Compact layouts intentionally require vertical workspace/card scrolling and
  horizontal table scrolling for complete columns. Minimum remains 960×640.
  SI acceleration stays m/s² in both modes; aviation pressure uses inHg. Precision
  preferences are session-local. No long-duration soak, 256-channel performance,
  forced-parent-crash or multi-monitor DPI-transition certification was performed.
- No unresolved executed test failures remain. Existing Windows/single-client,
  ephemeral-history and later-phase limitations remain as documented below.

Files created:

- [display_units.py](frontend/aerotest/display_units.py),
  [launcher.py](frontend/aerotest/launcher.py), [Start-AeroTest.cmd](Start-AeroTest.cmd)
- [test_display_units.py](frontend/tests/test_display_units.py),
  [test_launcher.py](frontend/tests/test_launcher.py)

Files modified:

- [dashboard_model.py](frontend/aerotest/dashboard_model.py),
  [dashboard_controller.py](frontend/aerotest/dashboard_controller.py),
  [dashboard_widgets.py](frontend/aerotest/dashboard_widgets.py),
  [gui.py](frontend/aerotest/gui.py), [protocol.py](frontend/aerotest/protocol.py),
  [dashboard_checks.py](frontend/tests/dashboard_checks.py)
- [application.cpp](backend/src/application.cpp),
  [telemetry_server.cpp](backend/src/telemetry_server.cpp),
  [protocol.cpp](backend/src/protocol.cpp), [protocol_test.cpp](backend/tests/protocol_test.cpp),
  [communication-v1.schema.json](schemas/communication-v1.schema.json)
- [README.md](README.md), [PROGRESS.md](PROGRESS.md), [DASHBOARD.md](docs/DASHBOARD.md),
  [SENSOR_SIMULATION.md](docs/SENSOR_SIMULATION.md), [ROADMAP.md](docs/ROADMAP.md),
  [COMMUNICATION_PROTOCOL.md](docs/COMMUNICATION_PROTOCOL.md), [TESTING.md](docs/TESTING.md)

Repeat the isolated Debug checks if the normal executable remains locked:

```powershell
& 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\ctest.exe' --test-dir build/phase51 -C Debug --output-on-failure
$env:AEROTEST_BACKEND = (Resolve-Path build/phase51/backend/Debug/aerotest_backend.exe).Path
& .\.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:AEROTEST_BACKEND
```

## Build-task correction (2026-12-27)

- Investigated the reported `Eigen/Core` include error in the measurement math
  header. Eigen exists in the configured dependency tree and CMake already exports
  its include path. A generated default `cl.exe build active file` task omitted
  dependency paths and bypassed the project build.
- Removed that generated task and restored the existing CMake Debug build as the
  default. No backend source or dependency changes were needed.
- Verification: Debug CMake build succeeded; Debug CTest passed 51/51; editor
  diagnostics reported no errors for the header and task configuration afterward.
  The task API returned `No invocation context`, so the saved build command ran
  directly. SDK metadata access required approved execution outside the sandbox.
  No development phase was added.

## Phase 5 implementation and verification (2026-12-27)

Inspected the current requirements, progress, roadmap, architecture, Phase 4 client,
protocol, backend lifecycle, existing GUI/startup and regression tests before changes.
Implemented only the authorized live desktop scope. No C++ source, measurement
structure, sensor, production mathematics, protocol/schema or backend behavior changed.

Implemented:

- MainWindow with reusable Navigation, WorkstationStatusBar and DashboardWorkspace,
  dark navy/charcoal theme, Qt layouts/scrolling/splitters, screen-aware initial size,
  960 x 640 logical minimum and Qt 6 high-DPI behavior. Original InitializationWindow
  import remains a compatibility alias; existing CLI/smoke/version paths remain valid.
- Metadata-generated measurement cards and sensor table displaying actual values,
  units, identifiers, exact simulation nanoseconds, configured sampling frequency,
  validity, source validity and injected faults. No readings are fabricated.
- Clear awaiting, valid, missing, invalid, stale and held states. Disconnect retains
  visibly stale last values; session/reconnect resets old histories. Running staleness
  uses max(2 seconds, three configured intervals) and monotonic receipt age.
- PyQtGraph selected-channel plotting with scalar/boolean/vector support, zoom/pan,
  Follow live, Auto scale and 10/30/60/120-second history controls. Histories are capped
  at 1024 points/channel, 256 channels and three persistent selected-channel curves.
  Missing/invalid samples form NaN gaps only in local plot arrays. Widgets render at
  10 Hz independently of acquisition; reception only updates bounded model state.
- Existing Phase 4 client integration via a widget-independent DashboardController
  and pure DashboardModel. Working Connect/Disconnect/Start/Pause/Resume/Stop controls
  follow backend ACK/status/capabilities and remain disabled during pending requests.
  Start after Stop waits for stream-drained status. No implicit acquisition start.
- Available backend acquisition/queue statistics polled asynchronously once per
  second; actual client RX/queued-TX bytes and validated/queued frame counters,
  sequence observations and pending-request count. TX counters do not imply delivery.
- Bounded last-500 UTC events for connections, commands, confirmed acquisition
  transitions, quality/staleness and errors. Future navigation modules are disabled
  and explicitly labeled with roadmap phases; no fake working pages were added.
- Documented two-process PowerShell startup, optional --connect/--port desktop
  arguments, backend-unavailable retries/cancellation and graceful closure. Desktop
  shutdown stops timers/client; it does not own or terminate the independent server.

Architecture and file inventory:

- Created [dashboard_model.py](frontend/aerotest/dashboard_model.py) (bounded pure
  state), [dashboard_controller.py](frontend/aerotest/dashboard_controller.py) (Qt
  signal/command adapter), [dashboard_widgets.py](frontend/aerotest/dashboard_widgets.py)
  (reusable navigation/status/workspace/cards/plot).
- Modified [gui.py](frontend/aerotest/gui.py) (functional main window),
  [app.py](frontend/aerotest/app.py) (desktop startup options/lifecycle), and
  [telemetry_client.py](frontend/aerotest/telemetry_client.py) (four communication
  counters; transport remains widget-independent).
- Created [test_dashboard.py](frontend/tests/test_dashboard.py) and
  [dashboard_checks.py](frontend/tests/dashboard_checks.py), isolating QApplication
  checks from the existing QCoreApplication tests and failing on Qt callback exceptions.
- Created [DASHBOARD.md](docs/DASHBOARD.md) with class/data flow, quality/math semantics,
  concurrency, limits, phase boundaries and exact commands. Updated [README.md](README.md),
  [ARCHITECTURE.md](docs/ARCHITECTURE.md), [ROADMAP.md](docs/ROADMAP.md),
  [COMMUNICATION_PROTOCOL.md](docs/COMMUNICATION_PROTOCOL.md),
  [TESTING.md](docs/TESTING.md) and this progress log.

Verification actually executed with existing Windows x64 MSVC/CMake and CPython
3.14.2 venv (no packages or compiler installed/upgraded):

| Check | Result |
| --- | --- |
| Debug backend compilation/link | Passed using existing CMake preset; no source changes or compiler warnings |
| Release backend compilation/link | Passed using existing preset; no source changes or compiler warnings |
| Debug CTest | 51/51 passed, all prior checks preserved |
| Release CTest | 51/51 passed |
| Full Python suite against Debug | 62/62 passed, including all 57 prior tests and five new dashboard tests |
| Full Python suite against Release | 62/62 passed |
| Actual MainWindow/backend integration | Passed on both configurations: catalog/cards, scalar/vector/boolean data, confirmed lifecycle, stable paused samples, statistics, reconnect/new session, stop/drain and stale retained values on disconnect |
| Qt event responsiveness / unavailable backend | Event-loop tick checks, connection retry/error cancellation and graceful timer shutdown passed |
| Plot/layout/high-DPI automated checks | Vector curve data, selected channel, manual ranges, auto-scale/history control, future-module labels, 960 x 640 resize and 1.5x Qt scale passed |
| Native Windows desktop smoke | Visible MainWindow startup/event processing/close exit 0; existing smoke log contract preserved |
| Native Windows visual acceptance | Full real-backend GUI sequence exit 0; application's own rendered captures inspected at live/default and compact/disconnected sizes, plus statistics/event tabs |
| Python syntax/dependencies | compileall exit 0; pip check: no broken requirements |

Initial dashboard integration testing found a test clicking a disabled Pause button
between a statistics notification and its ACK. The test now waits for acknowledged
control availability; confirmed lifecycle semantics were preserved. Visual review
found unused Y/Z legend entries on scalar plots and a non-scrolling statistics page
at compact size; corrected both, removed navigation horizontal overflow, and made
the status bar a reusable component before final test runs. Added the stream-drained
restart guard while reviewing Stop/Start ordering. No unresolved executed test errors.

The VS Code task API again returned No invocation context; the saved build command
ran directly. Initial sandbox builds/interpreter execution failed on installed SDK
metadata/base-interpreter access; approved execution resolved these environment limits.
Environment tooling's unrelated editor setting change was reverted. The Windows UI
helper exposed the correct accessibility tree but captured the foreground editor;
visual review therefore used QWidget captures from a normal Windows QApplication,
not a claim of successful helper screenshot capture. Native acceptance captures are
ignored build outputs, not committed application assets.

Known limitations / remaining work:

- Local Windows single-client synthetic telemetry only; existing Phase 4 transport
  limitations and stop-on-disconnect behavior remain. No backend auto-launch/ownership
  was added; documented PowerShell starts the two independent processes.
- One selected channel per plot, with separate X/Y/Z curves when applicable. Point
  caps can retain less than the requested time window at high sampling rates;
  increasing history does not recover pruned points. Events/history are not persistent.
- Paused/stopped/completed values are held; disconnected values are stale. Statistics
  are labeled last backend snapshots, not continuously known after disconnect.
- No long-duration soak, 256-channel load/memory certification, physical multi-monitor
  DPI-transition test, formal latency guarantee, race detector or OS-level mouse-gesture
  certification was performed. High-DPI verification used an isolated 1.5x Qt scale.
- Aircraft/sensor CRUD, manual/automatic scenarios, recording, full 2D instruments,
  analysis/replay/V&V/report pages and global Settings remain their existing later
  phases. Stop at Phase 5. No commit, branch change, merge or push performed.

The sections below retain earlier phase records and their historical scope/status.

## Phase 4 implementation and verification (2026-12-24)

Explicit Phase 4 implementation authorization superseded the earlier requirements
task's documentation-only scope. Inspected the existing requirements, progress,
roadmap, architecture, sensor/profile/measurement/acquisition code, CLI, CMake,
Python GUI entry points, tests and editor tasks before implementing communication.
The supplied progress attachment was not edited; this is the live repository log.

Implemented:

- Modular C++20 Winsock TCP server bound exclusively to `127.0.0.1`, configurable
  port, RAII socket/runtime cleanup, nonblocking partial send/receive, finite timeouts,
  single controlling client, reconnection-ready listener and bounded graceful shutdown.
- Version 1 newline-delimited UTF-8 JSON envelope and structural schema; bounded
  incremental framing, typed sample/catalog/statistics serialization, handshake,
  capabilities, telemetry/batches, commands/ACKs, statistics, metadata, status,
  errors and heartbeats. Original time/sequence/units/quality/faults/findings retained.
- Acquisition lifecycle integration through existing Acquisition/MeasurementQueue;
  start/pause/resume/stop/statistics/metadata/status, transition/session validation,
  request correlation and bounded duplicate-request guard. Only `try_pop` was added
  to DAQ for nonblocking bounded batch draining; no structures/classes were replaced.
- One transport consumer, stop-aware bounded outbound FIFO, bounded socket writes,
  slow-client termination and join/wakeup ordering for paused/full/disconnected cases.
  No second sensor scheduler or acquisition producer was introduced.
- Widget-independent QObject/QTcpSocket client, signals, validated JSON, bounded
  outstanding commands/write buffering, timer-driven timeouts/heartbeats/reconnect,
  no blocking socket waits and no automatic replay of commands after connection loss.
- Headless QCoreApplication end-to-end demo checks real backend measurements,
  pause-invariant statistics, accepted sample count and contiguous timestamped
  sequence before graceful client disconnect. Existing backend/GUI CLI paths retained.
- Generic future metadata/semantic kinds, frames, value shapes, units, provenance
  fields and configuration revision capacity. Future fixtures preserve 29.92,
  29.95 and 30.05 inHg and hPa numeric values without integer truncation. Actual
  environment/attitude models, dynamic setting commands and instruments remain
  later-phase work. Live sessions currently use immutable configuration revision 0.

Architecture: constructor-injected profile/options, composition of existing DAQ,
pure wire functions, private server implementation, smart pointers and RAII ownership.
Existing ISimulatedSensor/SyntheticSensor provide shared abstraction/polymorphism;
no unnecessary new inheritance hierarchy. Qt networking remains independent of widgets.
Class and sequence diagrams, detailed resource/thread ownership, protocol and exact
PowerShell commands are in [COMMUNICATION_PROTOCOL.md](docs/COMMUNICATION_PROTOCOL.md).

Files created:

- [protocol.hpp](backend/include/aerotest/protocol.hpp),
  [protocol.cpp](backend/src/protocol.cpp)
- [telemetry_server.hpp](backend/include/aerotest/telemetry_server.hpp),
  [telemetry_server.cpp](backend/src/telemetry_server.cpp)
- [protocol_test.cpp](backend/tests/protocol_test.cpp)
- [protocol.py](frontend/aerotest/protocol.py),
  [telemetry_client.py](frontend/aerotest/telemetry_client.py),
  [telemetry_demo.py](frontend/aerotest/telemetry_demo.py)
- [test_protocol.py](frontend/tests/test_protocol.py),
  [test_communication.py](frontend/tests/test_communication.py)
- [communication-v1.schema.json](schemas/communication-v1.schema.json),
  [COMMUNICATION_PROTOCOL.md](docs/COMMUNICATION_PROTOCOL.md)

Files modified:

- [acquisition.hpp](backend/include/aerotest/acquisition.hpp),
  [acquisition.cpp](backend/src/acquisition.cpp),
  [application.cpp](backend/src/application.cpp), [backend/CMakeLists.txt](backend/CMakeLists.txt)
- [README.md](README.md), [PROJECT_REQUIREMENTS.md](PROJECT_REQUIREMENTS.md),
  [PROGRESS.md](PROGRESS.md), [ARCHITECTURE.md](docs/ARCHITECTURE.md),
  [ROADMAP.md](docs/ROADMAP.md), [TESTING.md](docs/TESTING.md)

Verification actually executed, using the existing x64 MSVC/CMake and project
CPython 3.14.2 venv:

| Check | Final result |
| --- | --- |
| CMake regeneration/configuration | Passed with cached existing dependencies and approved access to installed Windows SDK metadata |
| Debug compilation/link | Passed; core, backend and GoogleTest targets; no warnings in final build |
| Release compilation/link | Passed; core, backend and GoogleTest targets; no warnings in final build |
| Debug CTest | 51/51 passed (48 GoogleTests and 3 executable checks), including all 45 prior checks |
| Release CTest | 51/51 passed, including all prior checks |
| Full Pytest against Debug backend | 57/57 passed, including all 9 existing Python startup/dependency regressions |
| Full Pytest against Release backend | 57/57 passed |
| Actual cross-process telemetry | Full 300 ms native run matched the existing offline CLI exactly for measurement values, timestamps, sequences, identifiers, units and fault/validity states |
| Actual Qt lifecycle demonstration, both configurations | Subprocess exit 0 and demo_complete; metadata/status/start/pause/statistics/statistics/resume/stop/statistics; stable paused total; accepted count/sequence and scalar/vector/boolean checks; backend timed graceful exit 0 |
| Errors and recovery | Real partial/coalesced TCP, malformed/missing/version/oversized messages, invalid transitions, duplicate/stale requests, reconnect without command replay, handshake/idle/command timeouts, bad ACK correlation, slow-client recovery and shutdown while paused passed |
| Python syntax/dependencies | compileall exit 0; pip check: no broken requirements |
| Editor diagnostics | Problems API reports no errors |
| Documentation/schema | JSON Schema parsed and local definition references resolve; local file links checked; Git whitespace check passed |

Six new GoogleTests cover framing/bounds, protocol validation, typed measurements,
future channels/decimal settings, exclusive binding/stop, and nonblocking queue
accounting. New Pytest checks cover both pure protocol and actual raw-TCP/Qt/process
integration. COM-01 through COM-08 map requirements to actual tests in
[TESTING.md](docs/TESTING.md#phase-4-requirement-mapping).

The task API again returned `No invocation context`; the existing saved build command
was run directly. Initial sandbox attempts could not access installed SDK metadata
or the venv's base interpreter; approved execution resolved those environment limits.
The first build exposed a shadowed-local warning, corrected before both final builds.
Python environment tooling added an unrelated editor setting as a side effect; its
change was reverted. No dependencies or compilers were installed or upgraded.

Known limitations / remaining work:

- Windows-only, localhost-only, one controlling client; no broadcast, authentication,
  encryption, durable delivery, telemetry backlog replay or remote deployment support.
- Disconnect/server shutdown terminates the acquisition and can discard unsent
  telemetry. A new connection starts ready and requires explicit start; a timed-out
  command result may be unknown and is never automatically retried.
- Fatal error and shutdown notices are best-effort when sockets are already unusable;
  EOF/status/error signals remain authoritative. Duplicate protection retains only
  the most recent 256 request IDs per connection, not persistent exactly-once state.
- Server lifecycle calls have one owner. Client methods run on the owning Qt thread;
  subscribers must bound storage and avoid blocking signal handlers. Ordinary OS
  timing provides no real-time guarantee. No race detector, long-duration soak,
  exhaustive allocation-failure injection, forced Ctrl+C UI automation or non-Windows
  certification was run. No unresolved build/test errors remain in executed checks.
- Generic schema support does not implement new profile kinds, nonzero live config
  revisions, future environment/attitude/altimeter controls, physical models, recording,
  replay or instruments. Phase 5 dashboard integration remains future work. Stop here
  until the next phase is authorized; no automatic Git publication.

The entries below retain earlier task completion records and their historical status.

## Aviation instrumentation requirements extension (2026-12-24)

Documentation-only planning update; no development phase was implemented or completed.
Read the requirements, progress, roadmap and architecture, and inspected the existing
acquisition source and testing documentation before updating the plan.

- Extended [PROJECT_REQUIREMENTS.md](PROJECT_REQUIREMENTS.md#20-additional-synthetic-aviation-instrumentation-and-environment)
  with ATT-01, ENV-01, ALT-01/02, AIR-01, MATH-AVI-01, INST-01,
  TEL-AVI-01 and DATA-AVI-01: attitude, atmosphere, adjustable altimetry, air data,
  shared mathematics, 2D instruments and downstream data requirements.
- Added explicit separation of scenario physical altitude, local atmosphere and
  selected pressure setting; required 0.01 inHg steps, inHg/hPa controls and four
  altitude displays. Pressure-setting changes must leave physical state, pressure/
  density altitudes and physical vertical speed unchanged.
- Extended [ARCHITECTURE.md](docs/ARCHITECTURE.md#aviation-extension-integration-planned)
  with existing module ownership, versioned future telemetry/command contracts,
  frame/quality/revision semantics, recording/replay behavior, and bounded synthetic
  formulas for attitude, wind, IAS/TAS, ISA pressure/altitudes and moist-air density.
- Added the [roadmap allocation matrix](docs/ROADMAP.md#aviation-extension-allocation-planned):
  Phase 4 schema capacity; Phase 6 configuration; Phase 7 runtime synthetic state,
  production calculations and controls; Phase 8 recording; Phase 9 automation;
  Phase 10 full instrument UI; Phase 11 independent NumPy checks; Phase 12 replay;
  Phase 13 V&V; Phase 14 reports. Phase 5 remains the minimal first dashboard.
- Existing phase numbering and completion history are retained; sensor simulation,
  acquisition/OOP design and automated tests remain the foundation. No source,
  configuration, test, dependency or build-system changes were made. No commit or
  merge was performed.

Verification for this update is limited to documentation review, relative-link/
allocation consistency and Git whitespace/scope checks. No build or automated runtime
tests were run for this documentation-only change. Proposed test references are
plans, not executed evidence. None of the additional capabilities is implemented or
verified. Current implementation status remains Phases 1-3 complete.

Known planned limitations: synthetic offline use only, no flight-control/navigation
or aerodynamic dynamics, initial ISA troposphere range and simplified low-speed
airspeed/altimeter model, restricted moist-air temperature range, Euler singularities,
and explicit unavailable results outside supported domains. Exact test tolerances,
profile pressure ranges, near-zero track threshold and sample alignment limits remain
implementation decisions to document and test in their owning phases. Phase 4 remains
the next implementation task and requires separate authorization.

## Acquisition build correction (2026-12-22)

- Investigated the reported line-1 issue in `backend/src/acquisition.cpp`;
  the Problems API exposed no current diagnostic, so the original message remains
  unverified. Restored the standard `aerotest/acquisition.hpp` include; CMake supplies
  the public include directory.
- Removed a regenerated default active-file `cl.exe` task lacking project include
  paths and C++20 flags; restored the existing CMake Debug build as default.
  Use Ctrl+Shift+B to build the complete project.
- Debug compilation/linking and all 45 CTest checks passed. Source/task editor
  diagnostics are empty. The task API returned `No invocation context`; executed
  the saved build command directly with approved Windows SDK metadata access.
  Interactive task UI behavior remains unverified.

## Phase 3 implementation and verification (2026-12-22)

Inspected requirements, progress, roadmap, architecture, existing sensor/profile/
measurement/acquisition code, CLI, CMake configuration, editor tasks and tests before
implementation. The old roadmap's Phase 3 was communication and first dashboard,
which did **not** match this request. Updated the roadmap to follow the explicit
user scope: Phase 3 DAQ, Phase 4 communication, Phase 5 first dashboard; later phases
shift by two. No communication, dashboard or Python feature code was added.

Implemented by extending the existing architecture:

- Existing `Acquisition` is the DAQ manager; explicit options/start API plus compatible
  auto-start constructor, running/paused/completed/stopped/failed state, acknowledged
  pause barrier, resume, idempotent stop, batch consumption and RAII joining.
- Reused `Simulation`, `ISimulatedSensor`, `SyntheticSensor`, profile intervals and
  seeded random streams. No replacement or duplicate sensor classes were created.
- Optional steady-clock 1x pacing, pause-excluded active time, unchanged integer
  simulation timestamps/global sequences, lossless blocking or reject-newest overflow.
- Extended `MeasurementQueue` with stop-token-aware condition-variable waits,
  current size/capacity and overflow-drop accounting. Pause retains a blocked pending
  record; stop wakes paused/paced/full-buffer workers without requiring a consumer.
- New `MeasurementValidator` detects zero-origin sequence gaps, duplicate/replayed
  sequences, negative/backward/repeated/off-grid timestamps, unknown sensor IDs,
  wrong metadata/units/types, absent valid payloads and nonfinite scalar/vector values.
- New `ValidationFindings` plus captured source validity preserve observed quality
  separately from injected fault provenance and effective measurement validity.
- Statistics include total/valid/invalid/missing/duplicates/dropped, queue utilization,
  active duration, aggregate observed sampling frequency and latest simulation time.
  CLI stderr now includes these acquisition totals and timing/rate data.
- Producer-consumer diagram, every class/value type, ownership, synchronization,
  formulas/counter definitions, lifecycle API/run/test examples and limitations are
  documented in [DAQ.md](docs/DAQ.md); requirement mapping DAQ-01 through DAQ-07 is
  in [TESTING.md](docs/TESTING.md).

Files created:
- [measurement_validator.hpp](backend/include/aerotest/measurement_validator.hpp)
- [measurement_validator.cpp](backend/src/measurement_validator.cpp)
- [DAQ.md](docs/DAQ.md)

Files modified:
- [acquisition.hpp](backend/include/aerotest/acquisition.hpp),
  [acquisition.cpp](backend/src/acquisition.cpp),
  [measurement.hpp](backend/include/aerotest/measurement.hpp)
- [simulation_cli.cpp](backend/src/simulation_cli.cpp),
  [acquisition_test.cpp](backend/tests/acquisition_test.cpp),
  [backend/CMakeLists.txt](backend/CMakeLists.txt)
- [README.md](README.md), [PROGRESS.md](PROGRESS.md),
  [ARCHITECTURE.md](docs/ARCHITECTURE.md), [ROADMAP.md](docs/ROADMAP.md),
  [TESTING.md](docs/TESTING.md)

Verification actually executed:

| Check | Result |
| --- | --- |
| CMake regeneration/configure, existing cached dependencies | Passed with MSVC/Windows SDK after approved SDK metadata access |
| Debug compile and link | Passed for core, CLI and GoogleTest executable; no compiler warnings reported |
| Debug CTest | 45/45 passed: 42 GoogleTests and 3 executable checks, including all 34 previous CTest checks |
| Release compile/link and CTest | Passed; 45/45 checks passed; no compiler warnings reported |
| Python regression tests | 9/9 passed with existing venv CPython 3.14.2 |
| Python syntax and dependencies | compileall exit 0; pip check reports no broken requirements |
| Actual Debug CLI, 1000 simulated ms, capacity 16 | 84 JSON records; total/valid/accepted/consumed=84; invalid/missing/dropped/rejected=0; high-watermark=16; actual Hz and active duration reported |
| Editor diagnostics | Problems API reports no errors |
| Git review | Whitespace check passed; existing branch retained, no commit or merge |

Eleven new GoogleTests cover concurrent queue producers/consumer, interruptible
backpressure, lifecycle/barrier/batches, exact overflow accounting, missing/invalid
fault statistics, pacing, paused/paced/destructor shutdown, sequence gaps/replay,
timestamp rules and scalar/vector/status validation. The initial run passed 44/45;
one new GPS fixture retained a nonzero slope and violated the existing sensor
contract. Corrected the fixture; both final configurations pass all 45 checks.

The VS Code task API returned `No invocation context`, so the saved build command
was executed directly. Initial sandbox execution could not read SDK metadata or
the venv base interpreter; approved direct execution resolved both. Python tooling
added an editor environment setting as a side effect; that unrelated change was
reverted, leaving no editor settings modifications.

Known limitations / remaining work:

- Lifecycle has one controlling owner; consumers and statistics are synchronized.
  Each manager handles one session; new profiles/rates/seeds require a new instance.
  Lossless `finish()` requires concurrent/drained consumption; ready/paused finish
  is rejected. Stop/destruction require no consumer and preserve accepted records.
- Actual Hz is aggregate collected slots per active wall-clock second, including
  invalid/overflow slots; offline mode therefore reports throughput. Pacing uses
  ordinary OS scheduling, catches up late slots and provides no real-time guarantee.
- Duplicate detection rejects all non-increasing sequences, including reordered
  unseen records, under the ordered-stream contract. Trailing loss cannot be inferred
  without an expected endpoint. Missing faults and queue drops are separate counts.
- Statistics can differ by one in-flight handoff while running; pause/stop/finish
  settle collection counters. No unbounded measurement history is retained.
- No race detector, long-duration stress benchmark, hardware acquisition,
  cross-platform verification or injected worker-allocation-failure test was run.
  No unresolved compilation/test errors remain in the executed configurations.
- Phase 4 IPC, Phase 5 first dashboard, persistence, scenarios, advanced analysis,
  replay and reports remain future work. Do not infer their verification from DAQ.

## Historical Phase 2 record

The following Phase 2 entries preserve the earlier roadmap numbering and limitations
as historical evidence; current scope and limitations are recorded above.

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
