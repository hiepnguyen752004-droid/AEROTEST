# Phase 5 / 5.1 live desktop dashboard

Phase 6.1 adds the Aircraft Management read-only output table consuming the same
DashboardModel samples, active configuration revision, display units and freshness
as dashboard cards. Draft test/specification edits cannot overwrite received output
values. Catalogs/sample metadata distinguish configured-input observations, recorded
synthetic measurements and derived wind with explicit read-only access. Tooltips
include this role and the existing dependency/model metadata. Relative wind is
missing until heading is supplied and applied to the backend. The five management
sections and normative schema 3 boundaries are in [PROFILE_MANAGEMENT.md](PROFILE_MANAGEMENT.md).

Phase 6 extends this dashboard through the same model/controller/client/widgets.
Aircraft Management and Sensor Management navigation are now functional. The
dashboard shows the acknowledged aircraft name, identification and revision, rebuilds
from profile catalogs, marks disabled channels explicitly, and extends shared units
to independent IAS/TAS/groundspeed/environment readings. Card tooltips include
converted configured ranges/thresholds; advisory warnings remain separate from
observed range invalidity and receipt freshness. Histories reset on accepted
configuration so measurements from different settings are not joined. The new
management pages and reusable environmental panel are documented in
[PROFILE_MANAGEMENT.md](PROFILE_MANAGEMENT.md); the sections below retain the
Phase 5/5.1 design record where not superseded by that guide.

The PySide6 desktop uses the existing Phase 4 `TelemetryClient` and C++ backend.
Only synthetic loopback telemetry is displayed. No browser, hardware acquisition,
flight model, aircraft control or online service is involved. The CLI-only offline
simulation and headless communication demo remain available.

## Classes, state and data flow

```mermaid
flowchart LR
  Backend[C++ Acquisition and Winsock server] --> Client[Existing TelemetryClient / QTcpSocket]
  Client --> Controller[DashboardController / QObject]
  Controller --> Model[DashboardModel / bounded Python state]
  Model --> Timer[10 Hz presentation timer]
  Timer --> Workspace[Cards / sensor table / selected PyQtGraph channel]
  Workspace -->|user commands| Controller
  Controller -->|correlated requests| Client
```

- [MainWindow](../frontend/aerotest/gui.py) composes reusable `Navigation`,
  `WorkstationStatusBar` and `DashboardWorkspace`. Qt layouts, scroll areas, splitters
  and point-sized fonts support resizing and Qt 6 automatic high-DPI scaling. The
  practical minimum is 960 x 640 logical pixels; compact windows scroll vertically
  to preserve readable panel heights. The initial size fits available
  screen space where it exceeds that minimum. Smaller screens are not certified.
- [DashboardController](../frontend/aerotest/dashboard_controller.py) adapts signals
  from the injected Phase 4 client and serializes UI requests. It imports no widgets.
  Backend catalog/status/ACKs are authoritative; request submission never changes
  acquisition state optimistically. A one-second asynchronous poll requests available
  acquisition statistics when no command is pending. Lifecycle controls are briefly
  disabled during pending commands, including statistics; other UI interaction remains
  responsive. Stop does not enable Start until the stream-drained notification arrives.
- [DashboardModel](../frontend/aerotest/dashboard_model.py) contains pure presentation
  state: metadata-keyed channels, last samples, receipt times, bounded history, sequence
  observations, statistics and UTC events. It has no widget or socket dependency.
  New sessions and reconnects clear old history/counters; disconnect preserves last
  readings visibly marked stale. No previous-session samples are joined to new plots.
- [dashboard_widgets](../frontend/aerotest/dashboard_widgets.py) supplies cards,
  sensor monitoring, navigation, status bar, statistics/events tabs and `TelemetryPlot`.
  Catalog changes rebuild the corresponding cards and selection list; measurement
  arrival updates state rather than reconstructing widgets or painting immediately.
