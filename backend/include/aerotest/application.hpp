#pragma once

#include <iosfwd>
#include <span>
#include <string_view>

namespace aerotest {

// CLI dispatch and startup. Simulation lifecycle lives in its own module.
int run_application(std::span<const std::string_view> arguments,
                    std::ostream& output, std::ostream& errors);

}  // namespace aerotest
