#include "aerotest/application.hpp"

#include <Eigen/Core>
#include <ostream>

#if defined(_MSVC_LANG)
static_assert(_MSVC_LANG >= 202002L, "AeroTest requires C++20");
#else
static_assert(__cplusplus >= 202002L, "AeroTest requires C++20");
#endif

#ifndef AEROTEST_VERSION
#define AEROTEST_VERSION "unknown"
#endif

namespace aerotest {

int run_application(const std::span<const std::string_view> arguments,
                    std::ostream& output, std::ostream& errors) {
    if (arguments.size() == 1 && arguments.front() == "--version") {
        output << "AeroTest backend " << AEROTEST_VERSION << '\n';
        return 0;
    }
    if (arguments.size() == 1 && arguments.front() == "--help") {
        output << "Usage: aerotest_backend [--help | --version]\n"
                  "Phase 1 startup only; synthetic acquisition is not implemented.\n";
        return 0;
    }
    if (!arguments.empty()) {
        errors << "Unsupported arguments. Use --help for usage.\n";
        return 2;
    }
    output << "AeroTest backend " << AEROTEST_VERSION << '\n'
           << "Phase 1 initialization complete (C++20, Eigen "
           << EIGEN_WORLD_VERSION << '.' << EIGEN_MAJOR_VERSION << '.'
           << EIGEN_MINOR_VERSION << ").\n"
              "Synthetic telemetry and offline engineering analysis project.\n"
              "Acquisition and local IPC are not implemented yet.\n";
    return 0;
}

}  // namespace aerotest
