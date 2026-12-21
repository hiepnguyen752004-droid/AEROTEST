#include "aerotest/profile.hpp"
#include <nlohmann/json.hpp>
#include <fstream>
#include <limits>
#include <set>
#include <stdexcept>

namespace aerotest {
namespace {
using Json = nlohmann::json;
void keys(const Json& object, std::initializer_list<std::string_view> allowed) {
    if (!object.is_object()) throw std::invalid_argument("Expected JSON object");
    for (auto it = object.begin(); it != object.end(); ++it) {
        bool found = false;
        for (auto key : allowed) if (key == it.key()) found = true;
        if (!found) throw std::invalid_argument("Unknown profile field: " + it.key());
    }
}
std::int64_t integer(const Json& value, std::int64_t maximum) {
    if (!value.is_number_integer() || value < 0 || value > maximum)
        throw std::invalid_argument("Expected bounded nonnegative integer");
    return value.get<std::int64_t>();
}
Eigen::Vector3d vector(const Json& value, bool three_axes) {
    if (!three_axes) {
        if (!value.is_number()) throw std::invalid_argument("Scalar signal must be numeric");
        return {value.get<double>(), 0, 0};
    }
    if (!value.is_array() || value.size() != 3) throw std::invalid_argument("Vector must have three components");
    Eigen::Vector3d result;
    for (int i = 0; i < 3; ++i) result[i] = value.at(i).get<double>();
    return result;
}
SensorConfig sensor(const Json& j) {
    keys(j, {"id", "name", "kind", "unit", "interval_ns", "seed", "baseline", "slope",
             "transform", "noise_stddev", "missing_probability", "invalid_probability", "forced_fault"});
    SensorConfig c;
    c.channel.sensor_id = j.at("id").get<std::string>();
    c.channel.name = j.at("name").get<std::string>();
    c.channel.kind = parse_sensor_kind(j.at("kind").get<std::string>());
    c.channel.unit = j.value("unit", std::string(canonical_unit(c.channel.kind)));
    const bool axes = is_vector(c.channel.kind);
    c.channel.frame = axes ? "synthetic_xyz" : "";
    c.interval = SimulationTime(integer(j.at("interval_ns"), std::numeric_limits<std::int64_t>::max()));
    c.seed = static_cast<std::uint32_t>(integer(j.at("seed"), std::numeric_limits<std::uint32_t>::max()));
    c.baseline = vector(j.at("baseline"), axes);
    if (j.contains("slope")) c.slope = vector(j.at("slope"), axes);
    if (j.contains("transform")) {
        const auto& matrix = j.at("transform");
        if (!matrix.is_array() || matrix.size() != 3) throw std::invalid_argument("Transform must be 3x3");
        for (int row = 0; row < 3; ++row) {
            if (!matrix.at(row).is_array() || matrix.at(row).size() != 3)
                throw std::invalid_argument("Transform must be 3x3");
            for (int col = 0; col < 3; ++col) c.transform(row, col) = matrix.at(row).at(col).get<double>();
        }
    }
    c.noise_stddev = j.value("noise_stddev", 0.0);
    c.faults.missing_probability = j.value("missing_probability", 0.0);
    c.faults.invalid_probability = j.value("invalid_probability", 0.0);
    const auto fault = j.value("forced_fault", std::string("none"));
    if (fault == "missing") c.faults.forced = InjectedFault::missing;
    else if (fault == "invalid") c.faults.forced = InjectedFault::invalid;
    else if (fault != "none") throw std::invalid_argument("Unknown forced_fault");
    validate_sensor_config(c);
    return c;
}
}
void validate_profile(const AircraftProfile& profile) {
    if (profile.name.empty() || profile.name.size() > 256 || profile.category.empty() || profile.category.size() > 128)
        throw std::invalid_argument("Profile name/category must be nonempty and bounded");
    if (profile.sensors.empty() || profile.sensors.size() > 256)
        throw std::invalid_argument("Profile requires 1..256 sensors");
    std::set<std::string> ids;
    for (const auto& c : profile.sensors) {
        validate_sensor_config(c);
        if (!ids.insert(c.channel.sensor_id).second) throw std::invalid_argument("Duplicate sensor ID");
    }
}
AircraftProfile load_profile(std::istream& input) {
    try {
        // Limit allocation before parsing; reject oversized and deeply nested files.
        std::string bytes;
        char ch;
        while (input.get(ch)) {
            if (bytes.size() == 1024 * 1024) throw std::invalid_argument("Profile exceeds 1 MiB");
            bytes.push_back(ch);
        }
        if (input.bad()) throw std::runtime_error("Failed reading profile");
        auto j = Json::parse(bytes, [](int depth, Json::parse_event_t, Json&) {
            if (depth > 16) throw std::invalid_argument("Profile nesting exceeds 16");
            return true;
        });
        keys(j, {"schema_version", "name", "category", "sensors"});
        if (integer(j.at("schema_version"), 1) != 1) throw std::invalid_argument("Unsupported profile schema");
        AircraftProfile profile{j.at("name").get<std::string>(), j.at("category").get<std::string>(), {}};
        if (!j.at("sensors").is_array() || j.at("sensors").size() > 256)
            throw std::invalid_argument("Sensors must be a bounded array");
        for (const auto& item : j.at("sensors")) profile.sensors.push_back(sensor(item));
        validate_profile(profile);
        return profile;
    } catch (const Json::exception& error) {
        throw std::invalid_argument(std::string("Invalid profile JSON: ") + error.what());
    }
}
AircraftProfile load_profile(const std::filesystem::path& path) {
    std::ifstream input(path, std::ios::binary);
    if (!input) throw std::runtime_error("Cannot open profile: " + path.string());
    return load_profile(input);
}
}  // namespace aerotest
