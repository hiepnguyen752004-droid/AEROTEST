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
    if (closed_ || queue_.size() == capacity_) { ++stats_.rejected; return false; }
    accept(std::move(value));
    return true;
}
bool MeasurementQueue::push(Measurement value) {
    std::unique_lock lock(mutex_);
    changed_.wait(lock, [this] { return closed_ || queue_.size() < capacity_; });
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
void MeasurementQueue::close() {
    std::lock_guard lock(mutex_);
    closed_ = true;
    changed_.notify_all();
}
QueueStatistics MeasurementQueue::statistics() const {
    std::lock_guard lock(mutex_);
    return stats_;
}
Simulation::Simulation(const AircraftProfile& profile, SimulationTime duration) : duration_(duration) {
    validate_profile(profile);
    if (duration.count() <= 0 || duration > std::chrono::hours(24))
        throw std::invalid_argument("Simulation duration must be positive and <= 24 hours");
    std::uint64_t slots = 0;
    for (const auto& config : profile.sensors) {
        slots += static_cast<std::uint64_t>((duration.count() - 1) / config.interval.count() + 1);
        if (slots > 10000000) throw std::invalid_argument("Simulation exceeds 10000000 scheduled slots");
        sensors_.push_back(std::make_unique<SyntheticSensor>(config));
        due_.push_back(SimulationTime::zero());
    }
}
std::optional<Measurement> Simulation::next() {
    const auto next = std::min_element(due_.begin(), due_.end());
    if (*next >= duration_) return std::nullopt;
    const auto index = static_cast<std::size_t>(next - due_.begin());
    auto measurement = sensors_[index]->sample(*next);
    measurement.sequence = sequence_++;
    const auto interval = sensors_[index]->interval();
    // Saturate at end to avoid overflow even for INT64_MAX intervals.
    *next = interval >= duration_ - *next ? duration_ : *next + interval;
    return measurement;
}
Acquisition::Acquisition(const AircraftProfile& profile, SimulationTime duration, std::size_t capacity)
    : simulation_(profile, duration), queue_(capacity), worker_([this](std::stop_token stop) {
        try {
            while (!stop.stop_requested()) {
                auto value = simulation_.next();
                if (!value || !queue_.push(std::move(*value))) break;
            }
        } catch (...) { error_ = std::current_exception(); }
        queue_.close();
    }) {}
Acquisition::~Acquisition() { stop(); }
std::optional<Measurement> Acquisition::wait_pop() { return queue_.wait_pop(); }
void Acquisition::stop() {
    worker_.request_stop();
    queue_.close();
    if (worker_.joinable()) worker_.join();
}
void Acquisition::finish() {
    if (worker_.joinable()) worker_.join();
    if (error_) std::rethrow_exception(error_);
}
QueueStatistics Acquisition::statistics() const { return queue_.statistics(); }
}  // namespace aerotest
