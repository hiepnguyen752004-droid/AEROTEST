#include "aerotest/acquisition.hpp"
#include <gtest/gtest.h>
#include <array>
#include <future>
#include <limits>
#include <set>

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

TEST(MeasurementQueue, ConcurrentProducersAndConsumerPreserveEveryRecord) {
    MeasurementQueue queue(7);
    auto consumer = std::async(std::launch::async, [&] {
        std::set<std::uint64_t> sequences;
        while (auto m = queue.wait_pop()) sequences.insert(m->sequence);
        return sequences;
    });
    {
        std::vector<std::jthread> producers;
        for (std::uint64_t p = 0; p < 4; ++p) producers.emplace_back([&, p] {
            for (std::uint64_t i = 0; i < 500; ++i) {
                Measurement m; m.sequence = p * 500 + i;
                EXPECT_TRUE(queue.push(m));
            }
        });
    }
    queue.close();
    const auto sequences = consumer.get();
    EXPECT_EQ(sequences.size(), 2000);
    EXPECT_EQ(*sequences.begin(), 0); EXPECT_EQ(*sequences.rbegin(), 1999);
    const auto stats = queue.statistics();
    EXPECT_EQ(stats.accepted, 2000); EXPECT_EQ(stats.consumed, 2000);
    EXPECT_EQ(stats.size, 0); EXPECT_EQ(stats.capacity, 7);
    EXPECT_LE(stats.high_watermark, 7); EXPECT_EQ(stats.dropped, 0);
}

TEST(MeasurementQueue, StopTokenReleasesFullProducerWithoutClosingOrDropping) {
    MeasurementQueue queue(1); ASSERT_TRUE(queue.push({}));
    std::stop_source stop;
    auto blocked = std::async(std::launch::async, [&] { return queue.push({}, stop.get_token()); });
    stop.request_stop();
    ASSERT_EQ(blocked.wait_for(2s), std::future_status::ready);
    EXPECT_FALSE(blocked.get());
    EXPECT_EQ(queue.statistics().rejected, 0); EXPECT_EQ(queue.statistics().dropped, 0);
    EXPECT_TRUE(queue.wait_pop()); EXPECT_TRUE(queue.try_push({}));
    queue.close();
}

TEST(Daq, ExplicitStartPauseBarrierResumeAndMixedRateBatches) {
    Acquisition daq(fixture(), AcquisitionOptions{301ms, 1});
    EXPECT_EQ(daq.state(), AcquisitionState::ready);
    EXPECT_EQ(daq.acquisition_statistics().total, 0);
    EXPECT_THROW(daq.pause(), std::logic_error);
    EXPECT_THROW(daq.resume(), std::logic_error);
    EXPECT_THROW(daq.finish(), std::logic_error);
    daq.start(); EXPECT_THROW(daq.start(), std::logic_error);
    auto first = daq.wait_pop(); ASSERT_TRUE(first); EXPECT_EQ(first->sequence, 0);
    daq.pause(); daq.pause();
    EXPECT_EQ(daq.state(), AcquisitionState::paused);
    EXPECT_THROW(daq.finish(), std::logic_error);
    const auto paused = daq.acquisition_statistics();
    std::this_thread::sleep_for(20ms);
    EXPECT_EQ(daq.acquisition_statistics().total, paused.total);
    EXPECT_EQ(daq.acquisition_statistics().duration_seconds, paused.duration_seconds);
    daq.resume();
    const auto batch = daq.wait_batch(20);
    daq.finish();
    ASSERT_EQ(batch.size(), 6);
    for (std::size_t i = 0; i < batch.size(); ++i) EXPECT_EQ(batch[i].sequence, i + 1);
    const auto stats = daq.acquisition_statistics();
    EXPECT_EQ(daq.state(), AcquisitionState::completed);
    EXPECT_EQ(stats.total, 7); EXPECT_EQ(stats.valid, 7); EXPECT_EQ(stats.invalid, 0);
    EXPECT_EQ(stats.missing, 0); EXPECT_EQ(stats.dropped, 0);
    EXPECT_EQ(stats.buffer.size, 0); EXPECT_EQ(stats.buffer_utilization, 0);
    EXPECT_EQ(stats.simulation_duration, 300ms);
    EXPECT_GT(stats.duration_seconds, 0); EXPECT_GT(stats.actual_sampling_frequency_hz, 0);
    EXPECT_THROW(daq.wait_batch(0), std::invalid_argument);
    EXPECT_THROW(daq.start(), std::logic_error);
    EXPECT_THROW(daq.pause(), std::logic_error);
    EXPECT_THROW(daq.resume(), std::logic_error);
    daq.stop(); EXPECT_EQ(daq.state(), AcquisitionState::completed);
}

