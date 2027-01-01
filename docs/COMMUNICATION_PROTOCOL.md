# Phase 4 local communication

## Phase 6.1 measurement/configuration correction

Wire schema stays 1 and the existing configure_profile/ACK/revision flow is reused.
The profile document now accepts schema 3 as well as schemas 1/2. Schema 3 carries
separate specifications, engine_configuration, test_conditions and environment
objects; its normative contract is [profile management](PROFILE_MANAGEMENT.md).
New catalogs and samples explicitly transmit access=read_only and roles
configured_input, recorded_measurement or derived_output in the existing semantic
metadata fields. Legacy role strings and absent access remain accepted for old
peers/future channels; a supplied access field must be read_only. Configured-input
telemetry observes accepted input fixtures and is still immutable to recipients.
Derived wind components include configuration dependency paths and model version
static-relative-wind-v1. Absent true heading yields null/missing wind components,
including for legacy profiles; no GUI-side projection or editable-output command
exists. Sensor diagnostic fixture configuration remains an idle-only profile edit.

## Phase 6 additive configuration contract

Wire schema version remains 1. `hello_ack.capabilities` adds `configure_profile`.
Its arguments are exactly `{profile: <schema 1, 2 or 3 document>, expected_revision: N}`.
Running/paused/draining commands are rejected with `invalid_transition`; a stale
revision gives `configuration_conflict`; profile, environment, ranges or scheduling
violations give `invalid_configuration`. No partial apply occurs on validation failure.
Success resets the session to null/ready, increments the server-lifetime revision,
and returns ACK result `{profile, config_revision}`, followed by catalog and ready
status. The existing client updates its session from ACK and never replays commands.

Catalogs add the full accepted `profile`, current `config_revision` and per-channel
`enabled`, raw ranges/thresholds and noise. Samples carry the committed revision;
optional observed `findings.out_of_range` preserves source validity while affecting
effective validity. Disabled records remain in the catalog but produce no samples.
New scalar kinds use the existing shapes/units/metadata, not another telemetry path.
The command is limited to 256 KiB profile documents; 1 MiB frames remain unchanged.
Qt queued transmit bytes are now bounded at 2 MiB to accommodate these documents.
Old catalogs without profile/configuration fields remain supported by the dashboard;
Apply is unavailable when capability negotiation does not advertise it.

See [PROFILE_MANAGEMENT.md](PROFILE_MANAGEMENT.md) and
[profile-v2.schema.json](../schemas/profile-v2.schema.json) for authoritative semantics,
validation, default ownership and the distinction between prescribed environmental
indications and future physical calculations. Existing transport/lifecycle behavior
described below remains in force except for these explicitly additive fields/bounds.

Implemented for Windows x64 with C++20/MSVC Winsock and a widget-independent PySide6
QtNetwork client. Only `127.0.0.1` is used. No dependency downloads or new packages
are required beyond the existing project setup. This is synthetic instrumentation,
not aircraft control. Phase 5 now integrates the same client into the desktop;
see [DASHBOARD.md](DASHBOARD.md). Phase 5.1 adds the backwards-compatible optional
catalog field `acquisition_duration_ns` (integer, 1..86400000000000). The server
reports the configured exclusive simulation endpoint, distinct from elapsed/active
statistics. Old catalogs remain accepted and show unknown duration. Python/C++
validators and the version 1 JSON schema validate the optional bound; no sample
fields/units or command behavior changed. `--managed-stdin 1` is an opt-in local
CLI ownership mechanism, not an IPC command: pipe EOF requests graceful shutdown.

## Files and responsibilities

