include(FetchContent)

# Prefer installed Eigen. Otherwise verify the pinned archive before extraction.
set(AEROTEST_DEPENDENCY_CACHE_DIR "${PROJECT_SOURCE_DIR}/build/downloads" CACHE PATH
    "Optional directory containing pinned dependency archives")
function(aerotest_archive_url output filename remote_url)
    if(EXISTS "${AEROTEST_DEPENDENCY_CACHE_DIR}/${filename}")
        set(${output} "${AEROTEST_DEPENDENCY_CACHE_DIR}/${filename}" PARENT_SCOPE)
    else()
        set(${output} "${remote_url}" PARENT_SCOPE)
    endif()
endfunction()

# Profile configuration needs a real JSON parser; reuse this in the IPC phase.
aerotest_archive_url(json_url json-3.12.0.tar.xz
    "https://github.com/nlohmann/json/releases/download/v3.12.0/json.tar.xz")
set(JSON_BuildTests OFF CACHE BOOL "Do not build upstream JSON tests" FORCE)
set(JSON_Install OFF CACHE BOOL "Do not install project-local JSON" FORCE)
FetchContent_Declare(nlohmann_json
    URL "${json_url}"
    URL_HASH SHA256=42f6e95cad6ec532fd372391373363b62a14af6d771056dbfc86160e6dfff7aa
    DOWNLOAD_EXTRACT_TIMESTAMP FALSE)
FetchContent_MakeAvailable(nlohmann_json)

find_package(Eigen3 3.4 CONFIG QUIET)
if(NOT TARGET Eigen3::Eigen)
    aerotest_archive_url(eigen_url eigen-3.4.0.tar.gz
        "https://gitlab.com/libeigen/eigen/-/archive/3.4.0/eigen-3.4.0.tar.gz")
    FetchContent_Declare(eigen
        URL "${eigen_url}"
        URL_HASH SHA256=8586084f71f9bde545ee7fa6d00288b264a2b7ac3607b974e54d13e7162c1c72
        DOWNLOAD_EXTRACT_TIMESTAMP FALSE
        # Eigen is header-only. Skip its upstream configure and unrelated tests.
        SOURCE_SUBDIR aerotest-header-only)
    FetchContent_MakeAvailable(eigen)
    add_library(aerotest_eigen INTERFACE)
    target_include_directories(aerotest_eigen SYSTEM INTERFACE "${eigen_SOURCE_DIR}")
    add_library(Eigen3::Eigen ALIAS aerotest_eigen)
endif()

if(BUILD_TESTING)
    aerotest_archive_url(googletest_url googletest-1.17.0.tar.gz
        "https://github.com/google/googletest/archive/refs/tags/v1.17.0.tar.gz")
    set(gtest_force_shared_crt ON CACHE BOOL "Use the same MSVC runtime as AeroTest" FORCE)
    set(INSTALL_GTEST OFF CACHE BOOL "Do not install project-local test dependencies" FORCE)
    set(BUILD_GMOCK OFF CACHE BOOL "GoogleMock is not needed for initialization" FORCE)
    FetchContent_Declare(googletest
        URL "${googletest_url}"
        URL_HASH SHA256=65fab701d9829d38cb77c14acdc431d2108bfdbf8979e40eb8ae567edf10b27c
        DOWNLOAD_EXTRACT_TIMESTAMP FALSE)
    FetchContent_MakeAvailable(googletest)
endif()
