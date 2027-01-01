find_package(Threads REQUIRED)
add_library(aerotest_core STATIC src/application.cpp src/measurement.cpp
    src/sensor.cpp src/measurement_math.cpp src/profile.cpp src/acquisition.cpp
    src/simulation_cli.cpp src/measurement_validator.cpp src/protocol.cpp src/telemetry_server.cpp src/instrumentation.cpp)
target_include_directories(aerotest_core PUBLIC include)
target_compile_features(aerotest_core PUBLIC cxx_std_20)
target_link_libraries(aerotest_core PUBLIC Eigen3::Eigen nlohmann_json::nlohmann_json
    PRIVATE Threads::Threads ws2_32)
target_compile_definitions(aerotest_core PRIVATE AEROTEST_VERSION="${PROJECT_VERSION}")

add_executable(aerotest_backend src/main.cpp)
target_link_libraries(aerotest_backend PRIVATE aerotest_core)

foreach(target aerotest_core aerotest_backend)
    if(MSVC)
        target_compile_options(${target} PRIVATE /W4 /permissive- /Zc:__cplusplus /utf-8)
    else()
        target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic)
    endif()
endforeach()

if(BUILD_TESTING)
    add_executable(aerotest_backend_tests tests/application_test.cpp tests/sensor_test.cpp
        tests/profile_test.cpp tests/acquisition_test.cpp tests/protocol_test.cpp)
    target_link_libraries(aerotest_backend_tests PRIVATE aerotest_core GTest::gtest_main)
    target_compile_definitions(aerotest_backend_tests PRIVATE
        AEROTEST_TEST_PROFILE="${PROJECT_SOURCE_DIR}/config/profiles/generic_demo.json")
    include(GoogleTest)
    gtest_discover_tests(aerotest_backend_tests DISCOVERY_TIMEOUT 30)
    add_test(NAME backend_cli_startup COMMAND aerotest_backend)
    set_tests_properties(backend_cli_startup PROPERTIES
        PASS_REGULAR_EXPRESSION "Phase 1 initialization complete")
    add_test(NAME backend_cli_version COMMAND aerotest_backend --version)
    set_tests_properties(backend_cli_version PROPERTIES
        PASS_REGULAR_EXPRESSION "${PROJECT_VERSION}")
    add_test(NAME backend_cli_simulation COMMAND aerotest_backend --simulate
        "${PROJECT_SOURCE_DIR}/config/profiles/generic_demo.json" --duration-ms 250 --queue-capacity 2)
    set_tests_properties(backend_cli_simulation PROPERTIES PASS_REGULAR_EXPRESSION "synthetic")
endif()