| Component | Files | Responsibility |
| --- | --- | --- |
| Wire contract | [protocol.hpp](../backend/include/aerotest/protocol.hpp), [protocol.cpp](../backend/src/protocol.cpp) | Envelope creation, measurement/catalog/statistics serialization, bounded framing and semantic validation |
| Server | [telemetry_server.hpp](../backend/include/aerotest/telemetry_server.hpp), [telemetry_server.cpp](../backend/src/telemetry_server.cpp) | Listener, sockets, session/controller, bounded outbound queue, CLI demonstration |
| Existing DAQ | [acquisition.hpp](../backend/include/aerotest/acquisition.hpp), [acquisition.cpp](../backend/src/acquisition.cpp) | Existing producer, validation and queue; added nonblocking `try_pop` for bounded batch draining |
| Python wire contract | [protocol.py](../frontend/aerotest/protocol.py) | Qt-independent validation, encoding/decoding and incremental byte framing |
| Qt client | [telemetry_client.py](../frontend/aerotest/telemetry_client.py) | Async QTcpSocket, signals, commands, correlation, watchdog and reconnect timers |
| Demonstration | [telemetry_demo.py](../frontend/aerotest/telemetry_demo.py) | Finite QCoreApplication run, actual telemetry, pause invariant and sequence checks |
| Schema | [communication-v1.schema.json](../schemas/communication-v1.schema.json) | Machine-readable structural JSON Schema 2020-12 contract |

The existing measurement structures, sensor classes, profile parser and synthetic
math remain intact. The old diagnostic `--simulate` JSON output remains compatible;
it is not the transport envelope. CMake exposes the existing nlohmann/json dependency
for the protocol header and links the Windows system library `ws2_32`.

## Object relationships and ownership

```mermaid
classDiagram
  class TelemetryServer {
    +start()
    +stop()
    +port()
    +failure()
  }
  class Impl
  class Acquisition
  class MeasurementQueue
  class Simulation
  class ISimulatedSensor
  class SyntheticSensor
  class TelemetryClient {
    +open()
    +command(name, arguments)
    +close()
  }
  class QObject
  class QTcpSocket
  TelemetryServer *-- Impl : unique ownership
  Impl *-- Acquisition : session
  Acquisition *-- MeasurementQueue
  Acquisition *-- Simulation
  Simulation *-- ISimulatedSensor
  ISimulatedSensor <|-- SyntheticSensor
  QObject <|-- TelemetryClient
  TelemetryClient *-- QTcpSocket : Qt parent ownership
```

Composition separates socket ownership, existing acquisition, and pure wire
functions. Profile and options constructor arguments provide dependency injection;
the existing sensor interface supplies genuine inheritance and polymorphism.
No duplicate DAQ, sensor model, socket abstraction hierarchy or frontend math engine
was introduced. C++ pimpl encapsulates Winsock details. RAII socket/Winsock wrappers,
`unique_ptr`, `jthread`, mutexes and condition variables govern cleanup. Python QObjects
and timers are parent-owned; consumers receive signals without a widget dependency.

## Framing, envelope and validation

Each frame is one UTF-8 JSON object followed by LF (`\n`). CRLF is accepted because
JSON allows trailing CR whitespace. A read can contain part of a frame or many
frames; the incremental framers retain only the unfinished suffix. EOF discards an
unfinished frame. Blank lines are invalid JSON, not heartbeats.

```json
{"schema_version":1,"type":"command","message_id":"client-generated-id","session_id":null,"sent_at_utc":"2026-12-24T12:00:00Z","request_id":"request-1","payload":{"name":"start","arguments":{}}}
```

Required envelope fields are `schema_version` (integer 1), `type`, `message_id`,
`session_id` (null before acquisition), `sent_at_utc` and object `payload`. Producers
generate UTC ISO-8601 timestamps; validators check bounded nonempty timestamp text,
not calendar validity or clock synchronization. Message IDs identify frames; request
IDs correlate commands to acknowledgments/errors. Server-created acquisition session
IDs distinguish sequence domains, including explicit restarts on the same connection.
Simulation nanoseconds remain integers, never derived from transport UTC timestamps.

