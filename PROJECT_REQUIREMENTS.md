# AeroTest — Flight Test Instrumentation and Telemetry Analysis System

## 1. Project Objective

Develop a professional desktop-based aerospace Flight Test Instrumentation (FTI) and Telemetry Analysis System named AeroTest.

The application must simulate aircraft instrumentation, collect synthetic sensor measurements, process engineering data, monitor aircraft conditions, detect anomalies, record flight tests, replay historical telemetry, perform verification and validation, and generate engineering reports.

The project must use both C++ and Python and meaningfully incorporate linear algebra, object-oriented programming, multithreading, database management, interprocess communication, statistics, and software engineering principles.

Do not implement a 3D flight simulator. Use a professional 2D engineering workstation interface.

## 2. Technology Requirements

- C++20 for the core backend.
- Python 3 for the graphical interface and engineering analysis.
- Eigen for C++ linear algebra.
- NumPy and Pandas for Python mathematical and statistical analysis.
- PySide6 for the desktop graphical user interface.
- PyQtGraph for interactive telemetry graphs.
- SQLite for persistent data storage.
- JSON for communication and configuration.
- CMake for compiling the C++ backend.
- GoogleTest for C++ unit testing.
- Pytest for Python testing.
- Git for version control.
- VS Code as the development environment.

Avoid unnecessary dependencies and duplicated implementations.

## 3. Aircraft Profile Management

Phase 6.1 correction (2027-01-01, supersedes the Phase 6 input/output descriptions):
profiles provide separate aircraft weight (mass), fuel capacity/nominal consumption,
rated mechanical horsepower per engine and engine RPM range, supported channels
and units. Adjustable test altitude, RPM, nullable true heading and altimeter setting
are separate from specifications and environmental wind/OAT/raw pressure settings.
Normal instrumentation exposes read-only backend airspeed, groundspeed, remaining
fuel fraction, indicated altitude and relative wind, with explicit configured-input,
recorded-measurement or derived-output metadata and read-only access. Heading must
be supplied before relative wind is available. Both heading and wind FROM-direction
use clockwise true-north degrees; independent wind-component controls are forbidden.
Aircraft Management uses the five requested specifications, engine, flight conditions,
environment and read-only output sections. Schema 3, migration, bounds, canonical
units and processing interfaces are normative in [PROFILE_MANAGEMENT.md](docs/PROFILE_MANAGEMENT.md).
Power/weight/fuel specifications do not imply a performance/fuel-burn model, and
static indicated altitude does not yet implement atmospheric/setting corrections.
Other physical processing/scenario behavior remains in its original later phase.

Phase 6 implementation (2026-12-28): aircraft JSON CRUD/import/export/duplication,
educational category presets, active backend profile application, per-profile
sensor/environment defaults and manually prescribed independent air-data channels
are implemented. The version 2 schema, units, bounds and configuration ownership are
documented in [PROFILE_MANAGEMENT.md](docs/PROFILE_MANAGEMENT.md). Existing schema 1
profiles remain supported. Phase 6 settings apply only after acquisition stops/drains;
continuous runtime targets, coordinated environmental behavior and flight scenarios
remain Phase 7. No new physical air-data/atmosphere model is implied.

Create a configurable aircraft profile management system that supports generic aircraft categories, including:

- Single-engine propeller aircraft.
- Multi-engine propeller aircraft.
- Commercial passenger aircraft.
- Regional aircraft.
- Business jets.
- Cargo aircraft.
- Helicopters.
- Research aircraft.
- Generic military aircraft profiles for non-operational instrumentation demonstrations.
- Experimental aircraft.
- User-defined aircraft.

Allow users to create, edit, duplicate, import, export, and delete aircraft profiles.

Each aircraft profile should contain:

- Aircraft name and identification number.
- Manufacturer or fictional manufacturer.
- Aircraft category.
- Engine category and number of engines.
- Supported sensor channels.
- Measurement units.
- Synthetic instrument display ranges.
- Configurable demonstration parameters.
- Sensor warning thresholds.
- Default test scenarios.

Store aircraft profiles in JSON or SQLite.

Aircraft profile information must dynamically determine which instrumentation channels appear on the dashboard.

Do not hardcode the entire application for one aircraft model.

