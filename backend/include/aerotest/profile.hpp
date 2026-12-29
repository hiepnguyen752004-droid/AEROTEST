#pragma once
#include "aerotest/sensor.hpp"
#include <filesystem>
#include <iosfwd>
#include <vector>

namespace aerotest {
struct EnvironmentSettings {
    double wind_direction_deg{};
    double wind_speed_mps{};
    double temperature_k{288.15};
    double pressure_pa{101325};
    int altimeter_centi_inhg{2992};
    bool gust_enabled{};
    double gust_speed_mps{};
    std::string demonstration{"custom"};
};
struct AircraftProfile {
    std::string name;
    std::string category;
    std::vector<SensorConfig> sensors;
    int schema_version{1};
    std::string profile_id;
    std::string identification;
    std::string engine_type{"unspecified"};
    int engine_count{1};
    std::string display_units{"SI Engineering Units"};
    EnvironmentSettings environment;
};
void validate_profile(const AircraftProfile& profile);
AircraftProfile load_profile(std::istream& input);
AircraftProfile load_profile(const std::filesystem::path& path);
std::string serialize_profile(const AircraftProfile& profile);
}  // namespace aerotest
