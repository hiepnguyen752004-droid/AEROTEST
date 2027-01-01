# Verification procedures and initial traceability

## Phase 6.1 correction coverage

[test_configuration_architecture.py](../frontend/tests/test_configuration_architecture.py)
adds specification/test-condition bounds, persistence and explicit schema 2 migration,
canonical unit round trips, real C++ heading availability/cardinal/oblique wind,
metadata roles/read-only access, conflicting input rejection and unsupported
measurement-write checks. [management_checks.py](../frontend/tests/management_checks.py)
checks the five-section UI, read-only outputs synchronized with dashboard samples,
heading/wind inputs, disabled normal fixture controls, and existing CRUD/apply/unit/
sensor/catalog/resize behavior. Existing Phase 6 profile tests retain schema 2
fixtures deliberately to preserve backward compatibility coverage.
C++ Profiles.VersionThreeConfigurationRoundTripAndValidation and
Profiles.RelativeWindRequiresHeadingAndHasOneAuthoritativeProjection cover new
configuration serialization/validation, missing heading and wind projection invariants.
Executed build/test evidence and limitations are recorded in [progress](../PROGRESS.md).

When the running backend locks the standard Debug executable, configure an isolated
build with the existing preset and cached dependency sources, then compile and run:

```powershell
& 'C:/Program Files/Microsoft Visual Studio/2022/Community/Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe' --build build/phase61 --config Debug --parallel
& 'C:/Program Files/Microsoft Visual Studio/2022/Community/Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin/ctest.exe' --test-dir build/phase61 -C Debug --output-on-failure
$env:AEROTEST_BACKEND = "$PWD/build/phase61/backend/Debug/aerotest_backend.exe"
& ./.venv/Scripts/python.exe -m pytest -q
```

The environment override also selects the new backend for GUI acceptance tests;
the default launcher still uses the normal build path. Stop the old instance and
rebuild the standard preset before launching normally after this correction.

## Phase 6 management coverage

| Requirement | Actual coverage |
| --- | --- |
| PROFILE-01 CRUD / import / export / categories | [test_profiles.py](../frontend/tests/test_profiles.py): nine category presets, modification, atomic save/load, duplicate/import IDs, export equality, deletion and path containment |
| PROFILE-02 schema / configuration validation | Same suite: version 1 migration, environment bounds, integer-hundredth settings, scalar/vector/Boolean rules, unit/range/noise/frequency/threshold rejection; C++ `Profiles.VersionTwoRoundTripIndependentChannelsAndEnvironment` and `Profiles.ConfigurationBoundsEnableAndObservedRangeValidity` |
| CONFIG-01 ACK / revision / transaction | Real C++ TCP configuration, active-state rejection, unchanged revision on invalid input, stale revision conflict, scheduling-bound rejection, all-disabled Start rejection, profile switching and committed sample revisions |
| SENSOR-01 active readings / availability | Actual disabled/no-sample behavior, new IAS/TAS/groundspeed readings, XYZ and Boolean edits, observed range findings; advisory warnings remain separate from validity |
| UI-06 management / dashboard integration | [management_checks.py](../frontend/tests/management_checks.py): legacy profile immediately editable, actual current readings, create/save/Apply ACK, environment setting units, profile switch, dynamic dashboard, sensor updates, restore/cancel and 960×640 scrolling |
| UNIT-06 new kinds | Eight speed kinds reuse knot conversion, inherited temperature/altitude/fuel/RPM conversion tests remain, numerical editors retain original precision if unedited |
| WIRE-06 malformed / bounded documents | Profile/ACK/catalog rejection, schema JSON duplicate-key checks and existing malformed/framing/timeout/backpressure regressions |

Debug runs use the standard build. When the pre-existing Release process locks its
normal executable, verification uses `build/phase6` configured with the same MSVC
preset and cached dependencies. Set `AEROTEST_BACKEND` to that Release executable
for the full Python suite and `management_checks.py visual`. Native captures under
ignored build outputs cover Aircraft, Environment, Prescribed instruments, Sensor
details/compact layouts and the live dashboard. Actual final counts and limitations
are recorded in [progress](../PROGRESS.md).

## Phase 5.1 refinement coverage