## 4. Manual Test Mode

Implement a Manual Test Mode that allows users to control synthetic flight test conditions.

Available scenario phases:

- Ground operation.
- Takeoff.
- Climb.
- Cruise.
- Descent.
- Landing.
- Ground shutdown.

Provide controls for:

- Selecting the aircraft profile.
- Starting a test.
- Pausing and resuming a test.
- Stopping a test.
- Resetting the scenario.
- Selecting a flight phase.
- Configuring synthetic altitude targets.
- Configuring demonstration vertical speed.
- Adjusting synthetic airspeed readings.
- Adjusting engine instrument readings.
- Adjusting pitch, roll, and heading display values.
- Changing sensor noise levels.
- Injecting simulated sensor faults.
- Starting and stopping telemetry recording.
- Adding timestamped engineering notes.

Measurements must update continuously while the test is running.

Use simplified, scripted flight profiles rather than a high-fidelity aerodynamic physics engine.

When a programmed climb reaches its target altitude, transition to the configured cruise phase unless the user overrides the scenario.

Maintain consistent simulated time, timestamps, and measurement units throughout the application.

## 5. Automatic Test Mode

Implement an Automatic Test Mode that executes predefined flight test scenarios without requiring continuous user interaction.

Allow users to create and save test scenarios containing:

- Scenario name.
- Selected aircraft profile.
- Description.
- Sequence of test phases.
- Duration of each phase.
- Synthetic measurement targets.
- Scheduled sensor fault events.
- Expected validation results.
- Recording preferences.

Include example scenarios:

- Normal simulated flight.
- Engine instrumentation anomaly test.
- GPS measurement interruption test.
- Sensor noise test.
- Missing telemetry test.
- Instrument calibration test.
- Data consistency test.
- Communication interruption test.

The automatic scenario engine must:

- Execute test phases in sequence.
- Update the simulated sensor measurements.
- Record telemetry automatically.
- Inject configured sensor faults.
- Detect and record abnormal measurements.
- Evaluate predefined test requirements.
- Generate a test summary when completed.

Support simulation playback speeds of 0.5x, 1x, 2x, 5x, and 10x.

Allow users to pause, resume, or terminate an automatic test.

## 6. Live Dashboard

Create a professional aerospace engineering dashboard using a dark theme.

Display applicable synthetic measurements:

- Altitude.
- Airspeed.
- Vertical speed.
- Heading.
- Pitch.
- Roll.
- Engine RPM.
- Engine temperature.
- Oil temperature.
- Oil pressure.
- Fuel level.
- Battery voltage.
- Atmospheric pressure.
- Accelerometer X, Y, and Z measurements.
- Gyroscope measurements.
- GPS measurement status.
- Sensor communication status.

Include:

- 2D artificial horizon.
- Heading indicator.
- Altitude indicator.
- Airspeed indicator.
- Engine instrumentation gauges.
- Vertical speed indicator.
- Real-time telemetry graphs.
- Sensor health indicators.
- Active warning messages.
- Current flight phase.
- Test elapsed time.
- Backend connection status.
- Data recording status.
- Current sampling rate.
- Received and missing telemetry counters.

The dashboard must update from actual backend-generated messages rather than hardcoded frontend values.

Allow users to select which telemetry channels appear on graphs.

Provide graph zooming, panning, measurement cursors, and configurable time windows.

## 7. Sensor Management

Create a dedicated Sensor Management page.

Support simulated sensor categories:

- GPS.
- Accelerometer.
- Gyroscope.
- Magnetometer.
- Altimeter.
- Airspeed sensor.
- Temperature sensor.
- Pressure sensor.
- Engine RPM sensor.
- Fuel sensor.
- Vibration sensor.
- Electrical voltage sensor.

Each simulated sensor should have:

- Unique sensor ID.
- Sensor name.
- Sensor category.
- Measurement units.
- Current measurement.
- Configured sampling rate.
- Calibration parameters.
- Noise settings.
- Operational status.
- Last received timestamp.
- Configurable validation limits.

Allow users to enable, disable, configure, and inspect individual simulated sensors.

Support synthetic fault conditions:

- Disconnected sensor.
- Frozen measurement.
- Missing data.
- Excessive noise.
- Measurement drift.
- Out-of-range measurement.
- Invalid data.
- Delayed telemetry.
- Incorrect timestamp.

