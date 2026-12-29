#include "aerotest/sensor.hpp"
#include "aerotest/measurement_math.hpp"
#include <cmath>
#include <numbers>
#include <stdexcept>
#include <utility>

namespace aerotest {
void validate_sensor_config(const SensorConfig& c) {
    for (const auto& bound : {c.range_min,c.range_max,c.warning_min,c.warning_max})
        if (bound && !std::isfinite(*bound)) throw std::invalid_argument("Sensor bounds must be finite");
    if (c.range_min.has_value() != c.range_max.has_value() ||
        (c.range_min && *c.range_min >= *c.range_max)) throw std::invalid_argument("Sensor range must have increasing bounds");
    if ((c.warning_min && (!c.range_min || *c.warning_min < *c.range_min || *c.warning_min > *c.range_max)) ||
        (c.warning_max && (!c.range_max || *c.warning_max > *c.range_max || *c.warning_max < *c.range_min)) ||
        (c.warning_min && c.warning_max && *c.warning_min > *c.warning_max))
        throw std::invalid_argument("Warning thresholds must lie within the configured range");
    const int count = is_vector(c.channel.kind) ? 3 : 1;
    for (int i=0;i<count;++i)
        if ((c.range_min && c.baseline[i] < *c.range_min) || (c.range_max && c.baseline[i] > *c.range_max))
            throw std::invalid_argument("Prescribed baseline exceeds configured range");
    if (c.channel.sensor_id.empty() || c.channel.sensor_id.size() > 128 ||
        c.channel.name.empty() || c.channel.name.size() > 256)
        throw std::invalid_argument("Sensor ID/name must be nonempty and bounded");
    if (c.channel.unit != canonical_unit(c.channel.kind))
        throw std::invalid_argument("Sensor unit must match canonical kind unit");
    if (c.interval.count() <= 0) throw std::invalid_argument("Sampling interval must be positive");
    if (!c.baseline.allFinite() || !c.slope.allFinite() || !c.transform.allFinite() ||
        !std::isfinite(c.noise_stddev) || c.noise_stddev < 0)
        throw std::invalid_argument("Signal and noise parameters must be finite; noise >= 0");
    const auto& f = c.faults;
    if (!std::isfinite(f.missing_probability) || !std::isfinite(f.invalid_probability) ||
        f.missing_probability < 0 || f.invalid_probability < 0 ||
        f.missing_probability + f.invalid_probability > 1)
        throw std::invalid_argument("Fault probabilities must be nonnegative and sum to <= 1");
    if (f.forced != InjectedFault::none && f.forced != InjectedFault::missing &&
        f.forced != InjectedFault::invalid) throw std::invalid_argument("Unknown forced fault");
    if (is_vector(c.channel.kind)) {
        if (c.channel.frame != "synthetic_xyz") throw std::invalid_argument("Vector frame must be synthetic_xyz");
    } else if (!c.channel.frame.empty() || !c.baseline.tail<2>().isZero(0) ||
               !c.slope.tail<2>().isZero(0) || !c.transform.isIdentity(0)) {
        throw std::invalid_argument("Scalar/status channels cannot have vector settings");
    }
    if (c.channel.kind == SensorKind::gps_status &&
        ((c.baseline.x() != 0 && c.baseline.x() != 1) || !c.slope.isZero(0) || c.noise_stddev != 0))
        throw std::invalid_argument("GPS status is boolean; slope and noise must be zero");
}

SyntheticSensor::SyntheticSensor(SensorConfig config)
    : config_(std::move(config)), random_(config_.seed) { validate_sensor_config(config_); }
const ChannelMetadata& SyntheticSensor::channel() const noexcept { return config_.channel; }
SimulationTime SyntheticSensor::interval() const noexcept { return config_.interval; }
double SyntheticSensor::uniform() {
    // Open interval (0,1), explicit conversion avoids library distribution differences.
    return (static_cast<double>(random_()) + 0.5) / 4294967296.0;
}
double SyntheticSensor::normal() {
    const double radius = std::sqrt(-2 * std::log(uniform()));
    return radius * std::cos(2 * std::numbers::pi * uniform());
}
Measurement SyntheticSensor::sample(SimulationTime timestamp) {
    if (timestamp.count() < 0 || (last_timestamp_ && timestamp <= *last_timestamp_))
        throw std::invalid_argument("Sensor timestamps must be nonnegative and strictly increasing");
    last_timestamp_ = timestamp;
    Measurement m{config_.channel, timestamp, 0, std::nullopt, Validity::valid, config_.faults.forced};
    const double draw = uniform();
    if (m.injected_fault == InjectedFault::none) {
        if (draw < config_.faults.missing_probability) m.injected_fault = InjectedFault::missing;
        else if (draw < config_.faults.missing_probability + config_.faults.invalid_probability)
            m.injected_fault = InjectedFault::invalid;
    }
    if (m.injected_fault != InjectedFault::none) {
        m.validity = m.injected_fault == InjectedFault::missing ? Validity::missing : Validity::invalid;
        return m;
    }
    if (config_.channel.kind == SensorKind::gps_status) {
        m.value = config_.baseline.x() != 0;
        return m;
    }
    const double seconds = std::chrono::duration<double>(timestamp).count();
    Eigen::Vector3d value = config_.baseline + config_.slope * seconds;
    // Arithmetic overflow becomes observed invalidity, not an injected fault.
    if (!value.allFinite()) { m.validity = Validity::invalid; return m; }
    if (is_vector(config_.channel.kind)) {
        try { value = map_vector(config_.transform, value); }
        catch (const std::overflow_error&) { m.validity = Validity::invalid; return m; }
    }
    const int dimensions = is_vector(config_.channel.kind) ? 3 : 1;
    for (int i = 0; i < dimensions; ++i)
        if (config_.noise_stddev > 0) value[i] += config_.noise_stddev * normal();
    if (!value.allFinite()) { m.validity = Validity::invalid; return m; }
    if (is_vector(config_.channel.kind)) m.value = value;
    else m.value = value.x();
    return m;
}
}  // namespace aerotest
