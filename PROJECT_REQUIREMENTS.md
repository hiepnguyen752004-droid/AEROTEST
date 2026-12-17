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