Clearly distinguish simulated fault injection from detected validation results.

## 8. Linear Algebra and Mathematical Processing

The application must meaningfully use linear algebra in its C++ backend and Python analysis modules.

Use Eigen in C++ to implement:

- Vector operations.
- Matrix operations.
- Matrix multiplication.
- Vector magnitudes.
- Dot products.
- Cross products.
- Educational coordinate transformations.
- Sensor measurement projections.
- Covariance matrix calculations.
- Least-squares calibration of synthetic sensor datasets.
- Measurement residual calculations.

Use NumPy in Python for independent mathematical validation and offline analysis.

Include a mathematical analysis page that displays:

- Raw measurement vectors.
- Processed measurement vectors.
- Calibration matrices.
- Covariance matrices.
- Measurement magnitudes.
- Statistical summaries.
- Before-and-after calibration comparisons.

Document the mathematical formulas, their purpose, input units, and assumptions.

Include automated tests to verify mathematical results against known reference values.



## 9. Data Acquisition System

Implement the data acquisition system in C++.

Responsibilities:

- Generate synthetic sensor measurements.
- Collect measurements from multiple simulated sensors.
- Assign timestamps.
- Track measurement sequence numbers.
- Validate incoming data.
- Detect missing samples.
- Maintain thread-safe measurement buffers.
- Process measurement batches.
- Track data acquisition statistics.
- Forward telemetry to the Python frontend.

Use appropriate C++ data structures and concurrency mechanisms:

- std::vector.
- std::unordered_map.
- std::queue.
- std::thread.
- std::mutex.
- std::condition_variable.
- std::atomic.
- Smart pointers.
- RAII.

Prevent race conditions and unnecessary CPU utilization.

Implement graceful startup and shutdown.

## 10. C++ and Python Communication

Implement a local communication layer between the C++ backend and Python frontend.

Use localhost-only TCP communication with newline-delimited JSON messages, or another clearly documented local IPC mechanism.

Support:

- Telemetry messages.
- Test commands.
- Scenario configuration.
- Aircraft profile selection.
- Sensor configuration.
- Fault injection commands.
- Recording commands.
- Warning notifications.
- Connection status messages.
- Error responses.

Define and document a consistent message schema.

Implement connection recovery, invalid message handling, and graceful disconnection.

The Python frontend must remain responsive if the C++ backend disconnects.

Never block the graphical interface while waiting for backend responses.

Phase 4 implementation (2026-12-24): the local server, widget-independent asynchronous
Qt client, versioned telemetry/catalog/command protocol and acquisition lifecycle
integration are implemented. The normative current contract, bounds, class relationships,
commands and test evidence are documented in [COMMUNICATION_PROTOCOL.md](docs/COMMUNICATION_PROTOCOL.md).
Scenario, profile-editing, environment, fault-injection and recording commands remain
later-phase capabilities; unsupported commands are explicitly rejected. Phase 5 owns
dashboard integration. See [PROGRESS.md](PROGRESS.md) for executed verification.

## 11. Flight Data Recording

Implement persistent flight test recording using SQLite.

Store:

- Aircraft profiles.
- Test scenarios.
- Flight test sessions.
- Sensor measurements.
- Telemetry timestamps.
- Flight phase information.
- Warning events.
- Injected faults.
- Validation results.
- Engineering notes.

Allow users to search and filter previous tests by date, aircraft, scenario, and test result.

Support CSV and JSON export.

Use database transactions and appropriate indexes.

Avoid duplicate records and handle interrupted test sessions safely.

## 12. Flight Replay

Create a Flight Replay page.

Allow users to:

- Select a previously recorded flight test.
- Play, pause, and stop replay.
- Adjust playback speed.
- Move forward or backward through recorded measurements.
- Seek to a particular timestamp.
- Jump directly to recorded warning events.
- Inspect sensor measurements at a selected time.
- Compare different telemetry channels.
- Export selected measurement intervals.

Display a timeline containing test phases, injected faults, warnings, and engineering notes.

Replay must use recorded telemetry from the database rather than generating new random measurements.

Clearly label replay mode to distinguish it from an active simulated test.

## 13. Verification and Validation

