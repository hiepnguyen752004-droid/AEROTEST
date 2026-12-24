# Phase 3: synthetic data acquisition

The previous roadmap combined communication and the first dashboard in Phase 3.
The 2026-12-22 request supersedes that scope: DAQ is Phase 3, communication is
Phase 4, and the first dashboard is Phase 5. This implementation extends the
Phase 2 acquisition classes and uses the original sensors without duplication.
All data is synthetic and intended for local, offline engineering analysis.

## Architecture and ownership

```mermaid
flowchart LR
    Profile[Immutable aircraft profile: intervals, units, seeds] --> Simulation
    Control[Owner: start / pause / resume / stop] --> Manager[Acquisition coordinator]
    Manager --> Worker[RAII jthread producer]
    Worker --> Simulation[Existing deterministic Simulation]
    Simulation --> Sensors[Existing ISimulatedSensor / SyntheticSensor]
    Sensors --> Validator[MeasurementValidator]
    Validator --> Queue[Bounded MeasurementQueue]
    Queue -->|wait_pop / wait_batch| Consumer[Caller-owned consumer: CLI or offline analysis]
    Queue --> Stats[Synchronized statistics snapshots]
    Manager --> Stats
```

One producer owns the scheduler, sensor PRNG streams and validator. Consumers run
on the caller's thread, or on caller-owned threads. There is no hidden sink or
unbounded history. The CLI is a real consumer and writes diagnostic JSON; it is
not an IPC protocol. Queue operations support multiple producers/consumers, while
each acquisition session deliberately uses one producer to preserve event order.

| Class / value type | Responsibility |
| --- | --- |
| `Acquisition` (extended existing manager) | Own session, producer, lifecycle, optional pacing, validation, handoff and acquisition statistics; propagate worker exceptions through `finish()` |
| `Simulation` (existing, unchanged) | Merge each sensor's interval schedule, resolve ties in profile order, assign global sequence numbers and integer timestamps |
| `ISimulatedSensor`, `SyntheticSensor` (existing, unchanged) | Shared sensor interface and configurable seeded scalar/vector/status generation |
| `MeasurementQueue` (extended existing) | Bounded FIFO, blocking or reject-newest insertion, interruptible producer wait, close/drain, utilization and drop counters |
| `MeasurementValidator` (new) | Validate an ordered session stream against the immutable profile with O(sensor count) state |
| `ValidationFindings` (new) | Preserve observed issues and sequence gaps on each measurement separately from injected faults |
| `AcquisitionOptions` (new) | Session duration, buffer capacity, overflow policy and pacing; sensor rates remain in the existing profile |
| `AcquisitionStatistics` (new) | Counts, queue snapshot, active duration, latest collected simulation timestamp and aggregate wall-clock rate |
| `QueueStatistics` (extended existing) | Accepted, consumed, rejected, overflow-dropped, high-watermark, current size and capacity |

Code lives in `backend/include/aerotest/acquisition.hpp`,
`backend/src/acquisition.cpp`, `backend/include/aerotest/measurement.hpp`,
`backend/include/aerotest/measurement_validator.hpp` and
`backend/src/measurement_validator.cpp`. DAQ tests extend the existing
`backend/tests/acquisition_test.cpp`; CMake adds only the new validator source.

## Lifecycle and concurrency

The options constructor starts in `ready`; `start()` creates the worker. The
original `(profile, duration, capacity)` constructor still auto-starts and retains
lossless offline behavior for Phase 2 callers. Instances are single-session:
construct a new instance to reset sequences, validator and PRNG seeds.

Transitions: `ready -> running <-> paused`, `running -> completed`, and
`ready/running/paused -> stopped`; a worker exception produces `failed`.
Repeated pause while paused, resume while running, and stop are idempotent.
Other invalid start/pause/resume transitions throw `std::logic_error`.

`std::jthread` and stop tokens provide cooperative cancellation and joining.
`std::mutex` guards queue operations and, separately, lifecycle/statistics state.
`std::condition_variable` sleeps the producer while paused or until its paced
deadline. `std::condition_variable_any` implements the queue's stop-token-aware
space wait and blocking data wait. Predicate waits tolerate spurious wakeups;
there is no polling loop or busy waiting.

Lifecycle calls have one controlling owner. Statistics and consumer operations
may run concurrently. The worker releases the manager mutex before queue insertion
and releases the queue mutex before updating manager statistics. Stop never holds
the manager mutex while joining. Pause cancels the current blocking insertion and
waits for a producer acknowledgment; a pending record is retained and retried on
resume without another random draw or validation pass. At most one pending record
exists in addition to the bounded queue. Consumers may still drain previously
accepted records while paused. `pause()` returns only after collection is quiescent.

`stop()` wakes paced, paused and buffer-blocked workers, joins them, closes the queue
and preserves accepted records for draining. It needs no consumer and also works
before start. The destructor calls stop. `finish()` joins and rethrows worker errors;
for lossless acquisition, drain concurrently or drain to EOF before calling it.
`finish()` rejects ready or paused sessions: start/resume or stop first. A bounded queue
cannot finish producing a lossless stream without a consumer.

## Buffering and accounting

Capacity is 1..1,000,000 records. Session limits from Phase 2 remain 24 simulated
hours and 10,000,000 scheduled slots; profiles have at most 256 sensors.

- `block` (default): wait for capacity without losing records; a pause interrupts
  the wait without counting a rejection, and resume retries the same record.
- `reject_newest`: retain already accepted FIFO records and discard the new record
  if full; increment both `rejected` and `dropped`. Production never waits for space.
- Closure rejects new insertions and wakes all waiters; existing records remain
  drainable. Closed-call rejections are not overflow drops. Pending records cancelled
  by stop were not collected and are excluded from measurement/drop totals.

