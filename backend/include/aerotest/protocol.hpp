#pragma once
#include "aerotest/acquisition.hpp"
#include <nlohmann/json.hpp>
#include <string>
#include <vector>

namespace aerotest::protocol {
using Json = nlohmann::json;
inline constexpr std::size_t max_frame_bytes = 1024 * 1024;
inline constexpr std::size_t max_batch_samples = 256;

class ProtocolError : public std::runtime_error {
public:
    ProtocolError(std::string code, const std::string& detail)
        : std::runtime_error(detail), code(std::move(code)) {}
    const std::string code;
};

// Bounded incremental framing; each feed is limited to a socket-sized read.
class LineFramer {
public:
    std::vector<std::string> feed(std::string_view bytes);
private:
    std::string pending_;
};
Json parse(std::string_view line);
void validate(const Json& message);
void validate_channel(const Json& channel);
void validate_sample(const Json& sample);
Json envelope(std::string_view type, Json payload, const Json& session = nullptr);
std::string encode(const Json& message);
Json channel(const ChannelMetadata& metadata);
Json measurement(const Measurement& value);
Json statistics(const AcquisitionStatistics& value);
std::string_view state_name(AcquisitionState state);
} // namespace aerotest::protocol
