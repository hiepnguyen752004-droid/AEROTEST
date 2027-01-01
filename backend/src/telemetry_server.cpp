#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <winsock2.h>
#include <ws2tcpip.h>
#include "aerotest/telemetry_server.hpp"
#include "aerotest/protocol.hpp"
#include <atomic>
#include <charconv>
#include <csignal>
#include <deque>
#include <latch>
#include <set>
#include <sstream>

namespace aerotest {
namespace {
using protocol::Json;
using Clock = std::chrono::steady_clock;
class Socket {
public:
    explicit Socket(SOCKET s = INVALID_SOCKET) : value(s) {}
    ~Socket() { if (value != INVALID_SOCKET) closesocket(value); }
    Socket(const Socket&) = delete;
    Socket& operator=(const Socket&) = delete;
    SOCKET value;
};
class Winsock {
public:
    Winsock() { WSADATA data{}; if (WSAStartup(MAKEWORD(2,2), &data)) throw std::runtime_error("WSAStartup failed"); }
    ~Winsock() { WSACleanup(); }
};
void nonblocking(SOCKET s) {
    u_long enabled = 1;
    if (ioctlsocket(s,FIONBIO,&enabled)) throw std::runtime_error("Cannot configure nonblocking socket");
}
bool ready(SOCKET s, bool write, long micros = 20000) {
    fd_set set; FD_ZERO(&set); FD_SET(s,&set);
    timeval wait{0,micros};
    const int result = select(0, write ? nullptr : &set, write ? &set : nullptr, nullptr, &wait);
    if (result == SOCKET_ERROR) throw std::runtime_error("Socket select failed");
    return result > 0;
}
std::atomic_bool interrupted{false};
void interrupt(int) { interrupted.store(true); }
// Opt-in launcher ownership: anonymous stdin pipe EOF requests the existing stop path.
// PeekNamedPipe never blocks the server loop. No command protocol is added here.
bool owner_closed_stdin() {
    DWORD available{};
    const auto input = GetStdHandle(STD_INPUT_HANDLE);
    if (PeekNamedPipe(input,nullptr,0,nullptr,&available,nullptr)) return false;
    const auto error = GetLastError();
    if (error == ERROR_BROKEN_PIPE) return true;
    throw std::runtime_error("Managed server requires a piped stdin handle");
}
}
struct TelemetryServer::Impl {
    AircraftProfile profile;
    ServerOptions options;
    Winsock runtime; // Outlives sockets and worker.
    std::unique_ptr<Socket> listener;
    std::uint16_t bound_port{};
    std::jthread worker;
    mutable std::mutex mutex;
    std::condition_variable_any space;
    std::deque<std::string> outgoing;
    std::size_t bytes{};
    std::string background_error;
    std::unique_ptr<Acquisition> acquisition;
    std::jthread consumer;
    std::atomic_bool consumer_done{true};
    std::atomic_bool consumer_failed{false};
    Json session = nullptr;
    std::uint64_t config_revision{};
    explicit Impl(AircraftProfile p, ServerOptions o) : profile(std::move(p)), options(o) {
        validate_profile(profile);
        if (o.handshake_timeout.count() <= 0 || o.idle_timeout.count() <= 0 || o.send_timeout.count() <= 0 ||
            o.outbound_bytes < protocol::max_frame_bytes || o.outbound_bytes > 16 * protocol::max_frame_bytes)
            throw std::invalid_argument("Invalid server bounds/timeouts");
        Acquisition check(profile,options.acquisition); // Validate before binding; no worker started.
    }
    bool queue(Json j, std::stop_token stop = {}, bool wait = false) {
        auto line = protocol::encode(j);
        std::unique_lock lock(mutex);
        const auto fits = [&] { return outgoing.size() < 128 && bytes + line.size() <= options.outbound_bytes; };
        if (wait && !space.wait(lock,stop,fits)) return false;
        if (!fits() || stop.stop_requested()) return false;
        bytes += line.size(); outgoing.push_back(std::move(line));
        return true;
    }
    void send(Json j) {
        if (!queue(std::move(j))) throw protocol::ProtocolError("slow_client", "Outbound communication buffer full");
    }
    std::string state() const { return acquisition ? std::string(protocol::state_name(acquisition->state())) : "ready"; }
    Json metadata() const {
        auto channels = Json::array();
        for (const auto& s : profile.sensors) {
            auto c = protocol::channel(instrumentation_metadata(profile, s.channel));
            c["interval_ns"] = s.interval.count(); c["seed"] = s.seed; c["enabled"] = s.enabled;
            c["range_min"] = s.range_min ? Json(*s.range_min) : Json(nullptr);
            c["range_max"] = s.range_max ? Json(*s.range_max) : Json(nullptr);
            c["warning_min"] = s.warning_min ? Json(*s.warning_min) : Json(nullptr);
            c["warning_max"] = s.warning_max ? Json(*s.warning_max) : Json(nullptr);
            c["noise_stddev"] = s.noise_stddev;
            channels.push_back(std::move(c));
        }
        return {{"channels",channels},{"config_revision",config_revision},{"synthetic",true},
            {"profile",Json::parse(serialize_profile(profile))},
            {"acquisition_duration_ns",options.acquisition.duration.count()}};
    }
    void cleanup() {
        consumer.request_stop(); space.notify_all();
        if (acquisition) acquisition->stop(); // Wakes consumer wait_pop, including paused acquisition.
        if (consumer.joinable()) consumer.join();
        acquisition.reset();
        consumer_failed.store(false); consumer_done.store(true);
        std::lock_guard lock(mutex);
        outgoing.clear(); bytes = 0; session = nullptr;
    }
    void collect(std::stop_token stop, Json current_session) noexcept {
        try {
            while (!stop.stop_requested()) {
                auto first = acquisition->wait_pop();
                if (!first) break;
                auto samples = Json::array({protocol::measurement(*first)});
                while (samples.size() < 32) {
                    auto next = acquisition->try_pop();
                    if (!next) break;
                    samples.push_back(protocol::measurement(*next));
                }
                for (auto& sample : samples) sample["config_revision"] = config_revision;
                auto message = samples.size() == 1 ? protocol::envelope("telemetry",{{"sample",samples[0]}},current_session) :
                    protocol::envelope("telemetry_batch",{{"samples",samples}},current_session);
                if (!queue(std::move(message),stop,true)) break;
            }
            if (!stop.stop_requested()) {
                if (acquisition->state() == AcquisitionState::failed) {
                    queue(protocol::envelope("error",{{"code","acquisition_failed"},{"detail","Acquisition worker failed"},{"fatal",true}},current_session),stop,true);
                }
                queue(protocol::envelope("status",{{"connection","connected"},{"state",state()},{"stream_drained",true}},current_session),stop,true);
            }
        } catch (...) { consumer_failed.store(true); }
        consumer_done.store(true);
    }
    void command(const Json& j, std::deque<std::string>& requests) {
        const auto id = j["request_id"].get<std::string>();
        if (std::find(requests.begin(),requests.end(),id) != requests.end())
            throw protocol::ProtocolError("duplicate_request", "Request ID was already used on this connection");
        requests.push_back(id); if (requests.size() > 256) requests.pop_front();
        const auto name = j["payload"]["name"].get<std::string>();
        if (name != "configure_profile" && !j["payload"]["arguments"].empty())
            throw protocol::ProtocolError("unsupported_arguments", "This command takes no arguments");
        if (j["session_id"] != session) throw protocol::ProtocolError("stale_session", "Resynchronize session before sending commands");
        Json result = Json::object();
        if (name == "configure_profile") {
            if (acquisition && (acquisition->state() == AcquisitionState::running ||
                acquisition->state() == AcquisitionState::paused || !consumer_done.load()))
                throw protocol::ProtocolError("invalid_transition", "Stop acquisition and wait for stream drain before applying configuration");
            const auto& args = j["payload"]["arguments"];
            if (args.size() != 2 || !args.contains("profile") || !args.contains("expected_revision") ||
                !args["expected_revision"].is_number_integer() || args["expected_revision"] != config_revision)
                throw protocol::ProtocolError("configuration_conflict", "Expected current configuration revision and a profile");
            try {
                const auto profile_bytes = args["profile"].dump();
                if (profile_bytes.size() > 262144) throw std::invalid_argument("Managed profile exceeds 256 KiB");
                std::istringstream input(profile_bytes);
                auto candidate = load_profile(input);
                Acquisition check(candidate,options.acquisition); // Validate scheduling bounds before committing.
                if (consumer.joinable()) consumer.join();
                acquisition.reset();
                profile = std::move(candidate); session=nullptr; ++config_revision;
                result={{"config_revision",config_revision},{"profile",Json::parse(serialize_profile(profile))}};
            } catch (const std::exception& error) {
                const std::string detail=error.what();
                throw protocol::ProtocolError("invalid_configuration", detail.size() <= 200 ? detail : "Invalid profile (validation details exceed protocol limit)");
            }
        } else if (name == "start") {
            if (std::none_of(profile.sensors.begin(),profile.sensors.end(),[](const auto& s) { return s.enabled; }))
                throw protocol::ProtocolError("invalid_configuration", "Enable at least one sensor before Start");
            if (acquisition && (acquisition->state() == AcquisitionState::running || acquisition->state() == AcquisitionState::paused || !consumer_done.load()))
                throw protocol::ProtocolError("invalid_transition", "Acquisition is active or still draining");
            if (consumer.joinable()) consumer.join();
            acquisition = std::make_unique<Acquisition>(profile,options.acquisition);
            session = protocol::envelope("status",Json::object())["message_id"];
            acquisition->start();
        } else if (name == "pause" || name == "resume" || name == "stop") {
            if (!acquisition || (name == "pause" && acquisition->state() != AcquisitionState::running) ||
                (name == "resume" && acquisition->state() != AcquisitionState::paused) ||
                (name == "stop" && acquisition->state() != AcquisitionState::running && acquisition->state() != AcquisitionState::paused))
                throw protocol::ProtocolError("invalid_transition", "Command is invalid in current acquisition state");
            if (name == "pause") acquisition->pause();
            else if (name == "resume") acquisition->resume();
            else acquisition->stop();
        } else if (name == "statistics") {
            result = protocol::statistics(acquisition ? acquisition->acquisition_statistics() : AcquisitionStatistics{});
            send(protocol::envelope("statistics",result,session));
        } else if (name == "metadata") {
            result = metadata(); send(protocol::envelope("sensor_metadata",result,session));
        } else if (name == "status") result = {{"connection","connected"},{"state",state()}};
        else throw protocol::ProtocolError("unsupported_command", "Command capability is not implemented");
        auto ack = protocol::envelope("ack",{{"name",name},{"state",state()},{"result",result}},session);
        ack["request_id"] = id;
        if (name == "start") {
            // Start worker before acknowledging success, but gate telemetry until ACK is queued.
            auto gate = std::make_shared<std::latch>(1);
            try {
                consumer_done.store(false); consumer_failed.store(false);
                consumer = std::jthread([this,current=session,gate](std::stop_token token) {
                    gate->wait(); collect(token,current);
                });
                send(std::move(ack));
                gate->count_down();
            } catch (...) {
                consumer.request_stop(); space.notify_all(); acquisition->stop(); gate->count_down();
                if (consumer.joinable()) consumer.join();
                consumer_done.store(true);
                throw;
            }
        } else {
            send(std::move(ack));
            if (name == "configure_profile") {
                send(protocol::envelope("sensor_metadata",metadata(),session));
                send(protocol::envelope("status",{{"connection","connected"},{"state","ready"},{"stream_drained",true}},session));
            }
        }
    }
    void client(SOCKET socket, std::stop_token stop) {
        protocol::LineFramer framer;
        bool handshaken = false;
        auto received = Clock::now(), heartbeat = received, send_started = received;
        const auto connected = received;
        std::string pending;
        std::size_t offset = 0;
        std::deque<std::string> requests;
        const int small_buffer = 16384;
        setsockopt(socket,SOL_SOCKET,SO_SNDBUF,reinterpret_cast<const char*>(&small_buffer),sizeof(small_buffer));
        try {
        while (!stop.stop_requested()) {
            auto now = Clock::now();
            if ((!handshaken && now-connected > options.handshake_timeout) || now-received > options.idle_timeout)
                throw protocol::ProtocolError("timeout", "Handshake or receive idle timeout");
            if (consumer_failed.load()) throw protocol::ProtocolError("internal_error", "Telemetry serialization failed");
            if (handshaken && now-heartbeat >= std::chrono::seconds(1)) {
                send(protocol::envelope("heartbeat",{{"reply",false}},session)); heartbeat = now;
            }
            if (ready(socket,false)) {
                char data[8192];
                const int n = recv(socket,data,sizeof(data),0);
                if (n == 0) return;
                if (n == SOCKET_ERROR) { if (WSAGetLastError() != WSAEWOULDBLOCK) return; }
                else {
                    for (const auto& line : framer.feed(std::string_view(data,static_cast<std::size_t>(n)))) {
                        Json j;
                        try {
                            j = protocol::parse(line);
                            if (j["type"] == "hello") {
                                if (handshaken) throw protocol::ProtocolError("invalid_transition", "Handshake already completed");
                                const auto& versions = j["payload"]["versions"];
                                if (std::find(versions.begin(),versions.end(),Json(1)) == versions.end())
                                    throw protocol::ProtocolError("unsupported_version", "No shared protocol version");
                                handshaken = true;
                                send(protocol::envelope("hello_ack",{{"version",1},{"capabilities",{"start","pause","resume","stop","statistics","metadata","status","configure_profile"}},
                                    {"max_frame_bytes",protocol::max_frame_bytes},{"config_revision",config_revision},{"future_controls",Json::array()}}));
                                send(protocol::envelope("sensor_metadata",metadata()));
                                send(protocol::envelope("status",{{"connection","connected"},{"state","ready"}}));
                            } else if (!handshaken) throw protocol::ProtocolError("handshake_required", "Send hello before other messages");
                            else if (j["type"] == "command") command(j,requests);
                            else if (j["type"] == "heartbeat") {
                                if (!j["payload"]["reply"].get<bool>()) send(protocol::envelope("heartbeat",{{"reply",true}},session));
                            } else throw protocol::ProtocolError("invalid_message", "Client may send hello, command or heartbeat only");
                            received = Clock::now(); // Only valid complete messages extend idle lifetime.
                        } catch (const protocol::ProtocolError& e) {
                            auto error = protocol::envelope("error",{{"code",e.code},{"detail",e.what()},{"fatal",false}},session);
                            if (j.contains("request_id") && j["request_id"].is_string()) error["request_id"] = j["request_id"];
                            send(std::move(error));
                        } catch (const std::exception&) {
                            auto error = protocol::envelope("error",{{"code","internal_error"},{"detail","Command processing failed"},{"fatal",false}},session);
                            if (j.contains("request_id")) error["request_id"] = j["request_id"];
                            send(std::move(error));
                        }
                    }
                }
            }
            if (pending.empty()) {
                std::lock_guard lock(mutex);
                if (!outgoing.empty()) {
                    pending = std::move(outgoing.front()); outgoing.pop_front(); bytes -= pending.size();
                    offset = 0; send_started = Clock::now(); space.notify_all();
                }
            }
            if (!pending.empty()) {
                if (Clock::now()-send_started > options.send_timeout) throw protocol::ProtocolError("slow_client", "Socket send deadline exceeded");
                if (ready(socket,true,0)) {
                    const int n = ::send(socket,pending.data()+offset,static_cast<int>(pending.size()-offset),0);
                    if (n == SOCKET_ERROR) { if (WSAGetLastError() != WSAEWOULDBLOCK) return; }
                    else if (n == 0) return;
                    else { offset += static_cast<std::size_t>(n); if (offset == pending.size()) pending.clear(); }
                }
            }
        }
        } catch (const protocol::ProtocolError& error) {
            // Do not splice an error into a partially sent frame. EOF remains authoritative.
            if (pending.empty() || offset == 0) {
                const auto line = protocol::encode(protocol::envelope("error",{{"code",error.code},
                    {"detail",error.what()},{"fatal",true}},session));
                ::send(socket,line.data(),static_cast<int>(line.size()),0);
            }
            return;
        }
        // Best-effort shutdown notification. A partial application frame is never followed by another frame.
        if (pending.empty()) {
            const auto line = protocol::encode(protocol::envelope("status",{{"connection","shutdown"},{"state",state()}},session));
            ::send(socket,line.data(),static_cast<int>(line.size()),0);
        }
    }
    void run(std::stop_token stop) noexcept {
        try {
            while (!stop.stop_requested()) {
                if (!ready(listener->value,false)) continue;
                Socket socket(accept(listener->value,nullptr,nullptr));
                if (socket.value == INVALID_SOCKET) continue;
                nonblocking(socket.value);
                try { client(socket.value,stop); }
                catch (const protocol::ProtocolError& e) {
                    // The receive or send stream may already be unusable. Close is the authoritative failure signal.
                    (void)e;
                }
                cleanup();
                shutdown(socket.value,SD_BOTH);
            }
        } catch (const std::exception& e) {
            std::lock_guard lock(mutex); background_error = e.what();
        }
        cleanup();
    }
};
TelemetryServer::TelemetryServer(AircraftProfile p, ServerOptions o) : impl_(std::make_unique<Impl>(std::move(p),o)) {}
TelemetryServer::~TelemetryServer() { stop(); }
void TelemetryServer::start() {
    if (impl_->worker.joinable() || impl_->listener) throw std::logic_error("Server already started");
    auto socket = std::make_unique<Socket>(::socket(AF_INET,SOCK_STREAM,IPPROTO_TCP));
    if (socket->value == INVALID_SOCKET) throw std::runtime_error("Cannot create listener");
    BOOL exclusive = TRUE;
    if (setsockopt(socket->value,SOL_SOCKET,SO_EXCLUSIVEADDRUSE,reinterpret_cast<const char*>(&exclusive),sizeof(exclusive)))
        throw std::runtime_error("Cannot configure exclusive listener");
    sockaddr_in address{}; address.sin_family = AF_INET; address.sin_port = htons(impl_->options.port);
    inet_pton(AF_INET,"127.0.0.1",&address.sin_addr);
    if (bind(socket->value,reinterpret_cast<sockaddr*>(&address),sizeof(address)) || listen(socket->value,1))
        throw std::runtime_error("Cannot bind/listen on 127.0.0.1 (port unavailable)");
    int length = sizeof(address);
    if (getsockname(socket->value,reinterpret_cast<sockaddr*>(&address),&length)) throw std::runtime_error("Cannot query listener port");
    nonblocking(socket->value);
    impl_->bound_port = ntohs(address.sin_port);
    impl_->listener = std::move(socket);
    try { impl_->worker = std::jthread([this](std::stop_token stop) { impl_->run(stop); }); }
    catch (...) { impl_->listener.reset(); throw; }
}
void TelemetryServer::stop() {
    impl_->worker.request_stop();
    if (impl_->worker.joinable()) impl_->worker.join();
    impl_->listener.reset();
}
std::uint16_t TelemetryServer::port() const { return impl_->bound_port; }
std::string TelemetryServer::failure() const { std::lock_guard lock(impl_->mutex); return impl_->background_error; }
int run_server_demo(std::span<const std::string_view> args, std::ostream& out, std::ostream& errors) {
    try {
        if (args.size() < 2 || args.size()%2) throw std::invalid_argument("--serve PROFILE requires option/value pairs");
        ServerOptions options;
        std::int64_t runtime_ms = 0;
        bool managed_stdin = false;
        std::set<std::string_view> used;
        for (std::size_t i=2;i<args.size();i+=2) {
            std::int64_t value{};
            const auto [end,ec] = std::from_chars(args[i+1].data(),args[i+1].data()+args[i+1].size(),value);
            if (ec != std::errc{} || end != args[i+1].data()+args[i+1].size() || value < 0 || !used.insert(args[i]).second)
                throw std::invalid_argument("Invalid or repeated server option");
            if (args[i] == "--port" && value <= 65535) options.port = static_cast<std::uint16_t>(value);
            else if (args[i] == "--duration-ms" && value > 0 && value <= 86400000) options.acquisition.duration = std::chrono::milliseconds(value);
            else if (args[i] == "--queue-capacity" && value > 0 && value <= 1000000) options.acquisition.capacity = static_cast<std::size_t>(value);
            else if (args[i] == "--server-ms" && value > 0 && value <= 86400000) runtime_ms = value;
            else if (args[i] == "--managed-stdin" && value == 1) managed_stdin = true;
            else if (args[i] == "--handshake-timeout-ms" && value > 0 && value <= 60000) options.handshake_timeout = std::chrono::milliseconds(value);
            else if (args[i] == "--idle-timeout-ms" && value > 0 && value <= 60000) options.idle_timeout = std::chrono::milliseconds(value);
            else if (args[i] == "--send-timeout-ms" && value > 0 && value <= 60000) options.send_timeout = std::chrono::milliseconds(value);
            else if (args[i] == "--outbound-bytes" && value >= 1048576 && value <= 16777216) options.outbound_bytes = static_cast<std::size_t>(value);
            else throw std::invalid_argument("Unknown/out-of-range server option");
        }
        TelemetryServer server(load_profile(std::filesystem::path(args[1])),options);
        interrupted.store(false);
        const auto old = std::signal(SIGINT,interrupt);
        server.start();
        out << "Listening on 127.0.0.1:" << server.port() << " (synthetic telemetry v1)" << std::endl;
        const auto started = Clock::now();
        while (!interrupted.load() && server.failure().empty() &&
            (!runtime_ms || Clock::now()-started < std::chrono::milliseconds(runtime_ms)) &&
            (!managed_stdin || !owner_closed_stdin())) std::this_thread::sleep_for(std::chrono::milliseconds(50));
        server.stop(); std::signal(SIGINT,old);
        if (!server.failure().empty()) throw std::runtime_error(server.failure());
        out << "Server stopped gracefully\n";
        return 0;
    } catch (const std::invalid_argument& e) { errors << "Invalid server configuration: " << e.what() << '\n'; return 2; }
    catch (const std::exception& e) { errors << "Server failed: " << e.what() << '\n'; return 1; }
}
} // namespace aerotest
