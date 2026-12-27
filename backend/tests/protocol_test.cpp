#include "aerotest/protocol.hpp"
#include "aerotest/telemetry_server.hpp"
#include <gtest/gtest.h>
#include <limits>

using namespace aerotest;
using namespace aerotest::protocol;

TEST(Protocol, PartialAndCoalescedFramesAndLimits) {
    LineFramer f;
    EXPECT_TRUE(f.feed("{\"a\":").empty());
    const auto lines = f.feed("1}\n{}\npar");
    ASSERT_EQ(lines.size(),2); EXPECT_EQ(lines[0],"{\"a\":1}"); EXPECT_EQ(lines[1],"{}");
    EXPECT_EQ(f.feed("t\n")[0],"part");
    LineFramer bounded;
    for (int i=0;i<16;++i) EXPECT_TRUE(bounded.feed(std::string(65536,'x')).empty());
    EXPECT_THROW(bounded.feed("x"),ProtocolError);
}
TEST(Protocol, VersionEnvelopeMalformedAndDepthValidation) {
    auto j = envelope("hello",{{"versions",{1}}});
    EXPECT_EQ(parse(encode(j))["payload"],j["payload"]);
    j["schema_version"] = 2; EXPECT_THROW(validate(j),ProtocolError);
    j["schema_version"] = true; EXPECT_THROW(validate(j),ProtocolError);
    EXPECT_THROW(parse("{"),ProtocolError);
    EXPECT_THROW(parse("{\"schema_version\":1}"),ProtocolError);
    EXPECT_THROW(parse(std::string(40,'[')+"0"+std::string(40,']')),ProtocolError);
}
TEST(Protocol, MeasurementsPreserveTypesQualityAndCounters) {
    auto profile = load_profile(std::filesystem::path(AEROTEST_TEST_PROFILE));
    Simulation simulation(profile,std::chrono::milliseconds(250));
    bool scalar=false,vector=false,boolean=false;
    while (auto m = simulation.next()) {
        m->source_validity = m->validity;
        m->findings.missing_before = 3;
        auto s = measurement(*m);
        auto wire = parse(encode(envelope("telemetry",{{"sample",s}},"session")))["payload"]["sample"];
        EXPECT_EQ(wire,s); EXPECT_EQ(wire["sequence"],m->sequence); EXPECT_EQ(wire["sim_time_ns"],m->timestamp.count());
        EXPECT_EQ(wire["channel"]["sensor_id"],m->channel.sensor_id);
        EXPECT_EQ(wire["findings"]["missing_before"],3);
        scalar |= wire["channel"]["value_type"] == "scalar";
        vector |= wire["channel"]["value_type"] == "vector3";
        boolean |= wire["channel"]["value_type"] == "boolean";
    }
    EXPECT_TRUE(scalar && vector && boolean);
}
TEST(Protocol, GenericFutureChannelsAndPressureDecimals) {
    ChannelMetadata base{"future","Future pressure setting",SensorKind::pressure,"inHg",""};
    Measurement m; m.channel=base; m.value=29.92;
    auto s = measurement(m);
    for (const auto& semantic : {"pitch","roll","heading","vertical_speed","wind","ias","tas","groundspeed","altimeter_setting"}) {
        s["channel"]["kind"] = semantic;
        for (double setting : {29.92,29.95,30.05}) {
            s["value"] = setting;
            const auto wire = parse(encode(envelope("telemetry_batch",{{"samples",Json::array({s})}})));
            EXPECT_DOUBLE_EQ(wire["payload"]["samples"][0]["value"].get<double>(),setting);
        }
    }
    s["value"] = std::numeric_limits<double>::infinity(); EXPECT_THROW(validate_sample(s),ProtocolError);
    s["value"] = nullptr; EXPECT_THROW(validate_sample(s),ProtocolError);
    s["validity"] = "missing"; EXPECT_NO_THROW(validate_sample(s));
}
TEST(CommunicationServer, BindsExclusivelyAndStopsIdempotently) {
    const auto profile = load_profile(std::filesystem::path(AEROTEST_TEST_PROFILE));
    ServerOptions options; options.port=0;
    TelemetryServer server(profile,options);
    server.start(); EXPECT_NE(server.port(),0);
    EXPECT_THROW(server.start(),std::logic_error);
    options.port=server.port(); TelemetryServer collision(profile,options);
    EXPECT_THROW(collision.start(),std::runtime_error);
    server.stop(); server.stop(); EXPECT_TRUE(server.failure().empty());
    collision.start(); collision.stop(); EXPECT_TRUE(collision.failure().empty());
}
TEST(MeasurementQueue, NonblockingDrainPreservesAccounting) {
    MeasurementQueue queue(1);
    EXPECT_FALSE(queue.try_pop());
    Measurement m; m.sequence=42;
    EXPECT_TRUE(queue.try_push(m));
    EXPECT_EQ(queue.try_pop()->sequence,42);
    EXPECT_EQ(queue.statistics().consumed,1);
    EXPECT_FALSE(queue.try_pop()); queue.close(); EXPECT_FALSE(queue.try_pop());
}
TEST(Protocol, OptionalAcquisitionDurationIsBoundedAndBackwardsCompatible) {
    auto catalog = envelope("sensor_metadata", {{"channels",Json::array()}});
    EXPECT_NO_THROW(validate(catalog));
    catalog["payload"]["acquisition_duration_ns"] = 300000000000ULL;
    EXPECT_NO_THROW(validate(catalog));
    for (const auto& invalid : {Json(0), Json(-1), Json(true), Json(1.5), Json(86400000000001ULL)}) {
        catalog["payload"]["acquisition_duration_ns"] = invalid;
        EXPECT_THROW(validate(catalog),ProtocolError);
    }
}
