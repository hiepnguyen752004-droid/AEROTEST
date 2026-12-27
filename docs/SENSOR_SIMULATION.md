# Phase 2 synthetic acquisition

## Phase 5.1 consistency review (2026-12-27)

Inspected the existing sensor, acquisition and profile implementations. All nine
channels in [generic_demo.json](../config/profiles/generic_demo.json) are independent
demonstration signals. They share the event clock, scheduling/session bounds and
global sequence; each sensor has its own baseline, slope, seed, noise and faults.
There are **no cross-sensor derived quantities or shared atmospheric conditions**.

| Channel | Existing generation / relationship |
| --- | --- |
| Altitude | 1000 + 2t m with 0.5 m Gaussian noise |
| Airspeed | 50 m/s with 0.2 m/s noise; independent of altitude slope |
| Engine angular speed | 251.32741228718345 rad/s (2400 RPM) with 0.1 rad/s noise |
| Temperature | 300 K with 0.1 K noise; no altitude/engine dependence |
| Pressure | 101325 Pa with 5 Pa noise; no atmosphere/altitude derivation |
| Fuel fraction | 0.8 − 0.0001t; no engine-flow calculation |
| Acceleration | [0, 0, 9.80665] m/s² plus 0.01 component noise; not derived from airspeed |
| Angular rate | [0.01, 0.02, 0.03] rad/s plus 0.001 component noise; no attitude integration |
| GPS fix status | true baseline; 10% missing / 5% invalid injection probabilities; no position solution |

Here `t` is simulation seconds. Within a vector channel, its configured matrix
maps components before independent component noise; the example uses identity.
Display conversion derives an alternate representation, not new sensor physics.
No profiles, seeds, equations, noise or physical coupling changed in Phase 5.1.
Civilian atmospheric modeling remains in its designated later development phase.
The sections below retain the original Phase 2 architecture record; current
dashboard/display/startup behavior is in [DASHBOARD.md](DASHBOARD.md).

This backend generates synthetic instrumentation only. No aircraft dynamics,
navigation solution, operational control, hardware input, GUI connection, or
scenario engine is implemented. The roadmap's Phase 2 includes profile loading and
bounded acquisition in addition to sensors; all are implemented together here.

## Files and ownership

| Header / source under `backend/` | Purpose |
| --- | --- |
| `include/aerotest/measurement.hpp`, `src/measurement.cpp` | Typed metadata, scalar/vector/boolean payloads, simulation time, quality and injected faults; canonical kind/unit mappings |
| `include/aerotest/sensor.hpp`, `src/sensor.cpp` | Sensor interface, validated configuration, composed signal/noise/fault models and private seeded generator |
| `include/aerotest/measurement_math.hpp`, `src/measurement_math.cpp` | Finite-checked Eigen mapping, magnitude, dot and cross products |
| `include/aerotest/profile.hpp`, `src/profile.cpp` | Version 1 generic JSON profile parsing, limits, validation and unique IDs |
| `include/aerotest/acquisition.hpp`, `src/acquisition.cpp` | Deterministic event scheduler, bounded synchronized queue, statistics and RAII worker |
| `include/aerotest/simulation_cli.hpp`, `src/simulation_cli.cpp` | Offline CLI options, local JSON diagnostic output, error reporting and lifecycle |
| `tests/sensor_test.cpp` | Signal/type/unit/time/noise/fault/seed and golden mathematical tests |
| `tests/profile_test.cpp` | Profile parsing, invalid input and application CLI integration tests |
| `tests/acquisition_test.cpp` | Clock/order/sequence boundaries, queue overflow/closure and worker handoff/shutdown |

Also created [generic_demo.json](../config/profiles/generic_demo.json), the
nine-channel generic fixture, and this architecture/formula/run guide (17 new files
in total). Existing files modified (11):

- [application.hpp](../backend/include/aerotest/application.hpp) and
  [application.cpp](../backend/src/application.cpp): preserve initialization and
  version behavior while dispatching simulation/help.
- [backend/CMakeLists.txt](../backend/CMakeLists.txt): extend the existing core/test
  targets and executable test; expose Eigen correctly and link threading/JSON.
- [Dependencies.cmake](../cmake/Dependencies.cmake): add pinned cached JSON source.
- [settings.json](../.vscode/settings.json): configure installed MSVC and dependency
  include paths for IntelliSense; retain Python settings.
