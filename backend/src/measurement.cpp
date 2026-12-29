#include "aerotest/measurement.hpp"
#include <array>
#include <stdexcept>

namespace aerotest {
namespace {
constexpr std::array names{"altitude", "airspeed", "engine_rpm", "temperature",
                           "pressure", "fuel_level", "accelerometer", "gyroscope", "gps_status",
                           "ias", "tas", "groundspeed", "wind_speed", "wind_direction",
                           "headwind", "tailwind", "crosswind", "outside_air_temperature", "altimeter_setting", "gust_speed"};
constexpr std::array units{"m", "m/s", "rad/s", "K", "Pa", "1", "m/s^2", "rad/s", "1",
                           "m/s", "m/s", "m/s", "m/s", "deg", "m/s", "m/s", "m/s", "K", "inHg", "m/s"};
std::size_t index(SensorKind kind) {
    const auto result = static_cast<std::size_t>(kind);
    if (result >= names.size()) throw std::invalid_argument("Unknown sensor kind");
    return result;
}
}
std::string_view canonical_unit(SensorKind kind) { return units[index(kind)]; }
std::string_view kind_name(SensorKind kind) { return names[index(kind)]; }
SensorKind parse_sensor_kind(std::string_view name) {
    for (std::size_t i = 0; i < names.size(); ++i)
        if (names[i] == name) return static_cast<SensorKind>(i);
    throw std::invalid_argument("Unknown sensor kind: " + std::string(name));
}
bool is_vector(SensorKind kind) {
    return kind == SensorKind::accelerometer || kind == SensorKind::gyroscope;
}
}  // namespace aerotest