| Type | Payload / behavior |
| --- | --- |
| `hello` | Client `versions` integer list; send before other traffic |
| `hello_ack` | Selected `version`, implemented command `capabilities`, `max_frame_bytes`, fixed `config_revision: 0`, empty `future_controls` |
| `sensor_metadata` | `channels` catalog; unsolicited after handshake and returned by metadata request |
| `telemetry` | One `sample` |
| `telemetry_batch` | `samples`, 1-256 allowed; server currently batches at most 32 |
| `command` | `name`, object `arguments`; required envelope `request_id` |
| `ack` | `name`, resulting acquisition `state`, object `result`; same `request_id` |
| `statistics` | Full DAQ counters, durations/rates and nested queue counters; sent for statistics request before its correlated ACK |
| `status` | `connection`, acquisition `state`; final stream status has `stream_drained: true` |
| `error` | `code`, bounded `detail`, `fatal`; valid parsed command errors echo request ID |
| `heartbeat` | `reply: false` requests liveness response; `reply: true` never triggers another reply |

Both languages validate envelopes and per-type required structures; unknown types,
missing/wrong-shaped fields and unsupported versions are errors. JSON parsing rejects
nonfinite values, invalid UTF-8 and deep structures. Runtime validation is authoritative
and additionally enforces finite numbers, a 32-level nesting bound, string lengths
of at most 256 **UTF-8 bytes**, and frame limits. JSON Schema uses character length
bounds and does not model byte framing, nesting, request/session state or liveness.
Unknown additive object fields are allowed; semantic channel kinds are strings, not
a transport enum. Unsupported major versions are rejected rather than guessed.

## Samples, channel metadata and future instrumentation

A sample contains `channel`, `sequence`, `sim_time_ns`, `config_revision`, `value`,
`validity`, nullable `source_validity`, `injected_fault`, and `findings`. Channel
metadata contains `sensor_id`, `name`, `kind`, `unit`, `frame`, `value_type`, `role`,
`reference`, `angle_convention`, `dependencies` and `model_version`. The catalog also
publishes existing sensor `interval_ns` and `seed`. Existing generic XYZ channels
retain `synthetic_xyz`; no silent transformation to NED is performed.

`value_type` is `scalar` (finite JSON number), `vector3` (three finite numbers), or
`boolean` (JSON boolean). Null requires missing/invalid effective validity; a boolean
false is valid data. Faults (`none`, `missing`, `invalid`) remain separate from source
and effective validity (`valid`, `missing`, `invalid`). Findings preserve every existing
DAQ flag: duplicate sequence, invalid timestamp, nonfinite, unknown sensor, invalid
metadata/payload, and `missing_before`. No source timestamp, sequence, unit or fault
is replaced by transport metadata. JSON integer counters support unsigned 64-bit
values; Python preserves their exact precision. JavaScript clients would need an
explicit large-integer strategy before use.

The transport accepts future semantic kinds for pitch, roll/bank, yaw, heading,
vertical speed, ground track, wind, atmosphere, IAS/TAS/groundspeed and altimeter
setting. Consumers may ignore unrecognized channels; the current client emits their
validated data without inventing readings. Frames and reference strings can carry
future angle/heading conventions. Generic units preserve `inHg` or `hPa`; tests round
trip 29.92, 29.95 and 30.05 without rounding to whole numbers. This does not implement
pressure-step controls, conversion/calculation models or new profile sensor kinds.
Current strict profile validation still accepts only the existing nine kinds.

Configuration revision is currently zero (immutable session profile). Fields allow
future dependency IDs, semantics and model versions without a new sample layout.
Nonzero configuration revisions and optional source-time/configuration provenance
can be represented in versioned additive fields later. Runtime atmosphere/attitude/
altimeter configuration commands are not capabilities in Phase 4 and return explicit
unsupported errors. Their payload validation, applied-state event producers, model
calculations and instruments remain Phases 6/7/10. Do not infer their implementation
from generic serialization fixtures.

## Commands and lifecycle

Implemented command names: `start`, `pause`, `resume`, `stop`, `statistics`, `metadata`,
`status`. All currently require empty `arguments`. An ACK includes the authoritative
state; statistics and metadata results are also included in the ACK for correlation.
Standalone statistics/catalog messages are notifications, not correlated responses.