- [TelemetryClient](../frontend/aerotest/telemetry_client.py) retains the existing
  widget-independent transport. Four cumulative integer counters expose received
  bytes/validated frames and queued transmit bytes/frames without a second parser.
  Transmit counters mean accepted by Qt's socket buffer, not delivered to the peer.

All components live on the owning Qt thread. Network operations use socket signals
and timers; no GUI callback waits for a socket or process. Rendering occurs every
100 ms independently of sensor sampling rates. Main window closure stops refresh,
statistics polling, transport watchdog and reconnect timers, then disconnects the
client. The existing server stops that connection's acquisition. An independently
launched server is left available for another client. The optional local launcher
owns its own backend and closes its stdin pipe after desktop exit, requesting the
existing graceful stop/RAII path. No GUI callback waits for a process; launcher
startup precedes the event loop and cleanup follows it.

## Display and quality semantics

Cards and the sensor table display actual backend values in selected display units,
sensor ID, simulation seconds and effective validity. Tooltips include exact nanoseconds,
configured sampling frequency, source validity and injected fault. Card tooltips
include exact nanoseconds and sequence. Configured frequency is `1e9 / interval_ns`
Hz, not a measured hardware frequency. One shared presentation service converts
the selected display system; raw values/units remain unchanged.

No sample is shown as a number until one arrives. Boolean false displays `False`;
null displays an em dash. Missing and invalid states remain labeled distinctly.
For running acquisitions, a channel is stale when receipt age exceeds
`max(2 seconds, 3 * configured interval)`; disconnection immediately makes retained
readings stale regardless of their original validity. Paused/stopped/completed
readings are labeled held. Source/fault state is preserved alongside those labels.
Stale thresholds use monotonic wall time; plot positions use backend simulation time.

The graph selects one channel in the selected display units to avoid mixing incompatible
units. Vector channels expose all X/Y/Z curves or one component; booleans plot as 0/1 while retaining
boolean labels in cards. Missing/invalid values insert NaN gaps in presentation
arrays, never zeros or fabricated interpolated values. These are display arrays,
not new production math or a change to the JSON protocol's nonfinite-value ban.
Wheel zooming, dragging/panning, Follow live and Auto scale use PyQtGraph ViewBox.
Manual navigation disables Follow live. Auto scale restores the rolling x window
and automatic y scaling. Selection and history controls remain usable while paused.

## Phase 5.1 conversion and precision

[DisplayUnits and DisplaySpec](../frontend/aerotest/display_units.py) own affine
presentation conversions, keyed by **semantic kind and original unit**. Unknown
or future metadata retains its reported unit and seven significant digits. The
model owns the selected system and optional decimal override. Cards, XYZ rows,
sensor cells, tooltips and NumPy graph arrays use the same spec. No conversion is
written back to samples, histories, protocol values or backend state, so repeated
switching cannot accumulate conversion/rounding error. The original `format_value`
helper remains a compatibility API; dashboard widgets use the shared service.

| Quantity | SI display / decimals | Aviation display / decimals | Aviation conversion from raw |
| --- | --- | --- | --- |
| Altitude | m / 0 | ft / 0 | m / 0.3048 |
| Airspeed | m/s / 1 | kt / 1 | (m/s) × 3600 / 1852 |
| Engine angular speed | rad/s / 2 | RPM / 0 | (rad/s) × 60 / (2π) |
| Temperature | K / 1 | °C / 1 | K − 273.15 |
| Pressure | Pa / 0 | inHg / 2 | Pa / 3386.389 |
| Fuel fraction | 1 / 3 | % / 1 | fraction × 100 |
| Acceleration | m/s² / 3 | m/s² / 3 | identity |
| Angular rate | rad/s / 3 | deg/s / 3 | (rad/s) × 180 / π |
| Simulation time | seconds / 3 | seconds / 3 | integer ns × 10⁻⁹ |

