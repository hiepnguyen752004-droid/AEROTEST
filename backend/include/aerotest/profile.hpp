#pragma once
#include "aerotest/sensor.hpp"
#include <filesystem>
#include <iosfwd>
#include <vector>

namespace aerotest {
struct AircraftSpecifications {
    double weight_kg{1000}; // Configured test mass, not a force.
    double fuel_capacity_l{200};
    double fuel_consumption_lph{30}; // Descriptive nominal rate; no fuel model implied.
};
struct EngineConfiguration {
    double rated_horsepower{180}; // Mechanical hp, per engine; descriptive for jets too.
    double rpm_min{0};
    double rpm_max{3000};
};
struct TestConditions {
    double altitude_m{1000};
    double engine_rpm{2400};
    std::optional<double> heading_deg; // True north, clockwise; absent is not north.
    int altimeter_centi_inhg{2992};
};
struct EnvironmentSettings {
    double wind_direction_deg{};
    double wind_speed_mps{};
    double temperature_k{288.15};
    double pressure_pa{101325};
    int altimeter_centi_inhg{2992}; // Legacy schema 2 only; schema 3 uses TestConditions.
    bool gust_enabled{};
    double gust_speed_mps{};
    std::string demonstration{"custom"}; // Legacy schema 2 only; no independent schema 3 wind settings.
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
    AircraftSpecifications specifications;
    EngineConfiguration engine_configuration;
    TestConditions test_conditions;
};
void validate_profile(const AircraftProfile& profile);
AircraftProfile load_profile(std::istream& input);
AircraftProfile load_profile(const std::filesystem::path& path);
std::string serialize_profile(const AircraftProfile& profile);
}  // namespace aerotest
