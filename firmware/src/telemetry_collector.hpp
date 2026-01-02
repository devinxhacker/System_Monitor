#pragma once

#include <string>
#include <vector>
#include <chrono>
#include <mutex>
#include <atomic>
#include <functional>

namespace sysmonitor {

struct TelemetryData {
    std::string device_id;
    std::string timestamp;
    
    // CPU Metrics
    double cpu_usage_percent;
    double cpu_temperature;
    int cpu_cores;
    std::vector<double> per_core_usage;
    
    // Memory Metrics
    uint64_t memory_total_bytes;
    uint64_t memory_used_bytes;
    uint64_t memory_available_bytes;
    double memory_usage_percent;
    
    // Disk Metrics
    uint64_t disk_total_bytes;
    uint64_t disk_used_bytes;
    uint64_t disk_available_bytes;
    double disk_usage_percent;
    uint64_t disk_read_bytes;
    uint64_t disk_write_bytes;
    
    // Network Metrics
    uint64_t network_bytes_sent;
    uint64_t network_bytes_received;
    uint64_t network_packets_sent;
    uint64_t network_packets_received;
    
    // System Info
    double uptime_seconds;
    int process_count;
    double load_average_1min;
    double load_average_5min;
    double load_average_15min;
    
    // Convert to JSON string
    std::string to_json() const;
};

class TelemetryCollector {
public:
    using TelemetryCallback = std::function<void(const TelemetryData&)>;
    
    TelemetryCollector();
    ~TelemetryCollector();
    
    // Start/Stop collection
    void start();
    void stop();
    bool is_running() const { return running_.load(); }
    
    // Collect single telemetry reading
    TelemetryData collect();
    
    // Set callback for new telemetry data
    void set_callback(TelemetryCallback callback);
    
    // Configuration
    void set_collection_interval(std::chrono::milliseconds interval);
    
private:
    void collection_loop();
    
    // Individual metric collectors
    void collect_cpu_metrics(TelemetryData& data);
    void collect_memory_metrics(TelemetryData& data);
    void collect_disk_metrics(TelemetryData& data);
    void collect_network_metrics(TelemetryData& data);
    void collect_system_metrics(TelemetryData& data);
    
    std::string get_timestamp() const;
    
    std::atomic<bool> running_{false};
    std::chrono::milliseconds collection_interval_{5000};
    TelemetryCallback callback_;
    mutable std::mutex callback_mutex_;
    
    // Previous readings for delta calculations
    uint64_t prev_network_rx_{0};
    uint64_t prev_network_tx_{0};
    uint64_t prev_disk_read_{0};
    uint64_t prev_disk_write_{0};
    
    // CPU calculation state
    std::vector<uint64_t> prev_cpu_times_;
};

} // namespace sysmonitor
