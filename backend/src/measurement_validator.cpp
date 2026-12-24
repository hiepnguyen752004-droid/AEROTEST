#include "aerotest/measurement_validator.hpp"
#include <cmath>

namespace aerotest {
MeasurementValidator::MeasurementValidator(const AircraftProfile& profile) {
    validate_profile(profile);
    for (const auto& c : profile.sensors) channels_.emplace(c.channel.sensor_id, ChannelState{c, {}});
}
ValidationFindings MeasurementValidator::validate(Measurement& m) {
    ValidationFindings f;
    if (!m.source_validity) m.source_validity = m.validity;
    if (last_sequence_) {
        f.duplicate_sequence = m.sequence <= *last_sequence_;
        if (!f.duplicate_sequence) f.missing_before = m.sequence - *last_sequence_ - 1;
    } else f.missing_before = m.sequence;
    if (!last_sequence_ || m.sequence > *last_sequence_) last_sequence_ = m.sequence;
    f.invalid_timestamp = m.timestamp.count() < 0 ||
        (last_timestamp_ && m.timestamp < *last_timestamp_);
    const auto found = channels_.find(m.channel.sensor_id);
    f.unknown_sensor = found == channels_.end();
    if (!f.unknown_sensor) {
        auto& state = found->second;
        const auto& c = state.config.channel;
        f.invalid_metadata = m.channel.kind != c.kind || m.channel.unit != c.unit ||
                             m.channel.frame != c.frame || m.channel.name != c.name;
        f.invalid_timestamp = f.invalid_timestamp || (state.last && m.timestamp <= *state.last) ||
            m.timestamp.count() % state.config.interval.count() != 0;
        if (!f.invalid_timestamp && !f.duplicate_sequence) state.last = m.timestamp;
        if (m.value) {
            const bool type_ok = is_vector(c.kind) ? std::holds_alternative<Eigen::Vector3d>(*m.value) :
                c.kind == SensorKind::gps_status ? std::holds_alternative<bool>(*m.value) :
                std::holds_alternative<double>(*m.value);
            f.invalid_payload = !type_ok;
        }
    }
    if (m.value) {
        if (const auto scalar = std::get_if<double>(&*m.value)) f.non_finite = !std::isfinite(*scalar);
        if (const auto vector = std::get_if<Eigen::Vector3d>(&*m.value)) f.non_finite = !vector->allFinite();
    }
    f.invalid_payload = f.invalid_payload || (m.validity == Validity::valid && !m.value) ||
        (m.validity == Validity::missing && m.value.has_value()) ||
        (m.validity != Validity::valid && m.validity != Validity::missing && m.validity != Validity::invalid);
    if (!f.invalid_timestamp && !f.duplicate_sequence) last_timestamp_ = m.timestamp;
    // Never turn a missing/invalid source measurement into a valid one.
    if (f.invalid() && m.validity == Validity::valid) m.validity = Validity::invalid;
    m.findings = f;
    return f;
}
}  // namespace aerotest
