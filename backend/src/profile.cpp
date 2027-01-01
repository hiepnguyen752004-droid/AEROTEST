#include "aerotest/profile.hpp"
#include <nlohmann/json.hpp>
#include <fstream>
#include <limits>
#include <set>
#include <stdexcept>
#include <cmath>
#include <numbers>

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
    for (int i = 0; i < 3; ++i) {
        if (!value.at(i).is_number()) throw std::invalid_argument("Vector components must be numeric");
        result[i] = value.at(i).get<double>();
    }
    return result;
}
SensorConfig sensor(const Json& j, int version) {
    if (version == 1) keys(j, {"id", "name", "kind", "unit", "interval_ns", "seed", "baseline", "slope",
             "transform", "noise_stddev", "missing_probability", "invalid_probability", "forced_fault"});
    else keys(j, {"id", "name", "kind", "unit", "interval_ns", "seed", "baseline", "slope",
             "transform", "noise_stddev", "missing_probability", "invalid_probability", "forced_fault",
             "enabled", "range_min", "range_max", "warning_min", "warning_max"});
    SensorConfig c;
    c.channel.sensor_id = j.at("id").get<std::string>();
    c.channel.name = j.at("name").get<std::string>();
    c.channel.kind = parse_sensor_kind(j.at("kind").get<std::string>());
    if (version == 1 && c.channel.kind > SensorKind::gps_status) throw std::invalid_argument("New channel kinds require profile schema 2");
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
            for (int col = 0; col < 3; ++col) {
                if (!matrix.at(row).at(col).is_number()) throw std::invalid_argument("Matrix entries must be numeric");
                c.transform(row, col) = matrix.at(row).at(col).get<double>();
            }
        }
    }
    for (const auto* key : {"noise_stddev","missing_probability","invalid_probability","warning_min","warning_max"})
        if (j.contains(key) && !j[key].is_null() && !j[key].is_number())
            throw std::invalid_argument("Noise, probabilities and thresholds must be numeric");
    c.noise_stddev = j.value("noise_stddev", 0.0);
    c.faults.missing_probability = j.value("missing_probability", 0.0);
    c.faults.invalid_probability = j.value("invalid_probability", 0.0);
    const auto fault = j.value("forced_fault", std::string("none"));
    if (fault == "missing") c.faults.forced = InjectedFault::missing;
    else if (fault == "invalid") c.faults.forced = InjectedFault::invalid;
    else if (fault != "none") throw std::invalid_argument("Unknown forced_fault");
    if (version >= 2) {
        if (!j.at("enabled").is_boolean()) throw std::invalid_argument("Enabled must be boolean");
        c.enabled = j.at("enabled").get<bool>();
        for (const auto* key : {"range_min", "range_max"})
            if (!j.at(key).is_number()) throw std::invalid_argument("Profile 2 requires numeric range bounds");
        c.range_min = j.at("range_min").get<double>(); c.range_max = j.at("range_max").get<double>();
        if (j.contains("warning_min") && !j["warning_min"].is_null()) c.warning_min = j["warning_min"].get<double>();
        if (j.contains("warning_max") && !j["warning_max"].is_null()) c.warning_max = j["warning_max"].get<double>();
    }
    validate_sensor_config(c);
    return c;
}
}
void validate_profile(const AircraftProfile& profile) {
    if (profile.schema_version < 1 || profile.schema_version > 3) throw std::invalid_argument("Unsupported profile schema");
    if (profile.schema_version >= 2) {
        const std::set<std::string> categories{"single_engine_propeller","multi_engine_propeller","turboprop",
            "commercial_passenger","business_jet","cargo","helicopter","research_experimental","custom_educational"};
        if (!categories.contains(profile.category) || profile.profile_id.empty() || profile.profile_id.size() > 128 ||
            profile.identification.empty() || profile.identification.size() > 128 || profile.engine_type.empty() ||
            profile.engine_type.size() > 64 || profile.engine_count < 0 || profile.engine_count > 16 ||
            (profile.display_units != "SI Engineering Units" && profile.display_units != "Aviation Units"))
            throw std::invalid_argument("Invalid aircraft identity/category/engine/display settings");
        const auto& e = profile.environment;
        if (profile.schema_version == 3) {
            const auto bounded = [](double x, double low, double high) { return std::isfinite(x) && x >= low && x <= high; };
            const auto& a = profile.specifications;
            const auto& g = profile.engine_configuration;
            const auto& t = profile.test_conditions;
            if (!bounded(a.weight_kg, 0.001, 1000000) || !bounded(a.fuel_capacity_l, 0.001, 1000000) ||
                !bounded(a.fuel_consumption_lph, 0, 1000000) || !bounded(g.rated_horsepower, 0, 1000000) ||
                !bounded(g.rpm_min, 0, 100000) || !bounded(g.rpm_max, 0, 100000) || g.rpm_min >= g.rpm_max ||
                !bounded(t.altitude_m, -500, 20000) || !bounded(t.engine_rpm, g.rpm_min, g.rpm_max) ||
                (t.heading_deg && (!bounded(*t.heading_deg, 0, 360) || *t.heading_deg == 360)) ||
                t.altimeter_centi_inhg < 2500 || t.altimeter_centi_inhg > 3500 || e.demonstration != "custom")
                throw std::invalid_argument("Invalid aircraft specifications, engine configuration or test conditions");
        }
        if (!std::isfinite(e.wind_direction_deg) || e.wind_direction_deg < 0 || e.wind_direction_deg >= 360 ||
            !std::isfinite(e.wind_speed_mps) || e.wind_speed_mps < 0 || e.wind_speed_mps > 200 ||
            !std::isfinite(e.temperature_k) || e.temperature_k < 173.15 || e.temperature_k > 373.15 ||
            !std::isfinite(e.pressure_pa) || e.pressure_pa < 10000 || e.pressure_pa > 120000 ||
            e.altimeter_centi_inhg < 2500 || e.altimeter_centi_inhg > 3500 ||
            !std::isfinite(e.gust_speed_mps) || e.gust_speed_mps < 0 || e.gust_speed_mps > 100 ||
            (e.demonstration != "custom" && e.demonstration != "headwind" && e.demonstration != "tailwind" && e.demonstration != "crosswind"))
            throw std::invalid_argument("Environmental settings exceed educational bounds");
        for (const auto& s : profile.sensors) {
            if (!s.range_min || !s.range_max) throw std::invalid_argument("Schema 2 requires sensor ranges");
            std::optional<double> expected;
            switch (s.channel.kind) {
            case SensorKind::wind_direction: expected=e.wind_direction_deg; break;
            case SensorKind::wind_speed: expected=e.wind_speed_mps; break;
            case SensorKind::outside_air_temperature: expected=e.temperature_k; break;
            case SensorKind::pressure: expected=e.pressure_pa; break;
            case SensorKind::altimeter_setting: expected=(profile.schema_version == 3 ? profile.test_conditions.altimeter_centi_inhg : e.altimeter_centi_inhg) / 100.0; break;
            case SensorKind::altitude:
                if (profile.schema_version == 3) expected=profile.test_conditions.altitude_m;
                break;
            case SensorKind::engine_rpm:
                if (profile.schema_version == 3) expected=profile.test_conditions.engine_rpm * 2 * std::numbers::pi / 60;
                break;
            case SensorKind::gust_speed:
                expected=e.gust_speed_mps;
                if (s.enabled != e.gust_enabled) throw std::invalid_argument("Gust channel enable must match environmental default");
                break;
            default: break;
            }
            if (expected && std::abs(s.baseline.x() - *expected) > 1e-9)
                throw std::invalid_argument("Environmental defaults must match prescribed channel baselines");
            if (profile.schema_version == 3 && (s.channel.kind == SensorKind::headwind ||
                s.channel.kind == SensorKind::tailwind || s.channel.kind == SensorKind::crosswind) &&
                (!s.baseline.isZero(0) || !s.slope.isZero(0) || s.noise_stddev != 0))
                throw std::invalid_argument("Relative wind is derived; independent baseline, slope and noise are forbidden");
        }
    }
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
        const int version = static_cast<int>(integer(j.at("schema_version"), 3));
        if (version < 1 || version > 3) throw std::invalid_argument("Unsupported profile schema");
        if (version == 1) keys(j, {"schema_version", "name", "category", "sensors"});
        else if (version == 2) keys(j, {"schema_version", "name", "category", "sensors", "profile_id", "identification",
                      "engine_type", "engine_count", "display_units", "environment"});
        else keys(j, {"schema_version", "name", "category", "sensors", "profile_id", "identification",
                      "engine_type", "engine_count", "display_units", "environment", "specifications", "engine_configuration", "test_conditions"});
        AircraftProfile profile{j.at("name").get<std::string>(), j.at("category").get<std::string>(), {}};
        profile.schema_version = version;
        if (version >= 2) {
            profile.profile_id = j.at("profile_id").get<std::string>();
            profile.identification = j.at("identification").get<std::string>();
            profile.engine_type = j.at("engine_type").get<std::string>();
            profile.engine_count = static_cast<int>(integer(j.at("engine_count"),16));
            profile.display_units = j.at("display_units").get<std::string>();
            const auto& e = j.at("environment");
            if (version == 2) keys(e,{"wind_direction_deg","wind_speed_mps","temperature_k","pressure_pa",
                    "altimeter_centi_inhg","gust_enabled","gust_speed_mps","demonstration"});
            else keys(e,{"wind_direction_deg","wind_speed_mps","temperature_k","pressure_pa","gust_enabled","gust_speed_mps"});
            for (const auto* key : {"wind_direction_deg","wind_speed_mps","temperature_k","pressure_pa","gust_speed_mps"})
                if (!e.at(key).is_number()) throw std::invalid_argument("Environment values must be numeric");
            auto& target = profile.environment;
            target.wind_direction_deg=e.at("wind_direction_deg").get<double>();
            target.wind_speed_mps=e.at("wind_speed_mps").get<double>();
            target.temperature_k=e.at("temperature_k").get<double>();
            target.pressure_pa=e.at("pressure_pa").get<double>();
            if (version == 2) target.altimeter_centi_inhg=static_cast<int>(integer(e.at("altimeter_centi_inhg"),3500));
            if (!e.at("gust_enabled").is_boolean()) throw std::invalid_argument("Gust enabled must be boolean");
            target.gust_enabled=e.at("gust_enabled").get<bool>();
            target.gust_speed_mps=e.at("gust_speed_mps").get<double>();
            if (version == 2) target.demonstration=e.at("demonstration").get<std::string>();
        }
        if (version == 3) {
            const auto numeric = [](const Json& object, const char* key) {
                if (!object.at(key).is_number()) throw std::invalid_argument("Configuration values must be numeric");
                return object.at(key).get<double>();
            };
            const auto& a=j.at("specifications");
            keys(a,{"weight_kg","fuel_capacity_l","fuel_consumption_lph"});
            profile.specifications={numeric(a,"weight_kg"),numeric(a,"fuel_capacity_l"),numeric(a,"fuel_consumption_lph")};
            const auto& g=j.at("engine_configuration");
            keys(g,{"rated_horsepower","rpm_min","rpm_max"});
            profile.engine_configuration={numeric(g,"rated_horsepower"),numeric(g,"rpm_min"),numeric(g,"rpm_max")};
            const auto& t=j.at("test_conditions");
            keys(t,{"altitude_m","engine_rpm","heading_deg","altimeter_centi_inhg"});
            auto& c=profile.test_conditions;
            c.altitude_m=numeric(t,"altitude_m"); c.engine_rpm=numeric(t,"engine_rpm");
            if (!t.at("heading_deg").is_null()) c.heading_deg=numeric(t,"heading_deg");
            c.altimeter_centi_inhg=static_cast<int>(integer(t.at("altimeter_centi_inhg"),3500));
        }
        if (!j.at("sensors").is_array() || j.at("sensors").size() > 256)
            throw std::invalid_argument("Sensors must be a bounded array");
        for (const auto& item : j.at("sensors")) profile.sensors.push_back(sensor(item,version));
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
std::string serialize_profile(const AircraftProfile& p) {
    validate_profile(p);
    Json j{{"schema_version",p.schema_version},{"name",p.name},{"category",p.category},{"sensors",Json::array()}};
    for (const auto& s : p.sensors) {
        const bool axes = is_vector(s.channel.kind);
        Json baseline = axes ? Json::array({s.baseline.x(),s.baseline.y(),s.baseline.z()}) : Json(s.baseline.x());
        Json slope = axes ? Json::array({s.slope.x(),s.slope.y(),s.slope.z()}) : Json(s.slope.x());
        Json transform=Json::array();
        for (int r=0;r<3;++r) transform.push_back({s.transform(r,0),s.transform(r,1),s.transform(r,2)});
        Json sensor{{"id",s.channel.sensor_id},{"name",s.channel.name},{"kind",kind_name(s.channel.kind)},
            {"unit",s.channel.unit},{"interval_ns",s.interval.count()},{"seed",s.seed},{"baseline",baseline},
            {"slope",slope},{"transform",transform},{"noise_stddev",s.noise_stddev},
            {"missing_probability",s.faults.missing_probability},{"invalid_probability",s.faults.invalid_probability},
            {"forced_fault",s.faults.forced == InjectedFault::none ? "none" : s.faults.forced == InjectedFault::missing ? "missing" : "invalid"}};
        if (p.schema_version >= 2) {
            sensor["enabled"]=s.enabled; sensor["range_min"]=*s.range_min; sensor["range_max"]=*s.range_max;
            sensor["warning_min"]=s.warning_min ? Json(*s.warning_min) : Json(nullptr);
            sensor["warning_max"]=s.warning_max ? Json(*s.warning_max) : Json(nullptr);
        }
        j["sensors"].push_back(std::move(sensor));
    }
    if (p.schema_version >= 2) {
        const auto& e=p.environment;
        j["profile_id"]=p.profile_id; j["identification"]=p.identification;
        j["engine_type"]=p.engine_type; j["engine_count"]=p.engine_count; j["display_units"]=p.display_units;
        j["environment"]={{"wind_direction_deg",e.wind_direction_deg},{"wind_speed_mps",e.wind_speed_mps},
            {"temperature_k",e.temperature_k},{"pressure_pa",e.pressure_pa},{"altimeter_centi_inhg",e.altimeter_centi_inhg},
            {"gust_enabled",e.gust_enabled},{"gust_speed_mps",e.gust_speed_mps},{"demonstration",e.demonstration}};
    }
    if (p.schema_version == 3) {
        j["environment"].erase("altimeter_centi_inhg"); j["environment"].erase("demonstration");
        const auto& a=p.specifications; const auto& g=p.engine_configuration; const auto& t=p.test_conditions;
        j["specifications"]={{"weight_kg",a.weight_kg},{"fuel_capacity_l",a.fuel_capacity_l},{"fuel_consumption_lph",a.fuel_consumption_lph}};
        j["engine_configuration"]={{"rated_horsepower",g.rated_horsepower},{"rpm_min",g.rpm_min},{"rpm_max",g.rpm_max}};
        j["test_conditions"]={{"altitude_m",t.altitude_m},{"engine_rpm",t.engine_rpm},
            {"heading_deg",t.heading_deg ? Json(*t.heading_deg) : Json(nullptr)},{"altimeter_centi_inhg",t.altimeter_centi_inhg}};
    }
    return j.dump();
}
}  // namespace aerotest