| Requirement | Executed test location / behavior |
| --- | --- |
| DISPLAY-01 conversion / precision | [test_display_units.py](../frontend/tests/test_display_units.py): nine known references in both modes, decimal override, boolean/null/unknown metadata, XYZ formatting, immutable raw history |
| DISPLAY-02 unit consistency | Same file and [dashboard_checks.py](../frontend/tests/dashboard_checks.py) refinement mode: actual unit selector updates card/table/axis/curve data; component selection, dynamic catalog rebuild, session-reset tooltips and empty-catalog freshness cleanup |
| DISPLAY-03 lifecycle / quality | Model tests for ready/running/paused/completed/stopped/failed/disconnected/connecting, validity separate from held/stale receipt freshness; existing real Qt integration retains confirmed controls/reconnect/reset |
| DISPLAY-04 responsive UI | Repeated 960×640, 1380×920 and 1100×740 resize, all nine cards accessible, no horizontal workspace/card overflow, readable graph minimum, lower tabs reachable; existing 1.5× Qt scale test |
| DISPLAY-05 duration contract | C++ `Protocol.OptionalAcquisitionDurationIsBoundedAndBackwardsCompatible`; Python optional-field rejection and actual backend configured-duration/completion integration |
| START-01 local ownership | [test_launcher.py](../frontend/tests/test_launcher.py): missing executable/profile/venv, real desktop startup, duplicate port rejection without touching owner, free-port startup, completion, port reuse, graceful EOF shutdown while running |

Native inspection uses `dashboard_checks.py owned-visual` with an owned backend.
It exercises the real GUI lifecycle and captures SI/aviation, vectors, compact
workspace/lower panels, statistics/events and disconnected states under ignored
build outputs. `AEROTEST_INSPECT_MS=45000` optionally keeps the live window visible
briefly for inspection. Test results and remaining limits are in [progress](../PROGRESS.md).
All prior C++ and Python regressions remain required; these checks do not certify
long-duration performance, every monitor arrangement or 256-channel load.

Phase 1 verifies toolchain configuration, dependency availability, argument handling,
and process/GUI startup. It does not verify planned flight-test functionality.
Phase 2 adds executable synthetic sensor, configuration, math and acquisition tests;
its architecture/formulas are in [SENSOR_SIMULATION.md](SENSOR_SIMULATION.md).
Observed run results belong in [PROGRESS.md](../PROGRESS.md).

## Phase 3 DAQ requirement mapping

The [DAQ guide](DAQ.md) documents implemented classes, concurrency, timing and
counter definitions. Existing Phase 1/2 tests remain in the regression suite.

| ID | Requirement | Test reference | Acceptance criterion |
| --- | --- | --- | --- |
| DAQ-01 | Configurable mixed sensor sampling, timestamps and sequences | Simulation.*; Acquisition.ConcurrentHandoffMatchesSynchronousSimulationWithoutLoss; Daq.ExplicitStartPauseBarrierResumeAndMixedRateBatches | Exact mixed-rate schedule and sequence order; bounded batches; Phase 2 seeded output preserved |
| DAQ-02 | Thread-safe bounded handoff and overflow | MeasurementQueue.*; Daq.RejectNewestIsBoundedAndDropsAreNotMissingSensorSamples | 2,000 distinct records from four concurrent producers; capacity enforced; reject-newest counts exact and separate from missing data |
| DAQ-03 | Lifecycle and graceful shutdown | Acquisition.StopAndDestructorJoinEvenWithoutAConsumer; Daq.ExplicitStartPauseBarrierResumeAndMixedRateBatches; Daq.StopWhilePausedOrPacingAndDestroyReadyInstance | Invalid transitions rejected; pause barrier freezes counters/time; blocked/paused/paced workers stop and join without consumers |
| DAQ-04 | Optional steady-clock pacing and actual rate | Daq.PacedSamplingExcludesPauseAndWaitsForSessionEndpoint | Exact scheduled records; active duration >= configured endpoint; paused duration frozen; aggregate rate equals total/active duration |
| DAQ-05 | Missing slots, gaps and duplicate/replayed sequences | MeasurementValidator.MissingSlotsSequenceGapsAndReplayDoNotDoubleCount; Daq.MissingAndInvalidFaultsRetainProvenanceAndExactStatistics | Zero-origin gaps and replay detected; explicit missing slots not double counted; exact fault statistics |
| DAQ-06 | Timestamps, identity, units, values and validity | MeasurementValidator.* | Reject negative/repeated/backward/off-grid time, wrong metadata/types, absent valid values and scalar/vector NaN/infinity; retain source quality and fault provenance |
| DAQ-07 | RAII, wakeups and bounded memory | MeasurementQueue.StopTokenReleasesFullProducerWithoutClosingOrDropping; MeasurementQueue.CloseReleasesWaitingConsumerAndProducer; Acquisition.*; Daq.* | Stop/pause interrupts waits, accepted records drain, queue high-watermark <= capacity; no busy waiting in implementation |