- [README.md](../README.md), [PROGRESS.md](../PROGRESS.md),
  [ARCHITECTURE.md](ARCHITECTURE.md), [ROADMAP.md](ROADMAP.md),
  [DEPENDENCIES.md](DEPENDENCIES.md) and [TESTING.md](TESTING.md): update scope,
  instructions, design, dependency/diagnostic evidence, traceability and results.

The existing main entry point, Phase 1 test files, Python sources/manifests/lock,
root CMake configuration and presets are unchanged.

The existing application module dispatches CLI requests; `main.cpp` retains process
argument collection and the exception boundary. Existing startup behavior and tests
are preserved. Eigen is a public dependency because public measurement contracts
contain Eigen types. nlohmann/json 3.12.0 is a private pinned, hash-verified dependency;
no Python runtime is required by the backend.

```mermaid
classDiagram
  ISimulatedSensor <|-- SyntheticSensor
  SyntheticSensor *-- SensorConfig
  SensorConfig *-- FaultModel
  Simulation *-- ISimulatedSensor
  Acquisition *-- Simulation
  Acquisition *-- MeasurementQueue
  Acquisition *-- jthread
  AircraftProfile *-- SensorConfig
```

One configurable `SyntheticSensor` implements the common abstraction for all nine
channel kinds; separate nearly identical altitude/temperature/etc. subclasses are
unnecessary. Composition supplies signal, noise, fault, timing and metadata settings.
Configuration is copied and encapsulated. A virtual destructor supports RAII
polymorphic ownership through `unique_ptr`; the acquisition thread owns mutable
sensor state. There are no shared PRNGs or mutable configuration references.

## Profile contract

See [generic_demo.json](../config/profiles/generic_demo.json). A profile requires
integer `schema_version: 1`, nonempty `name`, nonempty `category` and 1..256 sensors.
Category is descriptive and does not hardcode an aircraft type. Each sensor requires
unique `id`, `name`, supported `kind`, positive integer `interval_ns`, unsigned
32-bit integer `seed` and `baseline`. Scalar baselines/slopes are numbers; vector
baselines/slopes are three-number arrays. GPS uses numeric 0/1 for configuration
and a boolean measurement payload. Optional fields:

- `unit`: must equal the canonical unit (defaults from kind).
- `slope`: per-second linear change, default zero.
- `transform`: row-major 3x3 dimensionless matrix, default identity; nonidentity
  transforms are allowed only on vector channels.
- `noise_stddev`: finite nonnegative standard deviation in output units, default 0.
- `missing_probability`, `invalid_probability`: finite nonnegative probabilities
  whose sum is at most 1, default 0.
- `forced_fault`: `none`, `missing` or `invalid`, default `none`.

GPS status cannot have slope or numeric noise. Vector frames are `synthetic_xyz`;
scalar/status frames are empty. Reject unknown fields, unsupported versions/kinds,
wrong types, malformed arrays, nonfinite parameters, duplicate sensor IDs, invalid
units/rates/probabilities and empty profiles. Input is limited to 1 MiB and nesting
depth 16. Runtime profile editing, CRUD, schema-based IPC validation, calibration
settings remain later-phase work. Phase 5.1 now provides presentation conversions
without changing this profile contract.

| Kind | Canonical unit | Payload |
| --- | --- | --- |
| altitude | m | double |
| airspeed | m/s | double |
| engine_rpm | rad/s | double |
| temperature | K | double |
| pressure | Pa | double |
| fuel_level | 1 (fraction) | double |
| accelerometer | m/s^2 | XYZ vector |
| gyroscope | rad/s | XYZ vector |
| gps_status | 1 | boolean fix available |

Engine kind retains the familiar RPM name but stores SI angular velocity:
`omega = rpm * 2*pi/60`; the example is 2400 RPM. Display conversions will be
implemented at boundaries later. Fuel fraction converts to percent as `100*f`.
GPS false is a valid unavailable-fix measurement and differs from missing/invalid.

## Formulas and assumptions

For simulation nanoseconds `t_ns`, `t = t_ns * 1e-9` seconds. The scalar signal is
`x(t) = baseline + slope*t + sigma*z`. The three-axis signal is
`v(t) = A*(baseline + slope*t) + sigma*[z_x,z_y,z_z]`. Noise components are
independent standard normal draws; sigma is applied **after** the matrix mapping.
The matrix is an arbitrary educational linear map, not necessarily a rotation or
an estimated attitude. XYZ is a synthetic right-handed frame, with no real aircraft
frame or gravity subtraction claim. The example's Z baseline of 9.80665 m/s^2 is a
chosen signal only. Channels are independent and do not encode flight physics.
Signals are not clamped to physical ranges: out-of-range detection belongs to later
validation work. Nonfinite arithmetic becomes invalid with no numeric payload.

