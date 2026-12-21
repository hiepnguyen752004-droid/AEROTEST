#pragma once

#include <Eigen/Core>
#include <chrono>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <variant>

namespace aerotest {
using SimulationTime = std::chrono::nanoseconds;
enum class SensorKind { altitude, airspeed, engine_rpm, temperature, pressure,
                        fuel_level, accelerometer, gyroscope, gps_status };
enum class Validity { valid, missing, invalid };
enum class InjectedFault { none, missing, invalid };
using MeasurementValue = std::variant<double, Eigen::Vector3d, bool>;

struct ChannelMetadata {
    std::string sensor_id;
    std::string name;
    SensorKind kind{SensorKind::altitude};
    std::string unit;
    std::string frame;  // Vector channels use synthetic right-handed XYZ.
};

struct Measurement {
    ChannelMetadata channel;
    SimulationTime timestamp{};  // Session-relative time; never wall-clock UTC.
    std::uint64_t sequence{};    // Global scheduled slot, including faulty slots.
    std::optional<MeasurementValue> value;
    Validity validity{Validity::valid};
    InjectedFault injected_fault{InjectedFault::none};
};

std::string_view canonical_unit(SensorKind kind);
std::string_view kind_name(SensorKind kind);
SensorKind parse_sensor_kind(std::string_view name);
bool is_vector(SensorKind kind);
}  // namespace aerotest
