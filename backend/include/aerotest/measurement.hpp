#pragma once

#include <Eigen/Core>
#include <chrono>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <variant>
#include <vector>

namespace aerotest {
using SimulationTime = std::chrono::nanoseconds;
enum class SensorKind { altitude, airspeed, engine_rpm, temperature, pressure,
                        fuel_level, accelerometer, gyroscope, gps_status,
                        ias, tas, groundspeed, wind_speed, wind_direction,
                        headwind, tailwind, crosswind, outside_air_temperature,
                        altimeter_setting, gust_speed };
enum class Validity { valid, missing, invalid };
enum class InjectedFault { none, missing, invalid };
using MeasurementValue = std::variant<double, Eigen::Vector3d, bool>;

// Observed findings are independent of source validity and injected faults.
struct ValidationFindings {
    bool duplicate_sequence{};  // Replay/non-increasing global sequence.
    bool invalid_timestamp{};
    bool non_finite{};
    bool unknown_sensor{};
    bool invalid_metadata{};
    bool invalid_payload{};
    std::uint64_t missing_before{};
    bool out_of_range{};
    bool invalid() const noexcept {
        return duplicate_sequence || invalid_timestamp || non_finite ||
               unknown_sensor || invalid_metadata || invalid_payload || out_of_range;
    }
};

struct ChannelMetadata {
    std::string sensor_id;
    std::string name;
    SensorKind kind{SensorKind::altitude};
    std::string unit;
    std::string frame;  // Vector channels use synthetic right-handed XYZ.
    std::string role{"recorded_measurement"};
    std::string reference{"synthetic"};
    std::string angle_convention;
    std::string model_version{"linear-synthetic-v1"};
    std::vector<std::string> dependencies;
};

struct Measurement {
    ChannelMetadata channel;
    SimulationTime timestamp{};  // Session-relative time; never wall-clock UTC.
    std::uint64_t sequence{};    // Global scheduled slot, including faulty slots.
    std::optional<MeasurementValue> value;
    Validity validity{Validity::valid};
    InjectedFault injected_fault{InjectedFault::none};
    ValidationFindings findings;
    std::optional<Validity> source_validity; // Captured before DAQ validation changes effective validity.
};

std::string_view canonical_unit(SensorKind kind);
std::string_view kind_name(SensorKind kind);
SensorKind parse_sensor_kind(std::string_view name);
bool is_vector(SensorKind kind);
}  // namespace aerotest
