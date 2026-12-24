#pragma once
#include "aerotest/acquisition.hpp"
#include <cstdint>
#include <memory>
#include <ostream>
#include <span>

namespace aerotest {
struct ServerOptions {
    std::uint16_t port{45454}; // Zero selects an OS-assigned port for tests.
    std::chrono::milliseconds handshake_timeout{3000};
    std::chrono::milliseconds idle_timeout{10000};
    std::chrono::milliseconds send_timeout{3000};
    std::size_t outbound_bytes{4 * 1024 * 1024};
    AcquisitionOptions acquisition{std::chrono::seconds(30),256,BufferOverflowPolicy::block,true};
};
// Owns Winsock, listener and I/O worker through RAII. The I/O worker alone owns
// lifecycle commands; a joined consumer accesses only thread-safe DAQ read APIs.
class TelemetryServer {
public:
    TelemetryServer(AircraftProfile profile, ServerOptions options = {});
    ~TelemetryServer();
    TelemetryServer(const TelemetryServer&) = delete;
    TelemetryServer& operator=(const TelemetryServer&) = delete;
    void start(); // Synchronous bind/listen failure; no partially started worker.
    void stop(); // Idempotent, bounded select/send waits, joins all workers.
    std::uint16_t port() const;
    std::string failure() const; // Unexpected background error, empty on normal stop.
private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};
int run_server_demo(std::span<const std::string_view> arguments, std::ostream& output, std::ostream& errors);
} // namespace aerotest
