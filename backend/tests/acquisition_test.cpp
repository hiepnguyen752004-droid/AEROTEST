#include "aerotest/acquisition.hpp"
#include <gtest/gtest.h>
#include <future>
#include <limits>

using namespace aerotest;
using namespace std::chrono_literals;
namespace {
AircraftProfile fixture() {
    SensorConfig c;
    c.channel = {"a", "Altitude", SensorKind::altitude, "m", ""};
    c.interval = 100ms; c.baseline.x() = 10; c.slope.x() = 1;
    auto second = c; second.channel.sensor_id = "b"; second.interval = 150ms;
    return {"Generic fixture", "user_defined", {c, second}};
}
}
TEST(Simulation, MixedIntervalsTieOrderSequenceAndHalfOpenDuration) {
    Simulation sim(fixture(), 301ms);
    const std::array<SimulationTime, 7> times{0ms, 0ms, 100ms, 150ms, 200ms, 300ms, 300ms};
    const std::array<std::string, 7> ids{"a", "b", "a", "b", "a", "a", "b"};
    for (std::size_t i = 0; i < times.size(); ++i) {
        auto m = sim.next(); ASSERT_TRUE(m);
        EXPECT_EQ(m->timestamp, times[i]); EXPECT_EQ(m->channel.sensor_id, ids[i]); EXPECT_EQ(m->sequence, i);
        EXPECT_DOUBLE_EQ(std::get<double>(*m->value), 10 + std::chrono::duration<double>(times[i]).count());
    }
    EXPECT_FALSE(sim.next()); EXPECT_FALSE(sim.next());
    Simulation end(fixture(), 100ms);
    ASSERT_TRUE(end.next()); ASSERT_TRUE(end.next()); EXPECT_FALSE(end.next());
}
TEST(Simulation, FaultsStillOccupyScheduledSlots) {
    auto p = fixture(); p.sensors[0].faults.forced = InjectedFault::missing;
    Simulation sim(p, 101ms);
    auto a = sim.next(); auto b = sim.next(); auto c = sim.next();
    ASSERT_TRUE(a); ASSERT_TRUE(b); ASSERT_TRUE(c);
    EXPECT_EQ(a->validity, Validity::missing); EXPECT_EQ(b->validity, Validity::valid);
    EXPECT_EQ(c->sequence, 2); EXPECT_EQ(c->timestamp, 100ms);
}
TEST(Simulation, ValidatesRunBoundsAndAvoidsIntervalOverflow) {
    EXPECT_THROW((Simulation(fixture(), 0ns)), std::invalid_argument);
    EXPECT_THROW((Simulation(fixture(), 25h)), std::invalid_argument);
    auto p = fixture(); p.sensors[0].interval = 1ns;
    EXPECT_THROW((Simulation(p, 1s)), std::invalid_argument);
    p.sensors.resize(1); p.sensors[0].interval = SimulationTime(std::numeric_limits<std::int64_t>::max());
    Simulation sim(p, 1s); EXPECT_TRUE(sim.next()); EXPECT_FALSE(sim.next());
}
TEST(MeasurementQueue, BoundedRejectNewestStatisticsAndDrainAfterClose) {
    MeasurementQueue queue(1);
    Measurement a; a.sequence = 7;
    EXPECT_TRUE(queue.try_push(a)); a.sequence = 8;
    EXPECT_FALSE(queue.try_push(a)); queue.close(); queue.close();
    EXPECT_FALSE(queue.try_push(a));
    auto m = queue.wait_pop(); ASSERT_TRUE(m); EXPECT_EQ(m->sequence, 7);
    EXPECT_FALSE(queue.wait_pop());
    auto stats = queue.statistics(); EXPECT_EQ(stats.accepted, 1); EXPECT_EQ(stats.consumed, 1);
    EXPECT_EQ(stats.rejected, 2); EXPECT_EQ(stats.high_watermark, 1);
    EXPECT_THROW(MeasurementQueue(0), std::invalid_argument);
    EXPECT_THROW(MeasurementQueue(1000001), std::invalid_argument);
}
TEST(MeasurementQueue, CloseReleasesWaitingConsumerAndProducer) {
    MeasurementQueue empty(1), full(1);
    full.try_push({});
    auto consumer = std::async(std::launch::async, [&] { return empty.wait_pop(); });
    auto producer = std::async(std::launch::async, [&] { return full.push({}); });
    empty.close(); full.close();
    EXPECT_EQ(consumer.wait_for(2s), std::future_status::ready);
    EXPECT_EQ(producer.wait_for(2s), std::future_status::ready);
    EXPECT_FALSE(consumer.get()); EXPECT_FALSE(producer.get());
}
TEST(Acquisition, ConcurrentHandoffMatchesSynchronousSimulationWithoutLoss) {
    auto p = fixture(); p.sensors[0].noise_stddev = 1; p.sensors[1].faults.invalid_probability = 0.2;
    Simulation expected(p, 10s);
    Acquisition actual(p, 10s, 1);
    std::uint64_t count = 0;
    while (auto m = actual.wait_pop()) {
        auto reference = expected.next(); ASSERT_TRUE(reference);
        EXPECT_EQ(m->sequence, reference->sequence); EXPECT_EQ(m->timestamp, reference->timestamp);
        EXPECT_EQ(m->channel.sensor_id, reference->channel.sensor_id); EXPECT_EQ(m->validity, reference->validity);
        EXPECT_EQ(m->value.has_value(), reference->value.has_value());
        if (m->value && reference->value) EXPECT_EQ(std::get<double>(*m->value), std::get<double>(*reference->value));
        ++count;
    }
    actual.finish(); EXPECT_FALSE(expected.next());
    auto stats = actual.statistics(); EXPECT_EQ(stats.accepted, count); EXPECT_EQ(stats.consumed, count);
    EXPECT_EQ(stats.rejected, 0); EXPECT_EQ(stats.high_watermark, 1);
}
TEST(Acquisition, StopAndDestructorJoinEvenWithoutAConsumer) {
    for (int i = 0; i < 100; ++i) {
        Acquisition acquisition(fixture(), 24h, 1);
        acquisition.stop(); acquisition.stop(); acquisition.finish();
        EXPECT_LE(acquisition.statistics().accepted, 1);
    }
    { Acquisition acquisition(fixture(), 24h, 1); }
}