`total` counts successfully handed-off plus overflow-dropped measurement slots.
`valid + invalid = total`; explicit missing records count as invalid and missing.
`missing` counts explicit missing records plus forward global sequence gaps.
`duplicates` counts non-increasing/replayed sequence findings. Overflow is observed
after validation, so queue drops never become apparent sensor-missing counts.
Validator and counters advance for reject-newest samples too. No validity result,
injected fault or source validity is discarded by queueing.

Acquisition snapshots lock manager state and then obtain queue statistics. The
queue and totals may briefly differ by the single in-flight handoff; after pause,
stop or finish, collection counters are settled. Consumers can independently
change size/consumed counters. There is no global transaction across producer and
consumer snapshots.

## Time and frequency definitions

For sensor i with interval `dt_i` nanoseconds, configured frequency is
`f_i = 1e9 / dt_i` Hz and samples occur at `t_i,k = k * dt_i`, for `0 <= t < D`.
The number of slots is `ceil(D / dt_i)`; ties use profile order. Sequences start
at zero globally, including explicit missing/invalid and queue-dropped slots.
Rate changes require a new immutable profile/session; use `interval_ns` in the
existing JSON configuration. Rates are quantized to integer nanoseconds.

Offline mode executes as fast as backpressure permits. Optional `paced=true` waits
for 1x steady-clock deadlines and the exclusive session endpoint; pauses suspend
active time. Both modes produce exactly the same synthetic timestamps and values.
Late deadlines catch up in order without skipping slots. This is not a real-time
scheduler or a guarantee of Windows timer precision.

Active duration is steady-clock elapsed time excluding paused intervals, frozen
on completion/stop/failure. `actual_sampling_frequency_hz = total / active_seconds`
(zero before any positive duration). It is the aggregate observed slot rate,
including invalid and dropped slots. In offline mode it measures throughput; it is
not a per-channel configured rate. `simulation_duration` is the latest collected
slot timestamp, not the exclusive configured endpoint. `buffer_utilization` is
current queue size divided by capacity, in [0,1].

## Validation

The validator checks profile sensor identity, kind, canonical unit, name, frame,
payload type, scalar/vector finiteness and absent valid payloads. Timestamps must
be nonnegative, globally nondecreasing, strictly increasing within a sensor, and
aligned with that sensor's integer interval. Different sensors may share a time.
Invalid values are retained for inspection and flagged, rather than silently
corrected. Future exporters must not serialize nonfinite numbers as ordinary JSON.

Global forward sequence gaps are detected from the zero origin without inventing
payloads. Explicit missing slots already occupy their sequence and are not also
counted as gaps. A sequence less than or equal to the high-water sequence is a
duplicate/replay finding. This ordered-stream contract intentionally also rejects
out-of-order records; it cannot distinguish an unseen reordered record from an old
duplicate without maintaining history. Sequence state never rewinds. Trailing loss
after the final received record cannot be inferred without an expected endpoint.

`source_validity` captures the original quality; `validity` is the effective quality.
New findings downgrade a source-valid record to invalid but never upgrade a missing
or invalid record. `findings` and `injected_fault` stay distinct. The validator is
single-owner, per-session, and does not repair corrupt data or implement anomaly
thresholds, transport validation, or a scenario fault scheduler.

## Run and consume

The existing CLI now prints acquisition counts and active seconds/actual Hz to stderr:

```powershell
& .\build\windows-msvc\backend\Debug\aerotest_backend.exe --simulate config/profiles/generic_demo.json --duration-ms 1000 --queue-capacity 16
```

For lifecycle controls, pacing and reject-newest mode, use the backend C++ API:

```cpp
#include "aerotest/acquisition.hpp"
using namespace std::chrono_literals;
auto profile = aerotest::load_profile("config/profiles/generic_demo.json");
aerotest::Acquisition daq(profile, aerotest::AcquisitionOptions{
    1s, 256, aerotest::BufferOverflowPolicy::block, true});
daq.start();
auto first = daq.wait_pop();
daq.pause();
auto paused = daq.acquisition_statistics();
daq.resume();
while (auto sample = daq.wait_pop()) {
    // Inspect sample->validity, source_validity, findings and injected_fault.
}
daq.finish();
auto summary = daq.acquisition_statistics();
```

`wait_batch(maximum)` returns up to the requested bounded number, blocking until
that many records arrive or the queue closes. Do not wait for new records on a
paused session from its only lifecycle-controlling thread. A blocked consumer is
released by completion or stop. Consumers own any storage they build from results.

## Build and verification

Use the existing [README build commands](../README.md). Focused DAQ checks after building:

```powershell
& .\build\windows-msvc\backend\Debug\aerotest_backend_tests.exe '--gtest_filter=Daq.*:MeasurementValidator.*:MeasurementQueue.*:Acquisition.*:Simulation.*'
& 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\ctest.exe' --preset windows-msvc-debug
& .\.venv\Scripts\python.exe -m pytest
```

See [TESTING.md](TESTING.md) for requirement mapping and [PROGRESS.md](../PROGRESS.md)
for actual compiler/test results. Deterministic tests cover golden mixed intervals,
overflow, gaps, replay, timestamps, payloads, fault provenance and pause accounting.
Concurrency tests cover 2,000 records from four queue producers and stop-token,
close, pause, pacing and destructor wakeup paths. The pacing test asserts a lower
duration bound and exact scheduled samples rather than a fragile upper time bound.
No race detector, hard-real-time certification, long-duration stress benchmark or
cross-platform verification has been performed. IPC, dashboard integration and
recording remain later work.
