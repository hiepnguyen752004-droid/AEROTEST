#pragma once
#include "aerotest/sensor.hpp"
#include <filesystem>
#include <iosfwd>
#include <vector>

namespace aerotest {
struct AircraftProfile {
    std::string name;
    std::string category;
    std::vector<SensorConfig> sensors;
};
void validate_profile(const AircraftProfile& profile);
AircraftProfile load_profile(std::istream& input);
AircraftProfile load_profile(const std::filesystem::path& path);
}  // namespace aerotest
