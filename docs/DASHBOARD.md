# Phase 5 live desktop dashboard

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
  practical minimum is 960 x 640 logical pixels; the initial size fits available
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
client. The existing server stops that connection's acquisition. The independently
launched server is left available for another client; the desktop does not own it.

## Display and quality semantics

Cards and the sensor table display actual backend value, original unit, sensor ID,
simulation timestamp and effective validity. The table includes exact nanoseconds,
configured sampling frequency, source validity and injected fault. Card tooltips
include exact nanoseconds and sequence. Configured frequency is `1e9 / interval_ns`
Hz, not a measured hardware frequency. No unit is silently converted: engine speed
remains rad/s, temperatures K, pressures Pa and fuel a fraction in this phase.

No sample is shown as a number until one arrives. Boolean false displays `False`;
null displays an em dash. Missing and invalid states remain labeled distinctly.
For running acquisitions, a channel is stale when receipt age exceeds
`max(2 seconds, 3 * configured interval)`; disconnection immediately makes retained
readings stale regardless of their original validity. Paused/stopped/completed
readings are labeled held. Source/fault state is preserved alongside those labels.
Stale thresholds use monotonic wall time; plot positions use backend simulation time.

The graph selects one channel with its actual units to avoid mixing incompatible
units. Vector channels expose X/Y/Z curves; booleans plot as 0/1 while retaining
boolean labels in cards. Missing/invalid values insert NaN gaps in presentation
arrays, never zeros or fabricated interpolated values. These are display arrays,
not new production math or a change to the JSON protocol's nonfinite-value ban.
Wheel zooming, dragging/panning, Follow live and Auto scale use PyQtGraph ViewBox.
Manual navigation disables Follow live. Auto scale restores the rolling x window
and automatic y scaling. Selection and history controls remain usable while paused.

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
