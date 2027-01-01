#pragma once
#include "aerotest/profile.hpp"

namespace aerotest {
// Pure metadata/projection boundary for subsequent online processing modules.
ChannelMetadata instrumentation_metadata(const AircraftProfile&, const ChannelMetadata&);
class InstrumentationProcessor {
public:
    explicit InstrumentationProcessor(const AircraftProfile& profile);
    void process(Measurement& measurement) const;
private:
    int version_;
    TestConditions conditions_;
    EnvironmentSettings environment_;
};
} // namespace aerotest
