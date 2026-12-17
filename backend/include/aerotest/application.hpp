#pragma once

#include <iosfwd>
#include <span>
#include <string_view>

namespace aerotest {

// Startup only. Acquisition, networking, and engineering math belong to later phases.
int run_application(std::span<const std::string_view> arguments,
                    std::ostream& output, std::ostream& errors);

}  // namespace aerotest