TEST(Daq, RejectNewestIsBoundedAndDropsAreNotMissingSensorSamples) {
    Acquisition daq(fixture(), AcquisitionOptions{301ms, 2, BufferOverflowPolicy::reject_newest});
    daq.start(); daq.finish(); // Nonblocking overflow needs no concurrent consumer.
    const auto stats = daq.acquisition_statistics();
    EXPECT_EQ(stats.total, 7); EXPECT_EQ(stats.valid, 7);
    EXPECT_EQ(stats.dropped, 5); EXPECT_EQ(stats.missing, 0);
    EXPECT_EQ(stats.buffer.accepted, 2); EXPECT_EQ(stats.buffer.size, 2);
    EXPECT_EQ(stats.buffer.high_watermark, 2); EXPECT_EQ(stats.buffer_utilization, 1);
    auto batch = daq.wait_batch(5); ASSERT_EQ(batch.size(), 2);
    EXPECT_EQ(batch[0].sequence, 0); EXPECT_EQ(batch[1].sequence, 1);
}

TEST(Daq, MissingAndInvalidFaultsRetainProvenanceAndExactStatistics) {
    auto profile = fixture();
    profile.sensors[0].faults.forced = InjectedFault::missing;
    profile.sensors[1].faults.forced = InjectedFault::invalid;
    Acquisition daq(profile, 301ms, 8);
    auto records = daq.wait_batch(10); daq.finish();
    ASSERT_EQ(records.size(), 7);
    EXPECT_EQ(records[0].validity, Validity::missing);
    EXPECT_EQ(records[0].injected_fault, InjectedFault::missing);
    EXPECT_EQ(records[1].injected_fault, InjectedFault::invalid);
    for (const auto& m : records) EXPECT_FALSE(m.findings.invalid());
    auto stats = daq.acquisition_statistics();
    EXPECT_EQ(stats.total, 7); EXPECT_EQ(stats.valid, 0); EXPECT_EQ(stats.invalid, 7);
    EXPECT_EQ(stats.missing, 4); EXPECT_EQ(stats.duplicates, 0);
}

TEST(Daq, PacedSamplingExcludesPauseAndWaitsForSessionEndpoint) {
    auto profile = fixture(); profile.sensors.resize(1); profile.sensors[0].interval = 50ms;
    Acquisition daq(profile, AcquisitionOptions{150ms, 1, BufferOverflowPolicy::block, true});
    daq.start();
    auto first = daq.wait_pop(); ASSERT_TRUE(first); EXPECT_EQ(first->timestamp, 0ms);
    daq.pause(); const auto frozen = daq.acquisition_statistics();
    std::this_thread::sleep_for(30ms);
    EXPECT_EQ(daq.acquisition_statistics().duration_seconds, frozen.duration_seconds);
    daq.resume();
    auto remaining = daq.wait_batch(5); daq.finish();
    ASSERT_EQ(remaining.size(), 2);
    EXPECT_EQ(remaining[0].timestamp, 50ms); EXPECT_EQ(remaining[1].timestamp, 100ms);
    const auto stats = daq.acquisition_statistics();
    EXPECT_GE(stats.duration_seconds, 0.150);
    EXPECT_DOUBLE_EQ(stats.actual_sampling_frequency_hz, 3.0 / stats.duration_seconds);
    EXPECT_LE(stats.actual_sampling_frequency_hz, 20.0);
}

TEST(Daq, StopWhilePausedOrPacingAndDestroyReadyInstance) {
    { Acquisition ready(fixture(), AcquisitionOptions{}); }
    for (bool paced : {false, true}) {
        Acquisition daq(fixture(), AcquisitionOptions{24h, 1, BufferOverflowPolicy::block, paced});
        daq.start(); ASSERT_TRUE(daq.wait_pop()); daq.pause();
        daq.stop(); daq.stop(); daq.finish();
        EXPECT_EQ(daq.state(), AcquisitionState::stopped);
        while (daq.wait_pop()) {}
        EXPECT_THROW(daq.start(), std::logic_error);
    }
    auto p = fixture(); p.sensors.resize(1); p.sensors[0].interval = 1h;
    Acquisition waiting(p, AcquisitionOptions{2h, 1, BufferOverflowPolicy::block, true});
    waiting.start(); ASSERT_TRUE(waiting.wait_pop()); waiting.stop();
    EXPECT_EQ(waiting.state(), AcquisitionState::stopped);
}

