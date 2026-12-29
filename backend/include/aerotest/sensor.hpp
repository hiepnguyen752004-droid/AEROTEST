#pragma once

#include "aerotest/measurement.hpp"
#include <random>

namespace aerotest {
struct FaultModel {
    double missing_probability{};
    double invalid_probability{};
    InjectedFault forced{InjectedFault::none};
};

struct SensorConfig {
    ChannelMetadata channel;
    SimulationTime interval{std::chrono::milliseconds(100)};
    std::uint32_t seed{1};
    Eigen::Vector3d baseline{Eigen::Vector3d::Zero()};
    Eigen::Vector3d slope{Eigen::Vector3d::Zero()};
    Eigen::Matrix3d transform{Eigen::Matrix3d::Identity()};
    double noise_stddev{};
    FaultModel faults;
    bool enabled{true};
    std::optional<double> range_min;
    std::optional<double> range_max;
    std::optional<double> warning_min;
    std::optional<double> warning_max;
};

void validate_sensor_config(const SensorConfig& config);

class ISimulatedSensor {
public:
    virtual ~ISimulatedSensor() = default;
    virtual const ChannelMetadata& channel() const noexcept = 0;
    virtual SimulationTime interval() const noexcept = 0;
    virtual Measurement sample(SimulationTime timestamp) = 0;
};

// One signal model serves scalar, vector and categorical channels through composition.
// Owned by one acquisition worker; individual sensors are deliberately not shared.
class SyntheticSensor final : public ISimulatedSensor {
public:
    explicit SyntheticSensor(SensorConfig config);
    const ChannelMetadata& channel() const noexcept override;
    SimulationTime interval() const noexcept override;
    Measurement sample(SimulationTime timestamp) override;
private:
    double uniform();
    double normal();
    SensorConfig config_;
    std::mt19937 random_;
    std::optional<SimulationTime> last_timestamp_;
};
}  // namespace aerotest
