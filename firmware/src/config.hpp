#pragma once

#include <string>
#include <chrono>

namespace sysmonitor {
namespace config {

// Backend API Configuration
constexpr const char* BACKEND_HOST = "localhost";
constexpr int BACKEND_PORT = 8080;
constexpr const char* TELEMETRY_ENDPOINT = "/api/v1/telemetry";

// Device Configuration
constexpr const char* DEVICE_ID = "SYSMON-001";
constexpr const char* DEVICE_TYPE = "linux-sensor";
constexpr const char* FIRMWARE_VERSION = "1.0.0";

// Telemetry Collection Settings
constexpr auto COLLECTION_INTERVAL = std::chrono::seconds(5);
constexpr int BATCH_SIZE = 10;
constexpr int MAX_RETRY_ATTEMPTS = 3;
constexpr auto RETRY_DELAY = std::chrono::seconds(2);

// Buffer Configuration
constexpr size_t MAX_BUFFER_SIZE = 1000;
constexpr bool ENABLE_DISK_PERSISTENCE = true;
constexpr const char* PERSISTENCE_PATH = "/tmp/sysmonitor_buffer.dat";

// Logging
constexpr bool ENABLE_VERBOSE_LOGGING = true;

} // namespace config
} // namespace sysmonitor