Create a Verification and Validation page for software and synthetic instrumentation testing.

Each test requirement must contain:

- Requirement ID.
- Requirement description.
- Test procedure.
- Expected result.
- Actual result.
- Pass or fail status.
- Execution timestamp.

Support automated verification of:

- Sensor sampling consistency.
- Timestamp ordering.
- Missing measurement detection.
- Invalid data handling.
- Mathematical calculation accuracy.
- Sensor calibration accuracy on synthetic datasets.
- Communication reliability.
- Database recording accuracy.
- Scenario phase transitions.
- Fault detection.
- Flight replay accuracy.
- Backend disconnection handling.

Display:

- Total tests executed.
- Passed tests.
- Failed tests.
- Tests not executed.
- Test execution duration.
- Requirements coverage.
- Failure details.

Implement a requirements traceability matrix connecting software requirements to test cases.

Use GoogleTest for C++ unit tests and Pytest for Python unit tests.

Include integration tests covering communication between the C++ backend, Python frontend, and SQLite database.

## 14. Engineering Reports

Create an Engineering Reports page.

Generate reports containing:

- Project and test identification.
- Aircraft profile.
- Test scenario description.
- Test start and end times.
- Test duration.
- Sensor configuration.
- Telemetry acquisition statistics.
- Minimum, maximum, average, and standard deviation of measurements.
- Detected anomalies.
- Injected fault events.
- Telemetry graphs.
- Verification and validation results.
- Engineering notes.
- Test limitations.
- Overall test result.

Allow reports to be exported in HTML, PDF, CSV, and JSON where appropriate.

Reports must distinguish synthetic flight measurements from real-world aircraft data.

## 15. User Interface Requirements

Create a consistent professional 2D desktop interface.

Include a left navigation sidebar with:

1. Live Dashboard.
2. Aircraft Management.
3. Manual Test Mode.
4. Automatic Test Mode.
5. Sensor Management.
6. Telemetry Analysis.
7. Mathematical Analysis.
8. Flight Replay.
9. Verification and Validation.
10. Engineering Reports.
11. Settings.

Include a top status bar showing the selected aircraft, active test, backend status, and recording status.

Include a bottom status bar showing application version, telemetry statistics, and system messages.

Use a dark navy or charcoal theme with readable typography, engineering-style charts, and clearly distinguishable warning colors.

Support resizing the application window.

Avoid decorative elements that reduce readability.

All buttons, menus, controls, graphs, and navigation pages must have working functionality. Do not create placeholder buttons and claim they are implemented.

## 16. Software Architecture

Separate the system into independent modules:

- Aircraft configuration.
- Scenario management.
- Sensor simulation.
- Data acquisition.
- Mathematical processing.
- Data validation.
- Telemetry communication.
- Data recording.
- Python graphical interface.
- Statistical analysis.
- Flight replay.
- Automated testing.
- Report generation.

Use object-oriented programming, encapsulation, composition, and appropriate interfaces.

Use inheritance only where a genuine shared abstraction exists, such as a common simulated sensor interface.

Apply separation of concerns and avoid placing all functionality in main.cpp or one Python file.

## 17. Software Quality Requirements

- Use meaningful class, variable, and function names.
- Add useful comments explaining engineering assumptions and complex mathematics.
- Handle exceptions and invalid input.
- Use consistent measurement units.
- Document unit conversions.
- Avoid memory leaks.
- Avoid unnecessary global variables.
- Use thread-safe communication.
- Use modular and reusable code.
- Implement structured logging.
- Maintain reproducible synthetic test scenarios using configurable random seeds.
- Clearly document simulation limitations.

## 18. Documentation

Create a README.md containing:

- Project overview.
- Features.
- Architecture diagram.
- Technology stack.
- Installation instructions.
- C++ build instructions.
- Python environment setup.
- Application startup instructions.
- Testing instructions.
- Mathematical concepts.
- Communication protocol.
- Database architecture.
- User interface screenshots when available.
- Known limitations.

Create additional documentation covering software requirements, system design, mathematical formulas, testing procedures, and requirements traceability.

## 19. Development Instructions for Codex

Before writing code, inspect the existing workspace and create a development plan.

Implement the project incrementally.

Start with a working C++ sensor simulation backend and a basic Python dashboard.

