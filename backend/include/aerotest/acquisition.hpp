#pragma once
#include "aerotest/profile.hpp"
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
};

// Reject-newest try_push for explicitly lossy callers; push waits for space.
// close is idempotent, wakes all waiters, and permits draining accepted records.
class MeasurementQueue {
public:
    explicit MeasurementQueue(std::size_t capacity);
    bool try_push(Measurement value);
    bool push(Measurement value);
    std::optional<Measurement> wait_pop();
    void close();
    QueueStatistics statistics() const;
private:
    void accept(Measurement value);
    const std::size_t capacity_;
    mutable std::mutex mutex_;
    std::condition_variable changed_;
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
};

// Single-use worker. Immutable validated configuration, bounded backpressure,
// cooperative stop, exception propagation and automatic joining through RAII.
class Acquisition {
public:
    Acquisition(const AircraftProfile& profile, SimulationTime duration, std::size_t capacity);
    ~Acquisition();
    Acquisition(const Acquisition&) = delete;
    Acquisition& operator=(const Acquisition&) = delete;
    std::optional<Measurement> wait_pop();
    void stop();
    void finish();  // Drain first, then join and rethrow worker errors.
    QueueStatistics statistics() const;
private:
    Simulation simulation_;
    MeasurementQueue queue_;
    std::exception_ptr error_;
    std::jthread worker_;  // Last member: all dependencies outlive the worker.
};
}  // namespace aerotest