Use the focused GoogleTest filter in [DAQ.md](DAQ.md) or the complete CTest presets
below. Concurrency test success is functional evidence; no race detector or
long-duration benchmark has been run. The first new vector/GPS validator test used
a GPS fixture with a nonzero slope and failed; correcting the fixture restores the
existing sensor configuration contract. Final post-correction results are in progress.

## Commands

Run from the repository root using the existing Visual Studio installation:

```powershell
$cmake = 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe'
& $cmake --preset windows-msvc
& $cmake --build --preset windows-msvc-debug --parallel
& 'C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\ctest.exe' --preset windows-msvc-debug
& .\.venv\Scripts\python.exe -m pytest
& .\.venv\Scripts\python.exe -m compileall -q frontend
& .\.venv\Scripts\python.exe -m pip check
& .\build\windows-msvc\backend\Debug\aerotest_backend.exe
& .\.venv\Scripts\python.exe -m aerotest --smoke-test
```

The CMake generator checks the actual MSVC compiler and Windows SDK. The backend
uses `std::span` and a C++20 language-level static assertion, and includes Eigen.
The startup output reports the compiled Eigen version. GoogleTest exercises the
startup library; CTest also launches the executable itself. These checks demonstrate
dependency linkage/configuration, not numerical algorithms.

Pytest checks imports of NumPy, Pandas, PySide6 QtWidgets, PyQtGraph, and standard
library SQLite; installed package metadata; version CLI output; rejection of unknown
CLI arguments; and a subprocess Qt window/event-loop startup. The subprocess uses
`QT_QPA_PLATFORM=offscreen` with a 30-second timeout and must report a visible window
when its 250 ms event-loop timer fires. Normal Windows platform startup is tested
separately with `--smoke-test`; success is not a visual inspection claim.

No new pytest-qt dependency is needed for a process-level initialization test.
Future tests should use deterministic synthetic datasets and actual component
boundaries rather than mocking away the integration being verified.

## Phase 1 requirement mapping

| Internal ID | Requirement / specification source | Check | Expected result |
| --- | --- | --- | --- |
| INIT-01 | Existing MSVC/CMake, C++20 (§2) | Tool inventory, CMake configure, real build; language assertion | Existing MSVC x64 selected; compile and link succeed |
| INIT-02 | Modular backend/Eigen (§2, §16) | BackendStartup.* GoogleTest and CTest backend_cli_* | Startup/version exit 0; unsupported arguments exit 2; no telemetry starts |
| INIT-03 | Python environment/dependencies (§2) | Binary-only resolver, hashed install, pip check, test_required_dependency_imports | Compatible wheels, imports work, no broken package requirements |
| INIT-04 | Python GUI entry point (§15-16, Phase 1 scope) | test_qt_application_starts_and_processes_events and Windows --smoke-test | Actual Qt event loop runs and exits 0 |
| INIT-05 | Packaging and CLI | test_installed_package_version, test_application_version, test_application_rejects_unknown_arguments; compileall | Version agrees, invalid CLI rejected, syntax compiles |
| INIT-06 | Documentation and staged development (§18-19) | Review architecture/roadmap/dependencies/README/progress and Git diff | Commands and limitations documented; no Phase 2 implementation |

## Phase 2 requirement mapping