Verify that the C++ and Python applications communicate correctly before adding advanced features.

Do not duplicate existing classes or create separate replacement implementations without justification.

Keep the original architecture consistent as the project grows.

After completing each module:

- Compile the C++ code.
- Run applicable automated tests.
- Check Python syntax and imports.
- Verify integration with existing modules.
- Fix discovered errors.
- Update the documentation.
- Summarize implemented features and remaining limitations.

Do not report a feature as completed unless its implementation has been verified.

If compilation or testing cannot be performed, explicitly report that limitation.

## 20. Additional Synthetic Aviation Instrumentation and Environment

Phase 6 status (2026-12-28): independent manually prescribed IAS/TAS/groundspeed,
wind, OAT, pressure, integer-hundredth altimeter settings and fixed gust indication
are configurable and transmitted by the existing backend. This implements static
configuration/presentation only. The calculated/coordinated behaviors and instrument
suite described below retain their Phase 7/later ownership; no physical coupling
or validated atmospheric solution is claimed. The current Phase 6 task explicitly
authorizes these configuration extensions beyond the earlier documentation-only work.

Status: aviation models and interactive instruments remain requirements/design only
(2026-12-24). Phase 4 has implemented and tested generic transport capacity for future
channels, metadata and capabilities; this does not verify their physical calculations.
These requirements extend Sections 3-8 and 10-14 within the existing phased project.
Preserve the completed sensor simulation, acquisition system, OOP interfaces, and
automated tests. Do not restart or renumber the development phases. All calculations
and instruments use synthetic telemetry and offline data; no operational navigation,
aircraft control, hardware integration, or high-fidelity flight dynamics is required.

### 20.1 Aircraft attitude (ATT-01)

Support pitch, roll (bank angle), yaw, aircraft heading, vertical speed, and ground
track as distinct, explicitly named channels. Roll and bank are two names for one
quantity, not duplicate sensors. Document angle signs, reference frames, wrap rules,
and heading reference. Yaw is an orientation angle; heading is the direction of the
aircraft nose; ground track is the direction of horizontal ground velocity.

Provide configurable synthetic attitude targets, time histories, rates, noise, and
faults through existing profile/sensor/scenario mechanisms. Vertical speed is positive
upward and refers to simulated physical altitude, independent of altimeter setting.
Invalid or missing attitude must propagate quality flags to dependent instruments.

### 20.2 Atmospheric conditions (ENV-01)

Support wind direction in degrees (meteorological direction **from** which it blows),
wind speed in knots, configurable deterministic gust magnitude/direction/time history,
outside air temperature, local static atmospheric pressure, and relative humidity.
Distinguish mean wind from instantaneous gust-adjusted wind. Wind and headings use
the same documented true-north reference in the initial simplified model.

Provide an International Standard Atmosphere (ISA) preset, with sea-level pressure
101325 Pa (1013.25 hPa), temperature 288.15 K (15 degrees C), a documented lapse
rate and model altitude range, dry air, and zero wind/gusts. Zero wind and humidity
are explicit scenario defaults, not quantities prescribed by ISA. Allow nonstandard
temperature, pressure, humidity, wind, and gust settings with validated units/ranges.
Keep the local pressure sample, atmospheric profile reference pressure, and selected
altimeter setting distinct. Use an explicit precedence rule for prescribed local
conditions versus atmosphere-derived conditions; never silently overwrite either.

### 20.3 Adjustable altimeter (ALT-01, ALT-02)

- ALT-01: Provide an interactive 2D simulated altimeter with editable pressure
  settings in inHg and hPa. Support exact 0.01 inHg control steps, including 29.92,
  29.95, and 30.05 inHg; use an integer step representation or equivalent decimal
  handling to prevent accumulated binary floating-point step errors. Document hPa
  entry resolution, conversion/rounding, and configurable supported setting range.
- ALT-02: Display separately labeled indicated altitude, pressure altitude, density
  altitude, and simulated actual altitude, with units and validity. Actual altitude is
  the scenario's physical altitude above the defined mean-sea-level datum. Indicated
  altitude uses local static pressure and the user-selected setting; pressure altitude
  uses the exact ISA reference 101325 Pa; density altitude uses local pressure,
  temperature, and documented humidity treatment. 29.92 inHg is a rounded standard
  display setting, not an exact replacement for 101325 Pa in calculations.

