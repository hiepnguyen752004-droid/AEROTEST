#pragma once
#include "aerotest/profile.hpp"
#include <unordered_map>

namespace aerotest {
// Ordered session stream validator. Bounded O(sensor count) state; single owner.
class MeasurementValidator {
public:
    explicit MeasurementValidator(const AircraftProfile& profile);
    ValidationFindings validate(Measurement& measurement);
private:
    struct ChannelState {
        SensorConfig config;
        std::optional<SimulationTime> last;
    };
    std::unordered_map<std::string, ChannelState> channels_;
    std::optional<std::uint64_t> last_sequence_;
    std::optional<SimulationTime> last_timestamp_;
};
}  // namespace aerotest
