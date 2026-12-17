#include "aerotest/application.hpp"

#include <gtest/gtest.h>
#include <array>
#include <sstream>

TEST(BackendStartup, ReportsInitializationWithoutStartingTelemetry) {
    std::ostringstream output;
    std::ostringstream errors;
    EXPECT_EQ(aerotest::run_application({}, output, errors), 0);
    EXPECT_NE(output.str().find("Phase 1 initialization complete"), std::string::npos);
    EXPECT_NE(output.str().find("Eigen"), std::string::npos);
    EXPECT_TRUE(errors.str().empty());
}

TEST(BackendStartup, ProvidesVersion) {
    const std::array<std::string_view, 1> arguments{"--version"};
    std::ostringstream output;
    std::ostringstream errors;
    EXPECT_EQ(aerotest::run_application(arguments, output, errors), 0);
    EXPECT_NE(output.str().find("AeroTest backend"), std::string::npos);
    EXPECT_TRUE(errors.str().empty());
}

TEST(BackendStartup, RejectsUnsupportedArguments) {
    const std::array<std::string_view, 1> arguments{"--start-telemetry"};
    std::ostringstream output;
    std::ostringstream errors;
    EXPECT_EQ(aerotest::run_application(arguments, output, errors), 2);
    EXPECT_TRUE(output.str().empty());
    EXPECT_NE(errors.str().find("Unsupported arguments"), std::string::npos);
}