Changing the setting must change only the indicated altitude and setting-dependent
display state. It must not change physical altitude, local atmospheric conditions,
pressure altitude, density altitude, or physical vertical speed. Preserve local
conditions and the applied setting separately in telemetry and recorded events.
The GUI sends a setting command and displays acknowledged backend state; it must
not modify scenario altitude to make the instrument agree with a desired reading.

### 20.4 Air data (AIR-01)

Support indicated airspeed (IAS), true airspeed (TAS), groundspeed, signed headwind
and tailwind components, signed crosswind components, and ground track. State the
axes and signs: a positive headwind component opposes heading, a tailwind is its
negative, and positive crosswind blows toward the aircraft's right. Display labels
must make negative components understandable rather than treating them as invalid.

Use vector addition of synthetic air-relative velocity and instantaneous wind to
derive ground velocity; heading and track must be able to differ. Distinguish
horizontal groundspeed from total 3D airspeed. Define how pitch and the configured
air-relative velocity relate; do not infer flight-path angle from pitch without an
explicit simplifying assumption. For the initial low-speed ideal instrument model,
document the IAS/TAS density correction, assumed zero instrument/position error,
and exclusion of compressibility. Do not treat IAS, TAS, and groundspeed as synonyms.
Track is unavailable below a documented near-zero horizontal ground-speed threshold.

### 20.5 Mathematics and verification (MATH-AVI-01)

Implement shared production calculations in C++20 using Eigen for rotations,
vectors, projections, and wind components, plus atmospheric and air-data functions.
Use NumPy for independent offline reference calculations, not a second live GUI
calculation engine. Document formulas, constants, input/output units, coordinate
frames, valid ranges, numerical tolerances, assumptions, and failure behavior as
specified in the [architecture](docs/ARCHITECTURE.md#aviation-mathematical-design).

Required acceptance cases include angle wrapping and rotation invariants; cardinal,
head/tail/cross and calm winds; deterministic gusts; zero ground velocity; ISA
reference values and humidity limits; altitude/density inverse consistency; invalid
or missing inputs; and exact pressure-setting steps and conversions. At fixed
physical altitude and atmosphere, increasing the setting from 29.92 to 29.95 to
30.05 inHg must increase indicated altitude and leave all ALT-02 invariants unchanged.
Numeric tolerances and independent reference fixtures must be approved by tests
before any calculation is described as verified. Preserve existing regression tests.

### 20.6 Interactive 2D instruments (INST-01)

Provide a backend-driven artificial horizon, heading indicator, adjustable altimeter,
airspeed indicator, vertical speed indicator, turn coordinator, and engine instruments.
Show reference units/ranges, invalid/stale state, and applicable profile channels.
Use existing engine channels and sensor abstractions. The turn coordinator uses
documented synthetic turn-rate and slip/skid inputs; do not assume roll alone proves
a coordinated turn. Instrument presentation may be simplified and must be labeled
accordingly. All offered controls must work; no fabricated readings or fake controls.

### 20.7 Integration and phased delivery (TEL-AVI-01, DATA-AVI-01)

- TEL-AVI-01: Phase 4 versioned communication schemas must accommodate future
  attitude, atmosphere, air data, derived altitudes, altimeter setting, turn-rate,
  and slip/skid telemetry. Define channel semantics, units, frames, quality,
  provenance, simulation timestamps, correlation, configuration revision, and
  capability/version negotiation. Reserve validated command/configuration contracts
  for future environment, attitude, and pressure-setting controls. Unsupported
  features must be explicitly rejected until their owning phase is implemented.
- DATA-AVI-01: Recording, replay, analysis, V&V, and reports must preserve physical
  state, atmospheric inputs, derived values, model/version/seed provenance, and
  applied setting changes at their simulation times. Replay must reproduce the
  recorded instrument state without regeneration or applying today's pressure setting.

Phase ownership and proposed test references are in the
[existing roadmap](docs/ROADMAP.md#aviation-extension-allocation-planned).
The original requirements update authorized documentation only. Subsequent explicit
Phase 4 authorization covers communication implementation; it does not authorize
later-phase models/instruments or automatic commits/merges.

