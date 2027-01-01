#include "aerotest/instrumentation.hpp"
#include <algorithm>
#include <cmath>
#include <numbers>

namespace aerotest {
ChannelMetadata instrumentation_metadata(const AircraftProfile& p, const ChannelMetadata& source) {
    auto c = source;
    c.role = "recorded_measurement";
    if (p.schema_version < 3) return c;
    switch (c.kind) {
    case SensorKind::headwind: case SensorKind::tailwind: case SensorKind::crosswind:
        c.role = "derived_output";
        c.reference = "aircraft_heading_true_north";
        c.model_version = "static-relative-wind-v1";
        c.dependencies = {"test_conditions.heading_deg", "environment.wind_direction_deg", "environment.wind_speed_mps"};
        c.angle_convention = "clockwise true north; wind FROM; crosswind positive toward right";
        break;
    case SensorKind::wind_direction:
        c.angle_convention = "clockwise degrees from true north; meteorological FROM";
        [[fallthrough]];
    case SensorKind::altimeter_setting: case SensorKind::wind_speed:
    case SensorKind::outside_air_temperature: case SensorKind::pressure: case SensorKind::gust_speed:
        c.role = "configured_input";
        c.reference = "configured_test_environment";
        break;
    default: break;
    }
    return c;
}
InstrumentationProcessor::InstrumentationProcessor(const AircraftProfile& p)
    : version_(p.schema_version), conditions_(p.test_conditions), environment_(p.environment) {}
void InstrumentationProcessor::process(Measurement& m) const {
    if (m.channel.kind != SensorKind::headwind &&
        m.channel.kind != SensorKind::tailwind && m.channel.kind != SensorKind::crosswind) return;
    if (version_ < 3 || !conditions_.heading_deg) {
        m.value.reset(); m.validity = Validity::missing;
        return;
    }
    if (m.validity != Validity::valid) return; // Preserve diagnostic fault provenance.
    const double angle = (environment_.wind_direction_deg - *conditions_.heading_deg) * std::numbers::pi / 180;
    const double head = environment_.wind_speed_mps * std::cos(angle);
    // A wind FROM the right blows TOWARD the left.
    double value = m.channel.kind == SensorKind::headwind ? std::max(0.0, head) :
        m.channel.kind == SensorKind::tailwind ? std::max(0.0, -head) : -environment_.wind_speed_mps * std::sin(angle);
    if (std::abs(value) < 1e-12) value = 0;
    m.value = value;
}
} // namespace aerotest
