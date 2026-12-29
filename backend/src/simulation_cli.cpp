#include "aerotest/simulation_cli.hpp"
#include "aerotest/acquisition.hpp"
#include <nlohmann/json.hpp>
#include <charconv>
#include <ostream>
#include <stdexcept>

namespace aerotest {
namespace {
std::int64_t positive(std::string_view text, std::int64_t maximum) {
    std::int64_t value{};
    const auto [end, error] = std::from_chars(text.data(), text.data() + text.size(), value);
    if (error != std::errc{} || end != text.data() + text.size() || value <= 0 || value > maximum)
        throw std::invalid_argument("Expected positive bounded integer CLI option");
    return value;
}
}
int run_sensor_demo(std::span<const std::string_view> arguments,
                    std::ostream& output, std::ostream& errors) {
    try {
        if (arguments.size() < 2 || arguments.size() % 2 != 0)
            throw std::invalid_argument("--simulate requires a profile and option/value pairs");
        std::int64_t milliseconds = 1000;
        std::size_t capacity = 256;
        bool duration_seen = false, capacity_seen = false;
        for (std::size_t i = 2; i < arguments.size(); i += 2) {
            if (arguments[i] == "--duration-ms" && !duration_seen) {
                milliseconds = positive(arguments[i + 1], 86400000);
                duration_seen = true;
            } else if (arguments[i] == "--queue-capacity" && !capacity_seen) {
                capacity = static_cast<std::size_t>(positive(arguments[i + 1], 1000000));
                capacity_seen = true;
            } else throw std::invalid_argument("Unknown or repeated simulation option");
        }
        const auto profile = load_profile(std::filesystem::path(arguments[1]));
        Acquisition acquisition(profile, std::chrono::milliseconds(milliseconds), capacity);
        while (auto m = acquisition.wait_pop()) {
            nlohmann::json value = nullptr;
            if (m->value) {
                if (auto v = std::get_if<double>(&*m->value)) value = *v;
                else if (auto axes = std::get_if<Eigen::Vector3d>(&*m->value))
                    value = {axes->x(), axes->y(), axes->z()};
                else value = std::get<bool>(*m->value);
            }
            const auto status = m->validity == Validity::valid ? "valid" :
                m->validity == Validity::missing ? "missing" : "invalid";
            const auto fault = m->injected_fault == InjectedFault::none ? "none" :
                m->injected_fault == InjectedFault::missing ? "missing" : "invalid";
            output << nlohmann::json{{"synthetic", true}, {"sensor_id", m->channel.sensor_id},
                {"kind", kind_name(m->channel.kind)}, {"unit", m->channel.unit},
                {"frame", m->channel.frame}, {"sim_time_ns", m->timestamp.count()},
                {"sequence", m->sequence}, {"validity", status}, {"injected_fault", fault},
                {"value", value}}.dump() << '\n';
            if (!output) throw std::runtime_error("Failed writing synthetic measurements");
        }
        acquisition.finish();
        const auto stats = acquisition.statistics();
        const auto daq = acquisition.acquisition_statistics();
        errors << "Synthetic run complete: accepted=" << stats.accepted << " consumed=" << stats.consumed
               << " rejected=" << stats.rejected << " high_watermark=" << stats.high_watermark
               << " total=" << daq.total << " valid=" << daq.valid << " invalid=" << daq.invalid
               << " missing=" << daq.missing << " dropped=" << daq.dropped
               << " active_seconds=" << daq.duration_seconds
               << " actual_hz=" << daq.actual_sampling_frequency_hz << '\n';
        return 0;
    } catch (const std::invalid_argument& error) {
        errors << "Invalid simulation configuration: " << error.what() << '\n';
        return 2;
    } catch (const std::exception& error) {
        errors << "Synthetic simulation failed: " << error.what() << '\n';
        return 1;
    }
}
}  // namespace aerotest