Constants use the international foot and nautical mile and conventional inHg
(3386.389 Pa). Acceleration retains m/s² in both modes with no gravity-removal claim.
The Decimals selector overrides measurement precision (0–6); time remains at three
decimals. Tiny rounded negatives display as zero. Null/boolean handling remains
distinct; XYZ components occupy separate labeled lines. Mathematical processing
retains unrounded doubles. Raw pressure is not an altimeter setting and airspeed
is not identified as IAS or TAS. See [sensor assumptions](SENSOR_SIMULATION.md).

Custom PyQtGraph axes disable automatic SI prefixes and use readable decimal ticks;
tightly zoomed ticks may add decimals to remain distinct. Graph X data are seconds;
curves use unrounded converted values and original NaN gaps. Changing units restores
auto view to avoid retaining an incompatible Y range. Manual navigation still turns
off Follow live; Auto scale restores it. The graph freshness line labels live,
held or stale curves alongside validity. Bounded history remains unchanged.

## Phase 5.1 lifecycle and responsive layout

The status line covers Disconnected, Connecting, Connected (synchronizing), Ready,
Running, Paused, Completed, Stopped and Error. Duration comes from the optional
catalog `acquisition_duration_ns`, not elapsed statistics; older backends show
unknown duration. Completion explains that configured duration was reached. Stop
reports acquisition stopped without inventing an actor. Paused/stopped/completed/
failed measurements are held; disconnect or overdue updates while running mark
retained values stale. Validity, source validity, injected fault and freshness
remain distinct. Controls still use backend ACKs/state/capabilities and the existing
stream-drained restart guard. Commands never change state optimistically.

Cards reflow on actual viewport resize with one to four columns, stacked XYZ rows,
smaller vector fonts and wrapping quality/identity labels. Scrollbars stay outside
card contents and all nine channels can be scrolled into view. Grid reflow removes
old slots. Compact windows scroll the workspace vertically instead of squeezing
axes into overlapping text. Table columns size to content; vector rows resize to
fit; horizontal scrolling stays local to the table. Tooltips preserve raw values,
exact time, source validity, faults, model and dependency metadata. The existing
theme, splitters, statistics and event pages are preserved.

## Bounds and counters

| Resource | Bound / meaning |
| --- | --- |
| Channels/cards/table rows | 256, consistent with Phase 4 catalog bounds |
| History | <=1024 points per channel AND chosen 10/30/60/120-second simulated-time horizon |
| Plot resources | Three persistent curves for one selected channel; at most 1024 rendered points/curve |
| Event log | Last 500 events in the model and 500 text blocks in the widget; details truncated to 500 characters |
| GUI refresh | 10 Hz; separate from receive/DAQ frequency |
| Statistics polling | 1 Hz, only while connected and no request pending |
| Client buffers/requests | Existing Phase 4 bounds, unchanged |

At high sample rates the point cap can retain less time than the selected horizon;
increasing the window cannot restore already pruned points. This is a live viewport,
not recording, archival replay, downsampling or a persistent log. Maximum point
count is 256 * 1024 across all channels. Only one channel's points are converted to
NumPy arrays for each changed plot frame. No formal memory or 256-channel load
certification is claimed; native integration is verified with the existing nine
configured channels.

Acquisition statistics are backend snapshots and remain labeled with current
connection state. Available counters include total, valid/invalid/missing, duplicates,
queue drops, occupancy/capacity, accepted/consumed samples and aggregate active
throughput. Communication counters are application-lifetime counts. Sequence gaps
and non-increasing samples are dashboard observations within a session, not inferred
TCP packet loss. Connection changes, confirmed acquisition transitions, commands,
quality changes, staleness and errors have bounded UTC-timestamped log entries.

Navigation shows Live Dashboard as active. The ten later modules have disabled,
explicit phase-labeled entries from the roadmap. This is navigation structure, not
implemented CRUD, scenario control, replay, analysis, V&V, reports or global settings.
The engine gauges/horizon/altimeter suite remains Phase 10. Configuration controls
for history and backend port are functional within this dashboard.

