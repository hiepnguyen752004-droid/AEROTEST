add_library(aerotest_core STATIC src/application.cpp)
target_include_directories(aerotest_core PUBLIC include)
target_compile_features(aerotest_core PUBLIC cxx_std_20)
target_link_libraries(aerotest_core PRIVATE Eigen3::Eigen)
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
    add_executable(aerotest_backend_tests tests/application_test.cpp)
    target_link_libraries(aerotest_backend_tests PRIVATE aerotest_core GTest::gtest_main)
    include(GoogleTest)
    gtest_discover_tests(aerotest_backend_tests DISCOVERY_TIMEOUT 30)
    add_test(NAME backend_cli_startup COMMAND aerotest_backend)
    set_tests_properties(backend_cli_startup PROPERTIES
        PASS_REGULAR_EXPRESSION "Phase 1 initialization complete")
    add_test(NAME backend_cli_version COMMAND aerotest_backend --version)
    set_tests_properties(backend_cli_version PROPERTIES
        PASS_REGULAR_EXPRESSION "${PROJECT_VERSION}")
endif()
