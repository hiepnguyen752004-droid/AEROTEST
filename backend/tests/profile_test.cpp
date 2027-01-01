#include "aerotest/profile.hpp"
#include "aerotest/application.hpp"
#include <gtest/gtest.h>
#include <sstream>
#include <array>
#include <nlohmann/json.hpp>
#include "aerotest/acquisition.hpp"
#include "aerotest/measurement_validator.hpp"

using namespace aerotest;
namespace {
const std::string valid = R"({"schema_version":1,"name":"Fixture","category":"user_defined","sensors":[
{"id":"a","name":"Altitude","kind":"altitude","interval_ns":100,"seed":42,"baseline":12}]})";
AircraftProfile parse(const std::string& text) { std::istringstream input(text); return load_profile(input); }
std::string replace(std::string text, const std::string& from, const std::string& to) {
    text.replace(text.find(from), from.size(), to); return text;
}
}
TEST(Profiles, LoadsGenericExampleWithAllNineChannels) {
    const auto profile = load_profile(std::filesystem::path(AEROTEST_TEST_PROFILE));
    EXPECT_EQ(profile.sensors.size(), 9);
    EXPECT_EQ(profile.sensors[6].channel.frame, "synthetic_xyz");
    EXPECT_EQ(profile.sensors[2].channel.unit, "rad/s");
}
TEST(Profiles, LoadsIndependentGenericProfileAndDefaults) {
    auto p = parse(valid);
    ASSERT_EQ(p.sensors.size(), 1);
    EXPECT_EQ(p.name, "Fixture");
    EXPECT_EQ(p.sensors[0].seed, 42);
    EXPECT_EQ(p.sensors[0].baseline.x(), 12);
    EXPECT_EQ(p.sensors[0].noise_stddev, 0);
}
TEST(Profiles, VersionTwoRoundTripIndependentChannelsAndEnvironment) {
    auto p = parse(valid);
    p.schema_version=2; p.profile_id="educational"; p.identification="DEMO";
    p.category="custom_educational"; p.engine_type="electric";
    p.sensors[0].range_min=-500; p.sensors[0].range_max=20000;
    p.sensors[0].warning_min=0; p.sensors[0].warning_max=15000;
    for (const auto kind : {SensorKind::ias,SensorKind::tas,SensorKind::groundspeed,SensorKind::wind_speed,
         SensorKind::wind_direction,SensorKind::headwind,SensorKind::tailwind,SensorKind::crosswind,
         SensorKind::outside_air_temperature,SensorKind::altimeter_setting,SensorKind::gust_speed}) {
        SensorConfig c;
        c.channel={std::string(kind_name(kind)),std::string(kind_name(kind)),kind,std::string(canonical_unit(kind)),""};
        c.range_min=-1000; c.range_max=1000;
        if (kind == SensorKind::outside_air_temperature) c.baseline.x()=288.15;
        if (kind == SensorKind::altimeter_setting) c.baseline.x()=29.92;
        if (kind == SensorKind::gust_speed) c.enabled=false;
        p.sensors.push_back(c);
    }
    const auto encoded=serialize_profile(p);
    const auto round_trip=parse(encoded);
    EXPECT_EQ(serialize_profile(round_trip),encoded);
    Simulation sim(round_trip,std::chrono::milliseconds(1));
    int count=0;
    while (auto sample=sim.next()) { EXPECT_NE(sample->channel.kind,SensorKind::gust_speed); ++count; }
    EXPECT_GT(count,1);
    EXPECT_EQ(round_trip.environment.altimeter_centi_inhg,2992);
    auto j=nlohmann::json::parse(encoded);
    for (const int setting : {2992,2995,3005}) {
        j["environment"]["altimeter_centi_inhg"]=setting;
        for (auto& s : j["sensors"]) if (s["kind"] == "altimeter_setting") s["baseline"]=setting/100.0;
        EXPECT_NO_THROW(parse(j.dump()));
    }
    j["environment"]["wind_speed_mps"]=-1;
    EXPECT_THROW(parse(j.dump()),std::invalid_argument);
}
TEST(Profiles, ConfigurationBoundsEnableAndObservedRangeValidity) {
    auto p=parse(valid);
    p.sensors[0].range_min=0; p.sensors[0].range_max=20;
    MeasurementValidator validator(p);
    SyntheticSensor sensor(p.sensors[0]);
    auto m=sensor.sample(SimulationTime(0));
    m.value=25.;
    auto finding=validator.validate(m);
    EXPECT_TRUE(finding.out_of_range);
    EXPECT_EQ(m.source_validity,Validity::valid);
    EXPECT_EQ(m.validity,Validity::invalid);
    p.sensors[0].enabled=false;
    Simulation disabled(p,SimulationTime(1000));
    EXPECT_FALSE(disabled.next());
    p.sensors[0].range_max=10;
    EXPECT_THROW(validate_profile(p),std::invalid_argument);
    p.sensors[0].range_max=20; p.sensors[0].warning_max=25;
    EXPECT_THROW(validate_profile(p),std::invalid_argument);
}
TEST(Profiles, VersionThreeConfigurationRoundTripAndValidation) {
    auto p=parse(valid);
    p.schema_version=3; p.profile_id="architecture"; p.identification="TEST";
    p.category="custom_educational"; p.test_conditions.altitude_m=12;
    p.sensors[0].range_min=-500; p.sensors[0].range_max=20000;
    const auto encoded=serialize_profile(p);
    EXPECT_EQ(serialize_profile(parse(encoded)),encoded);
    auto j=nlohmann::json::parse(encoded);
    for (auto heading : {nlohmann::json(nullptr),nlohmann::json(0),nlohmann::json(359.9)}) {
        j["test_conditions"]["heading_deg"]=heading;
        EXPECT_NO_THROW(parse(j.dump()));
    }
    j["test_conditions"]["heading_deg"]=360;
    EXPECT_THROW(parse(j.dump()),std::invalid_argument);
    j=nlohmann::json::parse(encoded);
    j["specifications"]["weight_kg"]=0;
    EXPECT_THROW(parse(j.dump()),std::invalid_argument);
    j=nlohmann::json::parse(encoded);
    j["test_conditions"]["engine_rpm"]=3001;
    EXPECT_THROW(parse(j.dump()),std::invalid_argument);
    j=nlohmann::json::parse(encoded);
    j["environment"]["demonstration"]="tailwind";
    EXPECT_THROW(parse(j.dump()),std::invalid_argument);
}
TEST(Profiles, RelativeWindRequiresHeadingAndHasOneAuthoritativeProjection) {
    auto p=parse(valid);
    p.schema_version=3; p.profile_id="wind"; p.identification="TEST";
    p.category="custom_educational"; p.test_conditions.altitude_m=12;
    p.sensors[0].range_min=-500; p.sensors[0].range_max=20000;
    p.environment.wind_speed_mps=10;
    for (auto kind : {SensorKind::headwind,SensorKind::tailwind,SensorKind::crosswind}) {
        auto sensor=p.sensors[0];
        sensor.channel={std::string(kind_name(kind)),std::string(kind_name(kind)),kind,"m/s",""};
        sensor.baseline.setZero(); sensor.range_min=-200; sensor.range_max=200;
        p.sensors.push_back(sensor);
    }
    Simulation unknown(p,SimulationTime(1));
    unknown.next();
    auto sample=unknown.next();
    ASSERT_TRUE(sample); EXPECT_EQ(sample->validity,Validity::missing); EXPECT_FALSE(sample->value);
    p.test_conditions.heading_deg=0;
    for (double direction : {0.,90.,180.,270.,350.}) {
        p.environment.wind_direction_deg=direction;
        Simulation simulation(p,SimulationTime(1));
        simulation.next();
        auto head=simulation.next(); auto tail=simulation.next(); auto cross=simulation.next();
        ASSERT_TRUE(head && tail && cross);
        const auto h=std::get<double>(*head->value), t=std::get<double>(*tail->value), c=std::get<double>(*cross->value);
        EXPECT_NEAR((h-t)*(h-t)+c*c,100.,1e-10);
        EXPECT_DOUBLE_EQ(h*t,0);
        EXPECT_EQ(head->channel.role,"derived_output");
        if (direction == 90) EXPECT_DOUBLE_EQ(c,-10);
    }
    p.sensors[1].baseline.x()=2;
    EXPECT_THROW(validate_profile(p),std::invalid_argument);
}
TEST(Profiles, RejectsMalformedMissingUnknownAndWrongTypedFields) {
    EXPECT_THROW(parse("{"), std::invalid_argument);
    EXPECT_THROW(parse("{}"), std::invalid_argument);
    EXPECT_THROW(parse(replace(valid, "\"schema_version\":1", "\"schema_version\":2")), std::invalid_argument);
    EXPECT_THROW(parse(replace(valid, "\"schema_version\":1", "\"schema_version\":1.0")), std::invalid_argument);
    EXPECT_THROW(parse(replace(valid, "\"seed\":42", "\"seed\":-1")), std::invalid_argument);
    EXPECT_THROW(parse(replace(valid, "\"seed\":42", "\"seed\":4294967296")), std::invalid_argument);
    EXPECT_THROW(parse(replace(valid, "\"seed\":42", "\"seed\":1.5")), std::invalid_argument);
    EXPECT_THROW(parse(replace(valid, "\"interval_ns\":100", "\"interval_ns\":0")), std::invalid_argument);
    EXPECT_THROW(parse(replace(valid, "\"kind\":\"altitude\"", "\"kind\":\"unknown\"")), std::invalid_argument);
    EXPECT_THROW(parse(replace(valid, "\"baseline\":12", "\"baseline\":12,\"typo\":2")), std::invalid_argument);
    EXPECT_THROW(parse(replace(valid, "\"baseline\":12", "\"baseline\":[1,2,3]")), std::invalid_argument);
    EXPECT_THROW(parse(replace(valid, "\"baseline\":12", "\"baseline\":12,\"unit\":\"ft\"")), std::invalid_argument);
}
TEST(Profiles, RejectsEmptyDuplicateAndUnboundedInput) {
    auto p = parse(valid);
    p.sensors.push_back(p.sensors.front()); EXPECT_THROW(validate_profile(p), std::invalid_argument);
    p.sensors.clear(); EXPECT_THROW(validate_profile(p), std::invalid_argument);
    EXPECT_THROW(parse(std::string(1024 * 1024 + 1, ' ')), std::invalid_argument);
    EXPECT_THROW(parse(std::string(30, '[') + "0" + std::string(30, ']')), std::invalid_argument);
    EXPECT_THROW(load_profile(std::filesystem::path("missing-profile.json")), std::runtime_error);
}
TEST(Profiles, LoadsVectorMappingNoiseAndFaultSettings) {
    auto json = replace(valid, "\"kind\":\"altitude\"", "\"kind\":\"accelerometer\"");
    json = replace(json, "\"baseline\":12", R"("baseline":[1,2,3],"slope":[0,1,0],
        "transform":[[0,-1,0],[1,0,0],[0,0,1]],"noise_stddev":0.1,
        "missing_probability":0.2,"invalid_probability":0.3,"forced_fault":"invalid")");
    const auto profile = parse(json);
    const auto& c = profile.sensors.front();
    EXPECT_EQ(c.baseline, Eigen::Vector3d(1, 2, 3));
    EXPECT_EQ(c.slope, Eigen::Vector3d(0, 1, 0));
    EXPECT_EQ(c.transform(0, 1), -1);
    EXPECT_DOUBLE_EQ(c.noise_stddev, 0.1);
    EXPECT_EQ(c.faults.forced, InjectedFault::invalid);
    EXPECT_THROW(parse(replace(json, "[0,-1,0]", "[0,-1]")), std::invalid_argument);
    EXPECT_THROW(parse(replace(json, "\"forced_fault\":\"invalid\"", "\"forced_fault\":\"frozen\"")), std::invalid_argument);
}
TEST(SimulationCli, RunsProfileWithBoundedQueueAndReportsCounts) {
    const std::array<std::string_view, 6> args{"--simulate", AEROTEST_TEST_PROFILE,
        "--duration-ms", "250", "--queue-capacity", "1"};
    std::ostringstream output, errors;
    EXPECT_EQ(run_application(args, output, errors), 0);
    EXPECT_NE(output.str().find("\"sim_time_ns\":0"), std::string::npos);
    EXPECT_NE(output.str().find("\"synthetic\":true"), std::string::npos);
    EXPECT_NE(errors.str().find("accepted=25 consumed=25 rejected=0"), std::string::npos);
}
TEST(SimulationCli, RejectsBadOptionsAndReportsMissingFiles) {
    for (auto text : {"0", "-1", "abc", "86400001", "1.5", "99999999999999999999999"}) {
        const std::array<std::string_view, 4> args{"--simulate", AEROTEST_TEST_PROFILE, "--duration-ms", text};
        std::ostringstream output, errors;
        EXPECT_EQ(run_application(args, output, errors), 2);
        EXPECT_TRUE(output.str().empty());
    }
    const std::array<std::string_view, 2> args{"--simulate", "missing-profile.json"};
    std::ostringstream output, errors;
    EXPECT_EQ(run_application(args, output, errors), 1);
}
TEST(SimulationCli, QueueCapacityDoesNotChangeOutputAndFailedOutputStopsWorker) {
    const std::array<std::string_view, 6> small{"--simulate", AEROTEST_TEST_PROFILE,
        "--duration-ms", "1000", "--queue-capacity", "1"};
    auto large = small; large[5] = "256";
    std::ostringstream a, b, errors;
    ASSERT_EQ(run_application(small, a, errors), 0);
    ASSERT_EQ(run_application(large, b, errors), 0);
    EXPECT_EQ(a.str(), b.str());
    std::ostringstream broken; broken.setstate(std::ios::badbit);
    EXPECT_EQ(run_application(small, broken, errors), 1);
    EXPECT_NE(errors.str().find("Failed writing"), std::string::npos);
}
