#pragma once
#include "aerotest/profile.hpp"
#include "aerotest/measurement_validator.hpp"
#include "aerotest/instrumentation.hpp"
#include <condition_variable>
#include <deque>
#include <exception>
#include <memory>
#include <mutex>
#include <thread>

namespace aerotest {
struct QueueStatistics {
    std::uint64_t accepted{};
    std::uint64_t consumed{};
    std::uint64_t rejected{};
    std::size_t high_watermark{};
    std::size_t size{};
    std::size_t capacity{};
    std::uint64_t dropped{};  // Full-buffer rejection only, not closed/cancelled calls.
};

// Reject-newest try_push for explicitly lossy callers; push waits for space.
// close is idempotent, wakes all waiters, and permits draining accepted records.
class MeasurementQueue {
public:
    explicit MeasurementQueue(std::size_t capacity);
    bool try_push(Measurement value);
    bool push(Measurement value);
    bool push(Measurement value, std::stop_token stop);
    std::optional<Measurement> wait_pop();
    std::optional<Measurement> try_pop(); // Nonblocking drain for transport batches.
    void close();
    QueueStatistics statistics() const;
private:
    void accept(Measurement value);
    const std::size_t capacity_;
    mutable std::mutex mutex_;
    std::condition_variable_any changed_;
    std::deque<Measurement> queue_;
    bool closed_{};
    QueueStatistics stats_;
};

// Integer event clock: [0,duration), ties in profile order. No wall-clock pacing.
class Simulation {
public:
    Simulation(const AircraftProfile& profile, SimulationTime duration);
    std::optional<Measurement> next();
private:
    std::vector<std::unique_ptr<ISimulatedSensor>> sensors_;
    std::vector<SimulationTime> due_;
    SimulationTime duration_;
    std::uint64_t sequence_{};
    InstrumentationProcessor instrumentation_;
};

enum class AcquisitionState { ready, running, paused, stopped, completed, failed };
enum class BufferOverflowPolicy { block, reject_newest };
struct AcquisitionOptions {
    SimulationTime duration{std::chrono::seconds(1)};
    std::size_t capacity{256};
    BufferOverflowPolicy overflow{BufferOverflowPolicy::block};
    bool paced{};  // Optional 1x steady-clock pacing; default is deterministic offline.
};
struct AcquisitionStatistics {
    std::uint64_t total{};  // Includes explicit missing and overflow-dropped records.
    std::uint64_t valid{};
    std::uint64_t invalid{};  // Includes explicit missing records.
    std::uint64_t missing{};  // Explicit missing records plus sequence gaps.
    std::uint64_t duplicates{};
    std::uint64_t dropped{};
    QueueStatistics buffer;
    double buffer_utilization{};
    double actual_sampling_frequency_hz{};  // Aggregate collected slots / active seconds.
    double duration_seconds{};  // Steady-clock active time; excludes pauses.
    SimulationTime simulation_duration{};
};

// DAQ manager: one producer, caller-owned consumers, immutable per-session profile.
// Lifecycle calls have one controlling owner; consumers/statistics are thread-safe.
// Single session per instance. finish() requires draining first; stop() needs no consumer.
class Acquisition {
public:
    Acquisition(const AircraftProfile& profile, AcquisitionOptions options); // Explicit start.
    Acquisition(const AircraftProfile& profile, SimulationTime duration, std::size_t capacity);
    ~Acquisition();
    Acquisition(const Acquisition&) = delete;
    Acquisition& operator=(const Acquisition&) = delete;
    std::optional<Measurement> wait_pop();
    std::optional<Measurement> try_pop();
    std::vector<Measurement> wait_batch(std::size_t maximum);
    void start();
    void pause();  // Barrier: no more generation/collection until resume.
    void resume();
    void stop();
    void finish();  // Drain first, then join and rethrow worker errors.
    QueueStatistics statistics() const;
    AcquisitionStatistics acquisition_statistics() const;
    AcquisitionState state() const;
private:
    using Clock = std::chrono::steady_clock;
    void produce(std::stop_token stop);
    Clock::duration active_time(Clock::time_point now) const;
    const AcquisitionOptions options_;
    Simulation simulation_;
    MeasurementValidator validator_;
    MeasurementQueue queue_;
    mutable std::mutex mutex_;
    std::condition_variable changed_;
    AcquisitionState state_{AcquisitionState::ready};
    AcquisitionStatistics stats_;
    Clock::time_point resumed_at_{};
    Clock::duration elapsed_{};
    bool pause_acknowledged_{};
    std::stop_source handoff_stop_;
    std::exception_ptr error_;
    std::jthread worker_;  // Last member: all dependencies outlive the worker.
};
}  // namespace aerotest
