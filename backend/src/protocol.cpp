#include "aerotest/protocol.hpp"
#include <atomic>
#include <cmath>
#include <ctime>
#include <iomanip>
#include <sstream>

namespace aerotest::protocol {
namespace {
void require(bool condition, const char* detail) {
    if (!condition) throw ProtocolError("invalid_message", detail);
}
bool text(const Json& j, const char* key, bool empty = false) {
    return j.contains(key) && j[key].is_string() && j[key].get_ref<const std::string&>().size() <= 256 &&
        (empty || !j[key].get_ref<const std::string&>().empty());
}
bool natural(const Json& j) {
    return j.is_number_unsigned() || (j.is_number_integer() && j.get<std::int64_t>() >= 0);
}
bool number(const Json& j) { return j.is_number() && std::isfinite(j.get<double>()); }
std::string_view validity(Validity v) {
    return v == Validity::valid ? "valid" : v == Validity::missing ? "missing" : "invalid";
}
bool quality(const Json& j) { return j == "valid" || j == "missing" || j == "invalid"; }
void check_tree(const Json& j, int depth = 0) {
    require(depth <= 32, "JSON nesting exceeds 32");
    if (j.is_number_float()) require(std::isfinite(j.get<double>()), "Nonfinite JSON number");
    if (j.is_structured()) for (const auto& child : j) check_tree(child,depth+1);
}
}
std::vector<std::string> LineFramer::feed(std::string_view bytes) {
    if (bytes.size() > 65536) throw ProtocolError("frame_too_large", "Read chunk exceeds 65536 bytes");
    std::vector<std::string> lines;
    for (char c : bytes) {
        if (c == '\n') { lines.push_back(std::move(pending_)); pending_.clear(); }
        else {
            if (pending_.size() >= max_frame_bytes) throw ProtocolError("frame_too_large", "Frame exceeds 1 MiB");
            pending_ += c;
        }
    }
    return lines;
}
Json parse(std::string_view line) {
    if (line.size() > max_frame_bytes) throw ProtocolError("frame_too_large", "Frame exceeds 1 MiB");
    try {
        auto j = Json::parse(line, [](int depth, Json::parse_event_t, Json&) {
            if (depth > 32) throw ProtocolError("invalid_message", "JSON nesting exceeds 32");
            return true;
        });
        validate(j);
        return j;
    } catch (const Json::exception&) { throw ProtocolError("malformed_json", "Invalid JSON document"); }
}
void validate_channel(const Json& c) {
    if (c.contains("access")) require(c["access"] == "read_only", "Instrumentation measurements must be read-only");
    if (c.contains("enabled")) require(c["enabled"].is_boolean(), "Invalid channel enable state");
    for (const auto* key : {"range_min","range_max","warning_min","warning_max"})
        if (c.contains(key)) require(c[key].is_null() || number(c[key]), "Invalid channel range/threshold");
    require(c.is_object() && text(c,"sensor_id") && text(c,"name") && text(c,"kind") &&
        text(c,"unit") && text(c,"frame",true) && text(c,"value_type"), "Invalid channel metadata");
    require(c["value_type"] == "scalar" || c["value_type"] == "vector3" || c["value_type"] == "boolean",
        "Unsupported value shape");
    for (const char* key : {"role", "reference", "angle_convention", "model_version"})
        require(text(c,key,true), "Missing channel semantics");
    require(c.contains("dependencies") && c["dependencies"].is_array() && c["dependencies"].size() <= 256,
        "Invalid channel dependencies");
    for (const auto& d : c["dependencies"]) require(d.is_string() && d.get_ref<const std::string&>().size() <= 256,
        "Invalid dependency ID");
}
void validate_sample(const Json& s) {
    require(s.is_object() && s.contains("channel"), "Missing channel");
    validate_channel(s["channel"]);
    require(s.contains("sequence") && natural(s["sequence"]) && s.contains("sim_time_ns") &&
        natural(s["sim_time_ns"]) && s.contains("config_revision") && natural(s["config_revision"]), "Invalid sample counters");
    require(s.contains("validity") && quality(s["validity"]) && s.contains("source_validity") &&
        (s["source_validity"].is_null() || quality(s["source_validity"])), "Invalid validity");
    require(s.contains("injected_fault") && (s["injected_fault"] == "none" ||
        s["injected_fault"] == "missing" || s["injected_fault"] == "invalid"), "Invalid fault");
    require(s.contains("value") && s.contains("findings") && s["findings"].is_object(), "Missing value/findings");
    const auto& f = s["findings"];
    for (const char* key : {"duplicate_sequence","invalid_timestamp","non_finite","unknown_sensor","invalid_metadata","invalid_payload"})
        require(f.contains(key) && f[key].is_boolean(), "Invalid findings");
    require(f.contains("missing_before") && natural(f["missing_before"]), "Invalid missing count");
    if (f.contains("out_of_range")) require(f["out_of_range"].is_boolean(), "Invalid range finding");
    const auto& v = s["value"];
    if (v.is_null()) { require(s["validity"] != "valid", "Valid sample requires value"); return; }
    const auto& shape = s["channel"]["value_type"];
    if (shape == "scalar") require(number(v), "Invalid scalar");
    else if (shape == "boolean") require(v.is_boolean(), "Invalid boolean");
    else {
        require(v.is_array() && v.size() == 3, "Invalid vector3");
        for (const auto& x : v) require(number(x), "Invalid vector component");
    }
}
void validate(const Json& j) {
    check_tree(j);
    require(j.is_object() && j.contains("schema_version") && j["schema_version"].is_number_integer(), "Missing protocol version");
    if (j["schema_version"] != 1) throw ProtocolError("unsupported_version", "Only schema_version 1 is supported");
    require(text(j,"type") && text(j,"message_id") && text(j,"sent_at_utc") && j.contains("session_id") &&
        (j["session_id"].is_null() || text(j,"session_id")) && j.contains("payload") && j["payload"].is_object(), "Invalid envelope");
    const auto& t = j["type"];
    const auto& p = j["payload"];
    if (t == "hello") {
        require(p.contains("versions") && p["versions"].is_array() && !p["versions"].empty() && p["versions"].size() <= 8,
            "Missing supported versions");
        for (const auto& v : p["versions"]) require(v.is_number_integer(), "Invalid supported version");
    } else if (t == "hello_ack") {
        require(p.contains("version") && p["version"] == 1 && p.contains("capabilities") && p["capabilities"].is_array() &&
            p["capabilities"].size() <= 64 && p.contains("max_frame_bytes") && natural(p["max_frame_bytes"]), "Invalid handshake response");
        for (const auto& c : p["capabilities"]) require(c.is_string() && !c.get_ref<const std::string&>().empty() &&
            c.get_ref<const std::string&>().size() <= 256, "Invalid capability");
    } else if (t == "command") {
        require(text(j,"request_id") && text(p,"name") && p.contains("arguments") && p["arguments"].is_object(), "Invalid command");
    } else if (t == "ack") {
        require(text(j,"request_id") && text(p,"name") && text(p,"state") && p.contains("result") && p["result"].is_object(), "Invalid acknowledgment");
    } else if (t == "error") {
        require(text(p,"code") && text(p,"detail") && p.contains("fatal") && p["fatal"].is_boolean(), "Invalid error");
        require(!j.contains("request_id") || text(j,"request_id"), "Invalid error correlation");
    } else if (t == "telemetry") { require(p.contains("sample"), "Missing sample"); validate_sample(p["sample"]); }
    else if (t == "telemetry_batch") {
        require(p.contains("samples") && p["samples"].is_array() && !p["samples"].empty() && p["samples"].size() <= max_batch_samples, "Invalid batch");
        for (const auto& s : p["samples"]) validate_sample(s);
    } else if (t == "sensor_metadata") {
        if (p.contains("acquisition_duration_ns"))
            require(natural(p["acquisition_duration_ns"]) && p["acquisition_duration_ns"] > 0 &&
                p["acquisition_duration_ns"] <= 86400000000000ULL, "Invalid acquisition duration");
        require(p.contains("channels") && p["channels"].is_array() && p["channels"].size() <= 256, "Invalid catalog");
        for (const auto& c : p["channels"]) validate_channel(c);
    } else if (t == "statistics") {
        for (const char* key : {"total","valid","invalid","missing","duplicates","dropped"})
            require(p.contains(key) && natural(p[key]), "Invalid statistics counter");
        require(p.contains("buffer") && p["buffer"].is_object(), "Missing buffer statistics");
    } else if (t == "status") require(text(p,"connection") && text(p,"state"), "Invalid status");
    else if (t == "heartbeat") require(p.contains("reply") && p["reply"].is_boolean(), "Invalid heartbeat");
    else throw ProtocolError("invalid_message", "Unknown message type");
}
Json envelope(std::string_view type, Json payload, const Json& session) {
    static std::atomic_uint64_t next{0};
    const auto now = std::chrono::system_clock::now();
    const auto epoch = std::chrono::duration_cast<std::chrono::microseconds>(now.time_since_epoch()).count();
    const auto time = std::chrono::system_clock::to_time_t(now);
    std::tm utc{};
    gmtime_s(&utc, &time);
    std::ostringstream stamp;
    stamp << std::put_time(&utc, "%Y-%m-%dT%H:%M:%SZ");
    return {{"schema_version",1},{"type",type},{"message_id",std::to_string(epoch)+"-"+std::to_string(next++)},
        {"session_id",session},{"sent_at_utc",stamp.str()},{"payload",std::move(payload)}};
}
std::string encode(const Json& j) {
    validate(j);
    auto line = j.dump();
    if (line.size() > max_frame_bytes) throw ProtocolError("frame_too_large", "Frame exceeds 1 MiB");
    return line + '\n';
}
Json channel(const ChannelMetadata& c) {
    return {{"sensor_id",c.sensor_id},{"name",c.name},{"kind",kind_name(c.kind)}, {"unit",c.unit},{"frame",c.frame},
        {"value_type",is_vector(c.kind) ? "vector3" : c.kind == SensorKind::gps_status ? "boolean" : "scalar"},
        {"role",c.role},{"reference",c.reference},{"angle_convention",c.angle_convention},{"dependencies",c.dependencies},
        {"model_version",c.model_version},{"access","read_only"}};
}
Json measurement(const Measurement& m) {
    Json v = nullptr;
    if (m.value) {
        if (auto x = std::get_if<double>(&*m.value)) v = *x;
        else if (auto axes = std::get_if<Eigen::Vector3d>(&*m.value)) v = {axes->x(), axes->y(), axes->z()};
        else v = std::get<bool>(*m.value);
    }
    const auto& f = m.findings;
    Json result{{"channel",channel(m.channel)},{"sequence",m.sequence},{"sim_time_ns",m.timestamp.count()},
        {"config_revision",0},{"value",v},{"validity",validity(m.validity)},
        {"source_validity",m.source_validity ? Json(validity(*m.source_validity)) : Json(nullptr)},
        {"injected_fault",m.injected_fault == InjectedFault::none ? "none" : m.injected_fault == InjectedFault::missing ? "missing" : "invalid"},
        {"findings",{{"duplicate_sequence",f.duplicate_sequence},{"invalid_timestamp",f.invalid_timestamp},
        {"non_finite",f.non_finite},{"unknown_sensor",f.unknown_sensor},{"invalid_metadata",f.invalid_metadata},
        {"invalid_payload",f.invalid_payload},{"missing_before",f.missing_before},{"out_of_range",f.out_of_range}}}};
    validate_sample(result); // Reject nonfinite payloads; never silently convert to null.
    return result;
}
Json statistics(const AcquisitionStatistics& s) {
    const auto& b = s.buffer;
    return {{"total",s.total},{"valid",s.valid},{"invalid",s.invalid},{"missing",s.missing},{"duplicates",s.duplicates},
        {"dropped",s.dropped},{"duration_seconds",s.duration_seconds},{"actual_sampling_frequency_hz",s.actual_sampling_frequency_hz},
        {"sim_time_ns",s.simulation_duration.count()},{"buffer_utilization",s.buffer_utilization},
        {"buffer",{{"accepted",b.accepted},{"consumed",b.consumed},{"rejected",b.rejected},{"dropped",b.dropped},
        {"size",b.size},{"capacity",b.capacity},{"high_watermark",b.high_watermark}}}};
}
std::string_view state_name(AcquisitionState s) {
    switch(s) {
    case AcquisitionState::ready: return "ready";
    case AcquisitionState::running: return "running";
    case AcquisitionState::paused: return "paused";
    case AcquisitionState::stopped: return "stopped";
    case AcquisitionState::completed: return "completed";
    default: return "failed";
    }
}
} // namespace aerotest::protocol
