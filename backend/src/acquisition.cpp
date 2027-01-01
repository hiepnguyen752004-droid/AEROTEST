#include "aerotest/acquisition.hpp"
#include <algorithm>
#include <stdexcept>
#include <utility>

namespace aerotest {
MeasurementQueue::MeasurementQueue(std::size_t capacity) : capacity_(capacity) {
    if (capacity == 0 || capacity > 1000000) throw std::invalid_argument("Queue capacity must be 1..1000000");
}
void MeasurementQueue::accept(Measurement value) {
    queue_.push_back(std::move(value));
    ++stats_.accepted;
    stats_.high_watermark = std::max(stats_.high_watermark, queue_.size());
    changed_.notify_all();
}
bool MeasurementQueue::try_push(Measurement value) {
    std::lock_guard lock(mutex_);
    if (closed_ || queue_.size() == capacity_) {
        ++stats_.rejected;
        if (!closed_) ++stats_.dropped;
        return false;
    }
    accept(std::move(value));
    return true;
}
bool MeasurementQueue::push(Measurement value) {
    return push(std::move(value), {});
}
bool MeasurementQueue::push(Measurement value, std::stop_token stop) {
    std::unique_lock lock(mutex_);
    if (!changed_.wait(lock, stop, [this] { return closed_ || queue_.size() < capacity_; }) ||
        stop.stop_requested()) return false;
    if (closed_) { ++stats_.rejected; return false; }
    accept(std::move(value));
    return true;
}
std::optional<Measurement> MeasurementQueue::wait_pop() {
    std::unique_lock lock(mutex_);
    changed_.wait(lock, [this] { return closed_ || !queue_.empty(); });
    if (queue_.empty()) return std::nullopt;
    auto result = std::move(queue_.front());
    queue_.pop_front();
    ++stats_.consumed;
    changed_.notify_all();
    return result;
}
std::optional<Measurement> MeasurementQueue::try_pop() {
    std::lock_guard lock(mutex_);
    if (queue_.empty()) return std::nullopt;
    auto result = std::move(queue_.front());
    queue_.pop_front();
    ++stats_.consumed;
    changed_.notify_all();
    return result;
}
void MeasurementQueue::close() {
    std::lock_guard lock(mutex_);
    closed_ = true;
    changed_.notify_all();
}
QueueStatistics MeasurementQueue::statistics() const {
    std::lock_guard lock(mutex_);
    auto result = stats_;
    result.size = queue_.size();
    result.capacity = capacity_;
    return result;
}
Simulation::Simulation(const AircraftProfile& profile, SimulationTime duration) : duration_(duration), instrumentation_(profile) {
    validate_profile(profile);
    if (duration.count() <= 0 || duration > std::chrono::hours(24))
        throw std::invalid_argument("Simulation duration must be positive and <= 24 hours");
    std::uint64_t slots = 0;
    for (const auto& config : profile.sensors) {
        if (!config.enabled) continue;
        slots += static_cast<std::uint64_t>((duration.count() - 1) / config.interval.count() + 1);
        if (slots > 10000000) throw std::invalid_argument("Simulation exceeds 10000000 scheduled slots");
        auto instrument = config;
        instrument.channel = instrumentation_metadata(profile, config.channel);
        sensors_.push_back(std::make_unique<SyntheticSensor>(instrument));
        due_.push_back(SimulationTime::zero());
    }
}
std::optional<Measurement> Simulation::next() {
    if (due_.empty()) return std::nullopt;
    const auto next = std::min_element(due_.begin(), due_.end());
    if (*next >= duration_) return std::nullopt;
    const auto index = static_cast<std::size_t>(next - due_.begin());
    auto measurement = sensors_[index]->sample(*next);
    instrumentation_.process(measurement);
    measurement.sequence = sequence_++;
    const auto interval = sensors_[index]->interval();
    // Saturate at end to avoid overflow even for INT64_MAX intervals.
    *next = interval >= duration_ - *next ? duration_ : *next + interval;
    return measurement;
}
Acquisition::Acquisition(const AircraftProfile& profile, AcquisitionOptions options)
    : options_(options), simulation_(profile, options.duration), validator_(profile), queue_(options.capacity) {
    if (options.overflow != BufferOverflowPolicy::block && options.overflow != BufferOverflowPolicy::reject_newest)
        throw std::invalid_argument("Unknown buffer overflow policy");
}
Acquisition::Acquisition(const AircraftProfile& profile, SimulationTime duration, std::size_t capacity)
    : Acquisition(profile, AcquisitionOptions{duration, capacity}) { start(); }
Acquisition::~Acquisition() { stop(); }
std::optional<Measurement> Acquisition::wait_pop() { return queue_.wait_pop(); }
std::optional<Measurement> Acquisition::try_pop() { return queue_.try_pop(); }
std::vector<Measurement> Acquisition::wait_batch(std::size_t maximum) {
    if (maximum == 0 || maximum > 1000000) throw std::invalid_argument("Batch size must be 1..1000000");
    std::vector<Measurement> batch;
    batch.reserve(maximum);
    while (batch.size() < maximum) {
        auto m = wait_pop();
        if (!m) break;
        batch.push_back(std::move(*m));
    }
    return batch;
}
void Acquisition::start() {
    std::lock_guard lock(mutex_);
    if (state_ != AcquisitionState::ready) throw std::logic_error("Acquisition can only start once");
    resumed_at_ = Clock::now();
    state_ = AcquisitionState::running;
    try { worker_ = std::jthread([this](std::stop_token stop) { produce(stop); }); }
    catch (...) { state_ = AcquisitionState::ready; throw; }
}
Acquisition::Clock::duration Acquisition::active_time(Clock::time_point now) const {
    return elapsed_ + (state_ == AcquisitionState::running ? now - resumed_at_ : Clock::duration::zero());
}
void Acquisition::produce(std::stop_token stop) {
    std::optional<Measurement> pending;
    try {
        while (true) {
            std::unique_lock lock(mutex_);
            if (state_ == AcquisitionState::paused) {
                pause_acknowledged_ = true;
                changed_.notify_all();
                changed_.wait(lock, [this, &stop] { return stop.stop_requested() || state_ != AcquisitionState::paused; });
            }
            if (stop.stop_requested()) break;
            if (!pending) {
                pending = simulation_.next();
                if (pending) validator_.validate(*pending);
            }
            // Wait through the half-open session endpoint in paced mode.
            const auto due = pending ? pending->timestamp : options_.duration;
            const auto active = active_time(Clock::now());
            if (options_.paced && active < due) {
                changed_.wait_until(lock, Clock::now() + (due - active),
                    [this, &stop] { return stop.stop_requested() || state_ != AcquisitionState::running; });
                continue;
            }
            if (!pending) {
                elapsed_ = active_time(Clock::now());
                state_ = AcquisitionState::completed;
                break;
            }
            const auto token = handoff_stop_.get_token();
            lock.unlock();
            // A paused full-buffer producer retains its pending record for resume.
            // Only this producer owns validation state and the pending measurement.
            const bool accepted = options_.overflow == BufferOverflowPolicy::block ?
                queue_.push(*pending, token) : queue_.try_push(*pending);
            lock.lock();
            if (!accepted && options_.overflow == BufferOverflowPolicy::block) {
                if (stop.stop_requested()) break;
                continue;
            }
            // Validation precedes buffering; overflow is counted separately from gaps.
            ++stats_.total;
            if (pending->validity == Validity::valid) ++stats_.valid;
            else ++stats_.invalid;
            stats_.missing += pending->findings.missing_before + (pending->validity == Validity::missing ? 1 : 0);
            if (pending->findings.duplicate_sequence) ++stats_.duplicates;
            stats_.simulation_duration = pending->timestamp;
            pending.reset();
        }
    } catch (...) {
        std::lock_guard lock(mutex_);
        elapsed_ = active_time(Clock::now());
        error_ = std::current_exception();
        state_ = AcquisitionState::failed;
    }
    queue_.close();
    changed_.notify_all();
}
void Acquisition::pause() {
    std::unique_lock lock(mutex_);
    if (state_ == AcquisitionState::paused) return;
    if (state_ != AcquisitionState::running) throw std::logic_error("Only running acquisition can pause");
    elapsed_ = active_time(Clock::now());
    state_ = AcquisitionState::paused;
    pause_acknowledged_ = false;
    handoff_stop_.request_stop();
    changed_.notify_all();
    changed_.wait(lock, [this] { return pause_acknowledged_ || state_ != AcquisitionState::paused; });
}
void Acquisition::resume() {
    std::lock_guard lock(mutex_);
    if (state_ == AcquisitionState::running) return;
    if (state_ != AcquisitionState::paused) throw std::logic_error("Only paused acquisition can resume");
    handoff_stop_ = std::stop_source{};
    resumed_at_ = Clock::now();
    state_ = AcquisitionState::running;
    changed_.notify_all();
}
void Acquisition::stop() {
    {
        std::lock_guard lock(mutex_);
        worker_.request_stop();
        handoff_stop_.request_stop();
        elapsed_ = active_time(Clock::now());
        if (state_ != AcquisitionState::completed && state_ != AcquisitionState::failed)
            state_ = AcquisitionState::stopped;
        changed_.notify_all();
    }
    if (worker_.joinable()) worker_.join();
    queue_.close();
}
void Acquisition::finish() {
    {
        std::lock_guard lock(mutex_);
        if (state_ == AcquisitionState::ready || state_ == AcquisitionState::paused)
            throw std::logic_error("Start/resume or stop acquisition before finish");
    }
    if (worker_.joinable()) worker_.join();
    if (error_) std::rethrow_exception(error_);
}
QueueStatistics Acquisition::statistics() const { return queue_.statistics(); }
AcquisitionState Acquisition::state() const { std::lock_guard lock(mutex_); return state_; }
AcquisitionStatistics Acquisition::acquisition_statistics() const {
    std::lock_guard lock(mutex_);
    auto result = stats_;
    result.buffer = queue_.statistics();
    result.dropped = result.buffer.dropped;
    result.buffer_utilization = static_cast<double>(result.buffer.size) / static_cast<double>(result.buffer.capacity);
    result.duration_seconds = std::chrono::duration<double>(active_time(Clock::now())).count();
    if (result.duration_seconds > 0)
        result.actual_sampling_frequency_hz = static_cast<double>(result.total) / result.duration_seconds;
    return result;
}
}  // namespace aerotest
