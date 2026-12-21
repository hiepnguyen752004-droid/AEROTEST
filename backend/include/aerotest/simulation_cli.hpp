#pragma once
#include <iosfwd>
#include <span>
#include <string_view>

namespace aerotest {
int run_sensor_demo(std::span<const std::string_view> arguments,
                    std::ostream& output, std::ostream& errors);
}  // namespace aerotest
