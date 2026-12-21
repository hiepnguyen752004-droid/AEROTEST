#include "aerotest/profile.hpp"
#include "aerotest/application.hpp"
#include <gtest/gtest.h>
#include <sstream>
#include <array>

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
