#include "aerotest/sensor.hpp"
#include "aerotest/measurement_math.hpp"
#include <gtest/gtest.h>
#include <array>
#include <cmath>
#include <limits>

using namespace aerotest;
using namespace std::chrono_literals;
namespace {
SensorConfig config(SensorKind kind = SensorKind::altitude) {
    SensorConfig c;
    c.channel = {"sensor-1", "Synthetic", kind, std::string(canonical_unit(kind)),
                 is_vector(kind) ? "synthetic_xyz" : ""};
    c.baseline.x() = 1;
    return c;
}
}
TEST(Sensors, AllKindsHaveCorrectTypeUnitsIdentityAndTimestamp) {
    const std::array<std::string_view, 9> units{"m", "m/s", "rad/s", "K", "Pa", "1", "m/s^2", "rad/s", "1"};
    for (int i = 0; i < 9; ++i) {
        auto c = config(static_cast<SensorKind>(i));
        SyntheticSensor sensor(c);
        auto m = sensor.sample(2s);
        EXPECT_EQ(m.channel.sensor_id, "sensor-1");
        EXPECT_EQ(m.channel.unit, units[i]);
        EXPECT_EQ(m.timestamp, 2s);
        EXPECT_EQ(m.validity, Validity::valid);
        ASSERT_TRUE(m.value);
        if (is_vector(c.channel.kind)) EXPECT_TRUE(std::holds_alternative<Eigen::Vector3d>(*m.value));
        else if (c.channel.kind == SensorKind::gps_status) EXPECT_TRUE(std::get<bool>(*m.value));
        else EXPECT_DOUBLE_EQ(std::get<double>(*m.value), 1);
    }
}
TEST(Sensors, LinearSignalUsesSimulationSeconds) {
    auto c = config(); c.baseline.x() = 100; c.slope.x() = 4;
    SyntheticSensor sensor(c);
    EXPECT_DOUBLE_EQ(std::get<double>(*sensor.sample(1500ms).value), 106);
}
TEST(Sensors, VectorSignalAppliesMatrixBeforeNoise) {
    auto c = config(SensorKind::accelerometer);
    c.baseline = {1, 2, 3}; c.slope = {2, 0, -1};
    c.transform << 0, -1, 0, 1, 0, 0, 0, 0, 2;
    SyntheticSensor sensor(c);
    const auto value = std::get<Eigen::Vector3d>(*sensor.sample(2s).value);
    EXPECT_TRUE(value.isApprox(Eigen::Vector3d(-2, 5, 2), 1e-14));
}
TEST(Sensors, FixedSeedsReproduceNoiseAndFaultsExactly) {
    auto c = config(SensorKind::gyroscope);
    c.noise_stddev = 0.5; c.faults = {0.2, 0.3, InjectedFault::none};
    SyntheticSensor a(c), b(c);
    for (int i = 0; i < 200; ++i) {
        auto left = a.sample(SimulationTime(i)), right = b.sample(SimulationTime(i));
        ASSERT_EQ(left.validity, right.validity);
        ASSERT_EQ(left.injected_fault, right.injected_fault);
        ASSERT_EQ(left.value.has_value(), right.value.has_value());
        if (left.value) EXPECT_EQ(std::get<Eigen::Vector3d>(*left.value), std::get<Eigen::Vector3d>(*right.value));
    }
}
TEST(Sensors, DifferentSeedsProduceDifferentNoise) {
    auto c = config(); c.noise_stddev = 1;
    SyntheticSensor a(c); ++c.seed; SyntheticSensor b(c);
    EXPECT_NE(std::get<double>(*a.sample(0ns).value), std::get<double>(*b.sample(0ns).value));
}
TEST(Sensors, GaussianNoiseHasExpectedMeanAndVariance) {
    auto c = config(); c.baseline.x() = 10; c.noise_stddev = 2;
    SyntheticSensor sensor(c);
    double sum = 0, square = 0;
    constexpr int n = 20000;
    for (int i = 0; i < n; ++i) {
        const double residual = std::get<double>(*sensor.sample(SimulationTime(i)).value) - 10;
        sum += residual; square += residual * residual;
    }
    EXPECT_NEAR(sum / n, 0, 0.06);
    EXPECT_NEAR(square / n, 4, 0.15);
}
TEST(Sensors, MissingAndInvalidHaveNoPayloadAndRetainFaultProvenance) {
    for (auto fault : {InjectedFault::missing, InjectedFault::invalid}) {
        auto c = config(); c.faults.forced = fault;
        auto m = SyntheticSensor(c).sample(0ns);
        EXPECT_FALSE(m.value);
        EXPECT_EQ(m.injected_fault, fault);
        EXPECT_EQ(m.validity, fault == InjectedFault::missing ? Validity::missing : Validity::invalid);
        c.faults.forced = InjectedFault::none;
        if (fault == InjectedFault::missing) c.faults.missing_probability = 1;
        else c.faults.invalid_probability = 1;
        EXPECT_EQ(SyntheticSensor(c).sample(0ns).injected_fault, fault);
    }
}
TEST(Sensors, GpsFalseIsValidAndDistinctFromMissing) {
    auto c = config(SensorKind::gps_status); c.baseline.x() = 0;
    auto m = SyntheticSensor(c).sample(0ns);
    EXPECT_EQ(m.validity, Validity::valid);
    ASSERT_TRUE(m.value);
    EXPECT_FALSE(std::get<bool>(*m.value));
}
TEST(Sensors, RejectsInvalidConfigurations) {
    auto c = config(); c.interval = 0ns; EXPECT_THROW(SyntheticSensor{c}, std::invalid_argument);
    c = config(); c.interval = -1ns; EXPECT_THROW(SyntheticSensor{c}, std::invalid_argument);
    c = config(); c.channel.sensor_id.clear(); EXPECT_THROW(SyntheticSensor{c}, std::invalid_argument);
    c = config(); c.channel.unit = "ft"; EXPECT_THROW(SyntheticSensor{c}, std::invalid_argument);
    c = config(); c.noise_stddev = -1; EXPECT_THROW(SyntheticSensor{c}, std::invalid_argument);
    c = config(); c.baseline.x() = std::numeric_limits<double>::infinity(); EXPECT_THROW(SyntheticSensor{c}, std::invalid_argument);
    c = config(); c.faults.missing_probability = 0.7; c.faults.invalid_probability = 0.4;
    EXPECT_THROW(SyntheticSensor{c}, std::invalid_argument);
    c = config(); c.faults.invalid_probability = -0.1; EXPECT_THROW(SyntheticSensor{c}, std::invalid_argument);
    c = config(); c.faults.missing_probability = std::numeric_limits<double>::quiet_NaN();
    EXPECT_THROW(SyntheticSensor{c}, std::invalid_argument);
    c = config(); c.baseline.y() = 1; EXPECT_THROW(SyntheticSensor{c}, std::invalid_argument);
    c = config(); c.baseline.y() = 1e-200; EXPECT_THROW(SyntheticSensor{c}, std::invalid_argument);
    c = config(SensorKind::gps_status); c.noise_stddev = 1; EXPECT_THROW(SyntheticSensor{c}, std::invalid_argument);
    c = config(SensorKind::gps_status); c.baseline.x() = 2; EXPECT_THROW(SyntheticSensor{c}, std::invalid_argument);
    c = config(SensorKind::gyroscope); c.channel.frame.clear(); EXPECT_THROW(SyntheticSensor{c}, std::invalid_argument);
}
TEST(Sensors, RejectsNegativeRepeatedAndBackwardTimestamps) {
    SyntheticSensor sensor(config());
    EXPECT_THROW(sensor.sample(-1ns), std::invalid_argument);
    sensor.sample(2ns);
    EXPECT_THROW(sensor.sample(2ns), std::invalid_argument);
    EXPECT_THROW(sensor.sample(1ns), std::invalid_argument);
    EXPECT_NO_THROW(sensor.sample(3ns));
}
TEST(Sensors, ArithmeticOverflowIsObservedInvalidityWithoutInjectedFault) {
    auto c = config(); c.slope.x() = std::numeric_limits<double>::max();
    auto m = SyntheticSensor(c).sample(2s);
    EXPECT_EQ(m.validity, Validity::invalid);
    EXPECT_EQ(m.injected_fault, InjectedFault::none);
    EXPECT_FALSE(m.value);
}
TEST(MeasurementMath, KnownVectorAndMatrixReferences) {
    EXPECT_DOUBLE_EQ(vector_magnitude({3, 4, 12}), 13);
    EXPECT_DOUBLE_EQ(vector_dot({1, 2, 3}, {4, -5, 6}), 12);
    EXPECT_EQ(vector_cross({1, 0, 0}, {0, 1, 0}), Eigen::Vector3d(0, 0, 1));
    Eigen::Matrix3d matrix; matrix << 1, 2, 0, 0, -1, 0, 0, 0, 3;
    EXPECT_EQ(map_vector(matrix, {2, 3, 4}), Eigen::Vector3d(8, -3, 12));
    EXPECT_DOUBLE_EQ(vector_magnitude(Eigen::Vector3d::Zero()), 0);
}
TEST(MeasurementMath, RejectsNonfiniteInputsAndOverflow) {
    Eigen::Vector3d bad(std::numeric_limits<double>::quiet_NaN(), 0, 0);
    EXPECT_THROW(vector_magnitude(bad), std::invalid_argument);
    EXPECT_THROW(vector_dot(bad, Eigen::Vector3d::Zero()), std::invalid_argument);
    Eigen::Matrix3d matrix = Eigen::Matrix3d::Identity(); matrix(0, 0) = std::numeric_limits<double>::infinity();
    EXPECT_THROW(map_vector(matrix, Eigen::Vector3d::Zero()), std::invalid_argument);
    EXPECT_THROW(vector_dot(Eigen::Vector3d::Constant(1e308), Eigen::Vector3d::Constant(1e308)), std::overflow_error);
}