Randomness uses `std::mt19937(seed)`. Each uniform draw is
`u = (uint32_draw + 0.5)/2^32`, strictly in (0,1). Normal draws use Box-Muller:
`z = sqrt(-2*ln(u1))*cos(2*pi*u2)`, with no cached second variate. Each sample first
consumes one fault draw. Missing occupies `[0,p_missing)`; invalid occupies
`[p_missing,p_missing+p_invalid)`; otherwise generate the signal. Forced faults
override probabilities. Faulty samples consume no Gaussian draws; this policy is
part of reproducibility. Zero sigma consumes no Gaussian draws. Exact repeated
results require identical ordered configuration, seeds, timestamps, fault settings
and implementation/toolchain; cross-platform transcendental bit equality is not
promised. A sensor's draw stream is unaffected by other sensors or thread scheduling.

Math helpers implement `y=A*x`, `||v||=sqrt(v dot v)`, `a dot b=sum(a_i*b_i)` and
the right-handed cross product. Magnitude uses Eigen's stable norm to reduce
overflow/underflow. Components must share units; mappings preserve units; dot/cross
results have product units. Finite input/result checks reject invalid calculations.
Known reference tests use vectors (3,4,12), basis vectors and explicit 3x3 matrices.
Covariance, least-squares calibration and NumPy analysis remain Phase 9 work.

## Clock, buffering and lifecycle

The deterministic event clock starts at zero. Each channel samples at `k*interval_ns`
within the half-open interval `[0,duration)`. Earliest due time wins; ties use profile
order. Timestamps can repeat across channels but increase strictly within a channel.
A global sequence starts at zero and increments for every scheduled slot, including
missing/invalid slots. These are explicit quality records, not queue loss. No UTC
or wall-clock pacing is implied. Arithmetic saturates at the exclusive end to avoid
interval overflow. Sessions are limited to 24 simulated hours and 10 million slots.

`Simulation::next()` supports synchronous deterministic iteration. `Acquisition`
owns that scheduler, a bounded queue (1..1,000,000 slots) and one `std::jthread`.
The worker waits on a condition variable when full, preserving every scheduled
sample regardless of consumer timing; it does not poll or busy-wait. Standalone
`MeasurementQueue::try_push` rejects the newest sample on full/closed queues and
counts the rejection; the older record remains. Statistics are synchronized:
accepted, consumed, rejected, high-watermark. Payload storage remains bounded.

Queue closure wakes producers and consumers and permits draining accepted records.
Normal completion closes the queue. The consumer drains until `wait_pop()` returns
empty, then calls `finish()` to join and propagate worker errors. `stop()` requests
cooperative cancellation, closes the queue and joins, including when a producer is
blocked with no consumer; the destructor does the same without throwing. Cancellation
may leave an incomplete session; accepted records can still be drained. Lifecycle
methods belong to one controlling thread; only queue operations/statistics support
concurrent callers. `finish()` requires prior draining; calling it on a full active
queue without a consumer would wait for that consumer. No restart/pause is provided.

## Running and tests

Configure/build with the existing commands in [README](../README.md), then:

```powershell
& .\build\windows-msvc\backend\Debug\aerotest_backend.exe --simulate config/profiles/generic_demo.json --duration-ms 1000 --queue-capacity 16
& 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\ctest.exe' --preset windows-msvc-debug
```

The CLI defaults to 1000 simulated milliseconds and capacity 256. Positive integer
options are bounded. Exit codes: 0 success, 2 invalid configuration/options, 1 file,
worker or output failure. Stdout contains one JSON diagnostic record per scheduled
slot, with `synthetic:true`, ID, kind, unit, frame, simulation timestamp, sequence,
validity, injected fault and typed value/null. Stderr reports counts or errors. These
local diagnostic records are not the Phase 3 versioned IPC protocol. The run executes
as fast as the consumer permits and does not require launching Python.

Run only Phase 2 GoogleTests with `aerotest_backend_tests.exe
--gtest_filter=-BackendStartup.*`; run all tests through CTest for regressions.
Timing/concurrency tests verify ordering, backpressure, wakeups and repeated
shutdowns; they do not substitute for a race detector, long-duration stress testing,
performance certification or hardware validation. See [testing](TESTING.md).