- `start`: creates an Acquisition with the server's validated profile/options;
  starts only from no session or a terminal session whose consumer has drained.
  Every explicit start creates a new session and zero-origin sequence domain.
- `pause`: running only; calls the existing acknowledged pause barrier.
- `resume`: paused only; calls the existing resume method.
- `stop`: running/paused only; stops the producer and closes its queue. The consumer
  drains accepted measurements asynchronously. A stop ACK does not assert delivery
  of buffered telemetry. `stream_drained` follows accepted telemetry in outbound FIFO.
- `statistics`, `metadata`, `status`: available after handshake even before start.

Repeated invalid transitions return `invalid_transition` and do not silently restart
or resume. Clients supply the last acknowledged `session_id`; mismatches return
`stale_session`. Recent 256 request IDs per connection are retained to reject duplicates;
this is a bounded replay guard, not durable exactly-once delivery. Commands are never
automatically retried. A timeout/disconnect can leave command outcome unknown; reconnect
and query status rather than retrying a previous non-idempotent request.

```mermaid
sequenceDiagram
  participant C as Qt client
  participant S as TCP I/O worker
  participant A as Existing Acquisition
  participant T as Telemetry consumer
  C->>S: hello versions [1]
  S-->>C: hello_ack, catalog, ready status
  C->>S: command start + request_id
  S->>A: construct and start
  S-->>C: correlated ACK + session_id
  S->>T: start queue consumer
  loop accepted measurements
    A->>T: existing wait_pop / try_pop
    T->>S: bounded outbound frames
    S-->>C: telemetry / telemetry_batch
  end
  C->>S: pause
  S->>A: acknowledged pause barrier
  S-->>C: ACK paused
  C->>S: statistics, then resume
  S->>A: snapshot statistics / resume
  S-->>C: correlated results
  C->>S: stop
  S->>A: stop and close queue
  S-->>C: ACK stopped
  T->>S: remaining accepted frames, stream_drained status
  C->>S: TCP disconnect
  S->>A: stop (idempotent)
  S->>T: cancel queue wait and join
```

## Concurrency, bounds, timeouts and recovery

One controlling client per server instance; listen backlog is 1. This is a local
single-workstation service, not a multi-client broadcaster. The I/O worker owns
the accepted socket and all acquisition lifecycle calls. It uses nonblocking
Winsock/select with waits up to 20 ms; there is no spin loop. Acquisition owns the
existing producer; a dedicated transport consumer blocks on its existing queue.
The consumer forms bounded batches and waits on a stop-token-aware condition variable
when the outbound FIFO is full. The I/O worker sends partial writes with a retained
offset and signals queue space. Command/control frames share that bounded FIFO;
an exhausted control queue terminates the slow connection instead of allocating more.

| Limit / timeout | Default |
| --- | --- |
| JSON frame excluding LF | 1 MiB; nesting 32; receive chunk <=64 KiB |
| Acquisition queue | 256 measurements; existing configurable 1..1,000,000 bound |
| Outbound FIFO | 128 frames AND 4 MiB; configurable byte bound 1..16 MiB |
| Additional in-flight transport work | One sending frame plus consumer batch <=32 samples; each serialized frame <=1 MiB |
| Server sensor catalog | <=256 channels |
| Handshake timeout | 3000 ms |
| Server receive idle timeout | 10000 ms, refreshed only by valid complete messages |
| Socket frame send deadline | 3000 ms from first attempt; trickle progress does not reset it |
| Server heartbeat requests | Every 1 second after handshake |
| Demo acquisition duration/pacing | 30 seconds, 1x paced, lossless blocking queue |
| Qt socket read buffer | 64 KiB, plus bounded incremental frame |
| Qt outbound / outstanding commands | 128 KiB / 64 |
| Qt connect, handshake, receive and command timeout | 3000 ms; watchdog ticks every 50 ms |
| Qt reconnect delay | Exponential 100 ms to 5000 ms; reset on successful handshake |