All following requirements are implemented and exercised by GoogleTest/CTest.
The Phase 1 checks above remain in the regression suite.

| Internal ID | Requirement / specification source | Test reference | Acceptance criterion |
| --- | --- | --- | --- |
| SYN-01 | Typed nine-kind channels and units (§7, §17) | Sensors.AllKindsHaveCorrectTypeUnitsIdentityAndTimestamp; Sensors.GpsFalseIsValidAndDistinctFromMissing | Correct ID/unit/type/time; false status differs from absent data |
| SYN-02 | Configurable deterministic signals (§7, §9) | Sensors.LinearSignalUsesSimulationSeconds; Sensors.VectorSignalAppliesMatrixBeforeNoise | Scalar at 1.5 s is 106; mapped vector at 2 s is (-2,5,2) |
| SYN-03 | Seeds and noise (§17) | Sensors.FixedSeedsReproduceNoiseAndFaultsExactly; DifferentSeedsProduceDifferentNoise; GaussianNoiseHasExpectedMeanAndVariance | Equal configurations reproduce exactly; different seeds differ; 20,000 noise samples meet fixed statistical tolerances |
| SYN-04 | Missing/invalid injection (§7) | Sensors.MissingAndInvalidHaveNoPayloadAndRetainFaultProvenance; ArithmeticOverflowIsObservedInvalidityWithoutInjectedFault; Simulation.FaultsStillOccupyScheduledSlots | Forced/probability-1 faults produce null payloads and distinct provenance; overflow is observed invalidity; scheduled sequence/time retained |
| SYN-05 | Validate sensor input (§17) | Sensors.RejectsInvalidConfigurations; RejectsNegativeRepeatedAndBackwardTimestamps | Bad rates/units/IDs/noise/probabilities/GPS/vector parameters and timestamp regressions throw |
| SYN-06 | Generic profile loading (§3) | Profiles.* | Valid independent profiles load; all nine channels load; malformed/oversized/deep JSON, bad types/versions/seeds/matrices/units, unknown fields and duplicate IDs fail |
| SYN-07 | Integer simulation clock/sequence (§9) | Simulation.MixedIntervalsTieOrderSequenceAndHalfOpenDuration; ValidatesRunBoundsAndAvoidsIntervalOverflow | Exact mixed-rate golden timeline, tie order and sequences; exclusive end; run bounds and INT64_MAX interval safe |
| SYN-08 | Bounded buffer and explicit overflow (§9) | MeasurementQueue.BoundedRejectNewestStatisticsAndDrainAfterClose | Newest rejected at capacity, original retained, exact counts and bounded high-watermark; close/drain idempotent |
| SYN-09 | Worker lifecycle and synchronization (§9) | MeasurementQueue.CloseReleasesWaitingConsumerAndProducer; Acquisition.* | Closure releases waiters, concurrent output equals synchronous reference, 100 stop/join cycles and consumer-free destructor complete |
| SYN-10 | Basic Eigen math (§8) | MeasurementMath.* | Norm=13, dot=12, X cross Y=Z, known matrix product; reject nonfinite/overflow |
| SYN-11 | Runnable independent backend (§16) | SimulationCli.*; backend_cli_simulation | 250 ms example gives 25 accepted/consumed slots without loss; capacities 1 and 256 yield identical JSON; bad options/files/output handled |

Test binaries accept normal GoogleTest filters. CTest presets enforce a 30-second
timeout per test. Concurrency checks are functional tests, not formal race freedom
or ThreadSanitizer evidence. MSVC build/test results and counts are in progress.

## VS Code diagnostics investigation (2026-12-21)

The Problems API returned **No errors found** before editing and on initial post-build
checks; the five reported editor entries were not exposed in this session.
No individual messages, codes or ranges were available, so their exact five causes
cannot be responsibly attributed or declared fixed.

Repository history provides relevant evidence: commit `c8bffdf` (already present on
`feature/phase-2` before this work) sets `C_Cpp.default.cppStandard` to `c++20` and
uses `_MSVC_LANG` for the MSVC language assertion, retaining `__cplusplus` elsewhere.
These address two real configuration pitfalls: IntelliSense interpreting C++20
constructs such as `std::span` in an older language mode, and MSVC's historical
`__cplusplus` value without `/Zc:__cplusplus`. The commit also provides a fallback
version macro for editor parsing; CMake supplies the actual compiled version.
Those are evidence-based explanations of the prior fix, not a reconstruction of
the five unavailable messages.