namespace {
Measurement record(const AircraftProfile& profile, std::uint64_t sequence, SimulationTime time) {
    Measurement m;
    m.channel = profile.sensors[0].channel; m.sequence = sequence; m.timestamp = time; m.value = 10.0;
    return m;
}
}
TEST(MeasurementValidator, MissingSlotsSequenceGapsAndReplayDoNotDoubleCount) {
    const auto profile = fixture(); MeasurementValidator validator(profile);
    auto first = record(profile, 2, 0ns);
    EXPECT_EQ(validator.validate(first).missing_before, 2);
    auto missing = record(profile, 3, 100ms); missing.value.reset(); missing.validity = Validity::missing;
    auto f = validator.validate(missing);
    EXPECT_EQ(f.missing_before, 0); EXPECT_FALSE(f.invalid()); EXPECT_EQ(missing.validity, Validity::missing);
    auto next = record(profile, 6, 200ms);
    EXPECT_EQ(validator.validate(next).missing_before, 2);
    auto replay = record(profile, 2, 0ns);
    EXPECT_TRUE(validator.validate(replay).duplicate_sequence);
    EXPECT_EQ(replay.validity, Validity::invalid);
    auto after = record(profile, 7, 300ms);
    EXPECT_FALSE(validator.validate(after).invalid());
}

TEST(MeasurementValidator, RejectsNegativeRepeatedBackwardAndOffGridTimeButAllowsCrossSensorTies) {
    auto p = fixture(); MeasurementValidator v(p);
    auto a = record(p, 0, 0ns); EXPECT_FALSE(v.validate(a).invalid());
    auto b = a; b.sequence = 1; b.channel = p.sensors[1].channel;
    EXPECT_FALSE(v.validate(b).invalid());
    for (auto time : std::array<SimulationTime, 4>{-1ns, 0ns, 51ms, 100ms}) {
        auto m = record(p, ++b.sequence, time);
        if (time == 100ms) EXPECT_FALSE(v.validate(m).invalid_timestamp);
        else EXPECT_TRUE(v.validate(m).invalid_timestamp);
    }
    auto backwards = record(p, ++b.sequence, 0ns);
    EXPECT_TRUE(v.validate(backwards).invalid_timestamp);
}

TEST(MeasurementValidator, ChecksIdentityUnitsKindFramePayloadAndNonfiniteScalars) {
    const auto p = fixture();
    for (int fault = 0; fault < 9; ++fault) {
        MeasurementValidator v(p); auto m = record(p, 0, 0ns);
        switch (fault) {
        case 0: m.channel.sensor_id = "unknown"; break;
        case 1: m.channel.unit = "ft"; break;
        case 2: m.channel.kind = SensorKind::pressure; break;
        case 3: m.channel.frame = "wrong"; break;
        case 4: m.value = true; break;
        case 5: m.value.reset(); break;
        case 6: m.value = std::numeric_limits<double>::quiet_NaN(); break;
        case 7: m.value = std::numeric_limits<double>::infinity(); break;
        case 8: m.channel.name = "wrong"; break;
        }
        const auto f = v.validate(m);
        EXPECT_TRUE(f.invalid()) << fault; EXPECT_EQ(m.validity, Validity::invalid);
        EXPECT_EQ(m.source_validity, Validity::valid);
        EXPECT_EQ(m.injected_fault, InjectedFault::none);
    }
}

TEST(MeasurementValidator, VectorAndBooleanPayloadsAndSourceQualityArePreserved) {
    auto p = fixture(); p.sensors.resize(1);
    p.sensors[0].channel = {"a", "Acceleration", SensorKind::accelerometer, "m/s^2", "synthetic_xyz"};
    MeasurementValidator validator(p);
    auto vector = record(p, 0, 0ns); vector.value = Eigen::Vector3d(1, 2, 3);
    EXPECT_FALSE(validator.validate(vector).invalid());
    vector.sequence = 1; vector.timestamp = 100ms;
    vector.value = Eigen::Vector3d(1, std::numeric_limits<double>::infinity(), 3);
    EXPECT_TRUE(validator.validate(vector).non_finite);
    vector.sequence = 2; vector.timestamp = 200ms; vector.value.reset();
    vector.validity = Validity::invalid; vector.injected_fault = InjectedFault::invalid;
    EXPECT_FALSE(validator.validate(vector).invalid());
    EXPECT_EQ(vector.validity, Validity::invalid); EXPECT_EQ(vector.injected_fault, InjectedFault::invalid);
    p.sensors[0].baseline.setZero();
    p.sensors[0].slope.setZero();
    p.sensors[0].channel = {"a", "GPS", SensorKind::gps_status, "1", ""};
    MeasurementValidator gps(p); auto status = record(p, 0, 0ns); status.value = false;
    EXPECT_FALSE(gps.validate(status).invalid()); EXPECT_EQ(status.validity, Validity::valid);
    status.sequence = 1; status.timestamp = 100ms; status.validity = Validity::missing;
    EXPECT_TRUE(gps.validate(status).invalid_payload); EXPECT_EQ(status.validity, Validity::missing);
}