## Exact PowerShell startup and verification

After the initial setup/build, use the Windows launcher:

```powershell
.\Start-AeroTest.cmd --port 0 --duration-ms 300000
```

The batch file checks the project venv, then invokes [launcher.py](../frontend/aerotest/launcher.py).
It selects the most recently built Debug/Release executable, checks the profile,
and starts the existing server with `--managed-stdin 1`. `--backend PATH` selects an
explicit executable. Startup waits at most eight seconds for the backend's readiness
line, which provides the bound port without a probe consuming its single client.
The backend's exclusive bind is authoritative for duplicate/port conflicts, including
races between launchers. Conflicts fail with guidance and never attach to or kill
an unknown owner. Port 0 requests an OS-assigned free port. Missing executables
do not trigger a build; missing environment/dependencies report setup guidance.
The batch file pauses on errors so double-click users can read them.

The launcher owns only its child process. On normal desktop exit, exceptions or
parent-process loss, closing the stdin writer lets the backend stop gracefully.
Opt-in pipe EOF is polled without blocking in the CLI's existing 50 ms loop;
standalone servers keep previous behavior. Cleanup waits up to five seconds after
GUI exit, then reports and terminates only its own unresponsive child. Connection
errors after startup use existing asynchronous retry/error handling; Disconnect
cancels retries. No acquisition starts automatically. The original independent
two-process procedure remains supported below.

From the repository root, terminal 1:

```powershell
Set-Location C:\Users\hiepn\Python\AeroTest
& .\build\windows-msvc\backend\Debug\aerotest_backend.exe --serve config/profiles/generic_demo.json --port 45454 --duration-ms 300000
```

Terminal 2:

```powershell
Set-Location C:\Users\hiepn\Python\AeroTest
& .\.venv\Scripts\python.exe -m aerotest --connect --port 45454
```

Click Start after connection/catalog/status synchronization. Pause, Resume and Stop
follow backend-confirmed lifecycle states. Disconnect cancels reconnection attempts
and stops that connection's acquisition. Close the window normally; stop the server
with Ctrl+C, or add `--server-ms 300000` for timed shutdown. Without `--connect`, the
desktop starts disconnected and lets you choose the port before connecting. If the
backend is unavailable, the client retries with bounded backoff, leaves lifecycle
controls disabled, and logs the error; Disconnect cancels retries. It never starts
acquisition automatically or takes over another client's server connection.

Build and test using the existing toolchain/venv:

```powershell
$cmake = 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe'
$ctest = 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\ctest.exe'
& $cmake --build --preset windows-msvc-debug --parallel
& $ctest --preset windows-msvc-debug
& $cmake --build --preset windows-msvc-release --parallel
& $ctest --preset windows-msvc-release
& .\.venv\Scripts\python.exe -m pytest -q
$env:AEROTEST_BACKEND = (Resolve-Path .\build\windows-msvc\backend\Release\aerotest_backend.exe).Path
& .\.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:AEROTEST_BACKEND
& .\.venv\Scripts\python.exe -m compileall -q frontend
& .\.venv\Scripts\python.exe -m pip check
& .\.venv\Scripts\python.exe -m aerotest --smoke-test
```

Dashboard widget tests use isolated QApplication subprocesses because existing
communication tests use QCoreApplication. They test synthetic fixtures and actual
native TCP integration, confirmed controls, pause/resume/stop, reconnect/reset,
stale retained values, unavailable-backend responsiveness, buffer/event bounds,
plot selection/NaN data/manual range/auto scaling, 960 x 640 resize and 1.5x Qt scale.
The isolated harness captures Python exceptions raised by Qt callbacks as test failures.
The existing 57 Python and 51 CTest cases remain regression requirements. Actual
results, visual inspection evidence and remaining limitations are in
[PROGRESS.md](../PROGRESS.md). The Phase 4 protocol remains documented separately
in [COMMUNICATION_PROTOCOL.md](COMMUNICATION_PROTOCOL.md).