A subsequent refresh exposed two new errors at the JSON include in
`backend/src/simulation_cli.cpp`: generic include failure and cannot open
`nlohmann/json.hpp`. Both are editor configuration errors: Debug/Release compiled
the same include successfully through the CMake target dependency, while the
installed C/C++ extension had no corresponding dependency include paths (CMake
Tools is not installed). Shared `.vscode/settings.json` now specifies the verified
MSVC x64 compiler, C++20, backend/Eigen/JSON/GoogleTest paths for the existing preset,
and the CMake-supplied fixture macro for editor parsing. Configure before editor
parsing on a fresh checkout; update these paths if the preset, dependency source
override or installed MSVC toolset changes. Compiler configuration remains in CMake.
After applying the settings, the final Problems API check again reported **No errors
found**. The new include errors are resolved; the original five remain unattributed.

Actual Debug/Release compiler outcomes are recorded in progress. Environment-only
failures encountered here were sandbox denial of installed SDK/Python paths and
the task API's `No invocation context`; they were resolved by approved direct
execution. They are not demonstrated causes of the five reported Problems entries.
If entries persist in the user's UI, their diagnostic text/source/location is still
needed for per-entry attribution.

## Later requirements coverage (not executed as full features)

| Specification | Planned evidence |
| --- | --- |
| §3 aircraft profiles | Validation, CRUD/import/export round trips, dynamic channel fixtures |
| §4-5 manual/automatic tests | Seeded scenario state transitions, targets, pause/reset, scheduled faults and speed invariance |
| §6-7 instruments/sensors | Actual backend samples, per-channel units/rates, fault and health behavior, UI interactions |
| §8 mathematics | Eigen and independent NumPy golden vectors/matrices, tolerance and rank-deficiency checks |
| §9 acquisition | Sequence/timing/gap detection, queue limits/overflow, thread lifecycle and shutdown |
| §10 communication | Real TCP framing, invalid payloads, oversize frames, disconnect/reconnect, responsive GUI |
| §11 recording | SQLite constraints/transactions, recovery, exact sequence counts, CSV/JSON exports |
| §12 replay | Sample equality, timeline seeking, event jumps, speed and interval exports |
| §13 V&V | Executed requirement IDs, expected/actual results, pass/fail/not-run totals and coverage |
| §14 reports | Fixture-derived contents, statistics/graphs, export round trips and PDF inspection |
| §15-18 quality/documentation | UI resizing/readability, no ineffective controls, logging/errors, units/formulas, screenshots when available |

This is an initial traceability plan, not a completed V&V registry. Split requirements
into atomic acceptance criteria and link individual tests as each phase is implemented.

## Phase 4 requirement mapping

Run the existing CTest presets after building each configuration and `python -m pytest`
through the project venv. Python tests require the actual backend, defaulting to Debug;
set `AEROTEST_BACKEND` to the Release executable to verify that configuration. Commands,
protocol limits and diagrams are in [COMMUNICATION_PROTOCOL.md](COMMUNICATION_PROTOCOL.md).
Executed counts/results are in [PROGRESS.md](../PROGRESS.md).

