cmake_minimum_required(VERSION 3.16)
project(SysMonitorFirmware VERSION 1.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

# Find required packages
find_package(Threads REQUIRED)
find_package(CURL REQUIRED)

# Add executable
add_executable(sysmonitor_firmware
    src/main.cpp
    src/telemetry_collector.cpp
    src/transmitter.cpp
    src/system_info.cpp
)

target_include_directories(sysmonitor_firmware PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/src
    ${CURL_INCLUDE_DIRS}
)

target_link_libraries(sysmonitor_firmware PRIVATE
    Threads::Threads
    ${CURL_LIBRARIES}
)

# Install target
install(TARGETS sysmonitor_firmware DESTINATION bin)

# Enable testing
enable_testing()