Backpressure can slow wall-clock delivery; simulation values/time/sequence remain
deterministic. A pause ACK guarantees sampling has stopped, not that previously
queued readings have all reached the client. Runtime statistics can differ by an
in-flight handoff as documented in [DAQ](DAQ.md). The client retains no unbounded
telemetry history. Subscribers must bound their own storage and promptly handle
signals; no application can guarantee responsiveness if a subscriber blocks Qt's thread.

On disconnect, request consumer cancellation, stop DAQ to wake `wait_pop`, notify
outbound waiters, join the consumer, release session queues and close the socket.
The listener remains available; the next connection starts ready. There is no
telemetry backlog replay or implicit acquisition resume. Reconnecting Qt clients
clear correlation/capabilities/session state, handshake again and await explicit
commands. `close()` cancels reconnect/watchdog timers, fails outstanding requests,
and uses asynchronous `disconnectFromHost`; it never waits on the Qt event loop.
Use all public client methods from its owning Qt thread. Server start/stop have one
controlling owner; background failure can be inspected with `failure()`.

Malformed JSON, unsupported versions, missing fields, duplicate requests, stale
sessions, invalid transitions and unsupported commands return structured errors.
Oversize, idle/handshake timeout, failed serialization and slow-send conditions close
the connection. Fatal error/shutdown frames are best-effort; never splice them after
a partially transmitted frame. EOF and client status/error signals are authoritative
when the socket is already unusable. Server shutdown requests worker stop, joins
consumers/producers and releases listener/Winsock resources. Ctrl+C or the bounded
`--server-ms` run provides clean CLI shutdown.

## Exact PowerShell commands

From the repository root, build/test using the existing toolchain:

```powershell
$cmake = 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe'
$ctest = 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\ctest.exe'
& $cmake --preset windows-msvc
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
```

Terminal 1 (Ctrl+C to stop, or add `--server-ms 15000` for a finite run):

```powershell
Set-Location C:\Users\hiepn\Python\AeroTest
& .\build\windows-msvc\backend\Debug\aerotest_backend.exe --serve config/profiles/generic_demo.json --port 45454 --duration-ms 30000 --queue-capacity 256
```

Terminal 2:

```powershell
Set-Location C:\Users\hiepn\Python\AeroTest
& .\.venv\Scripts\python.exe -m aerotest.telemetry_demo --port 45454
```

The demo requests metadata/status, starts acquisition, receives actual scalar/vector/
boolean measurements, pauses, compares two statistics snapshots for no sampling
progress, resumes, stops, verifies accepted sample count/sequence/time order and
disconnects. Successful output ends with `demo_complete` and process exit 0.
The backend stays ready for another connection. The old `--simulate`, `--version`,
`--help`, default startup and GUI entry points remain available.

Server options additionally expose `--handshake-timeout-ms`, `--idle-timeout-ms`,
`--send-timeout-ms` (1..60000), `--outbound-bytes` (1048576..16777216),
`--server-ms`/`--duration-ms` (1..86400000), and `--port` (0..65535; 0 selects an
ephemeral test port). Port is printed after successful bind. Repeated or invalid
options are rejected. No external address selection or remote access is supported.

## Verification and limitations

Executed results and requirement-to-test mapping are recorded in
[progress](../PROGRESS.md) and [testing](TESTING.md). Tests use actual backend processes,
raw TCP peers and QCoreApplication event processing; no socket mocks replace the
cross-language integration. Full-run values are compared to the existing offline
CLI, including timestamps, sequence, units and fault states. Additional tests exercise
partial/coalesced frames, timeout/version/malformed input, lifecycle errors, repeated
sessions, reconnect without command replay, slow-client termination, pending-command
shutdown, bad backend acknowledgments and server shutdown while paused.

No race detector, long-duration soak, formal memory proof, exhaustive allocation-failure
injection, forced Ctrl+C UI automation, non-Windows transport or many-client throughput
certification was performed. Timing uses ordinary OS scheduling, not real-time guarantees.
There is no authentication/encryption because this phase is loopback-only synthetic
IPC; it is not designed for remote deployment. The communication layer itself contains
no dashboard widgets, environmental model, new aviation producer, database or replay.