| ID | Requirement | Actual test references / expected evidence |
| --- | --- | --- |
| COM-01 | Versioned NDJSON, partial/coalesced frames, bounds | Protocol.PartialAndCoalescedFramesAndLimits; Protocol.VersionEnvelopeMalformedAndDepthValidation; test_partial_coalesced_unicode_and_bounded_frames; test_reject_invalid_wire |
| COM-02 | Typed measurements, original identity/time/sequence/quality/faults | Protocol.MeasurementsPreserveTypesQualityAndCounters; test_measurement_round_trip_preserves_precision_and_types; test_null_faults_and_findings_preserved; test_end_to_end_values_equal_existing_offline_simulation |
| COM-03 | Real listener, exclusive binding, resource cleanup | CommunicationServer.BindsExclusivelyAndStopsIdempotently; test_actual_qt_demo_and_graceful_server_exit; test_server_shutdown_while_paused |
| COM-04 | Existing lifecycle, ACK correlation, metadata/statistics | test_commands_errors_partial_coalesced_messages_and_reconnection; test_actual_qt_demo_and_graceful_server_exit; demo verifies stable paused totals, accepted sample count and contiguous sequences |
| COM-05 | Malformed/unsupported/missing messages, invalid transitions and stale requests | test_reject_invalid_wire; test_sample_validation; test_commands_errors_partial_coalesced_messages_and_reconnection; test_duplicate_request_and_stale_session_are_rejected; test_server_handshake_idle_timeouts_and_version_errors |
| COM-06 | Bounded slow/disconnected clients and shutdown | test_oversized_frame_disconnect_and_listener_survives; test_slow_client_backpressure_shutdown_and_listener_recovery; test_qt_handshake_timeout_and_pending_command_shutdown; MeasurementQueue.NonblockingDrainPreservesAccounting |
| COM-07 | Async Qt, responsive event loop, reconnect without command replay | test_qt_automatic_reconnect_no_command_replay_and_event_loop; test_qt_rejects_bad_backend_and_handles_command_timeout (malformed/timeout/bad ACK parameterizations) |
| COM-08 | Future metadata/unit/value compatibility (TEL-AVI-01 transport subset) | Protocol.GenericFutureChannelsAndPressureDecimals; test_future_catalog_is_generic; test_measurement_round_trip_preserves_precision_and_types; future producers/controls remain unsupported |

All existing Phase 1-3 tests remain in the regression suite. Qt tests use actual
QCoreApplication/QtNetwork and a separate native backend, not a mocked transport.
The slow-client test verifies listener recovery after configured bounded backpressure/
send timeout; it is not a memory profiler or exhaustive load benchmark. Schema file
syntax and local references are checked separately; no JSON Schema runtime dependency
has been added. Runtime validators enforce the wire contract. No race-detector,
allocation-failure or long-duration certification is claimed.

## Phase 5 requirement mapping

The dashboard suite uses pure model tests and isolated QApplication subprocesses,
preserving existing QCoreApplication communication tests without replacing them.
Exact commands and behavior are documented in [DASHBOARD.md](DASHBOARD.md).

| ID | Requirement | Actual test / acceptance evidence |
| --- | --- | --- |
| GUI-01 | Bounded metadata-driven state, event log, stale/held quality and session reset | test_model_bounds_history_quality_and_session_reset; 1024 points/channel, 500 events, running stale versus paused held, reset clears old values/history |
| GUI-02 | Missing/invalid/boolean values, sequence observations, history time window | test_model_missing_invalid_gaps_and_history_window; false remains data, invalid values form NaN display gaps, duplicate samples do not extend histories |
| GUI-03 | Reusable desktop widgets, metadata cards/table, plot selection/manual range/auto scale, planned navigation, resize/high-DPI | test_dashboard_widgets_history_resize_and_high_dpi; isolated 1.5x Qt scale, 960 x 640 resize, vector curves, history control and disabled future modules |
| GUI-04 | Real backend telemetry and confirmed lifecycle/reconnect | test_dashboard_actual_backend_controls_and_reconnect; native backend plus actual MainWindow, queued versus confirmed controls, pause/resume/stop, stream-drained restart guard, reconnect clears session history and disconnect marks retained values stale |
| GUI-05 | Backend absence, nonblocking Qt and graceful shutdown | test_dashboard_unavailable_backend_is_responsive; retries/errors, disabled lifecycle controls, Disconnect cancels retry, event-loop ticks and window closure stops timers |

Existing tests remain unchanged. The acceptance helper treats Qt callback exceptions
as failures. Native Windows visual acceptance additionally exercised the live GUI
against the backend and captured live, compact, statistics, event-log and disconnected
layouts under the ignored build tree. These images are verification outputs, not
hardcoded application data or committed design assets. Executed results/limitations
are in [PROGRESS.md](../PROGRESS.md). No high-channel-count performance, multi-monitor
DPI transition, long-duration GUI soak or OS-level mouse-gesture certification is claimed.
