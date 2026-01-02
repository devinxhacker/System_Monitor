#pragma once

#include "telemetry_collector.hpp"

#include <string>
#include <queue>
#include <mutex>
#include <condition_variable>
#include <atomic>
#include <memory>
#include <functional>

namespace sysmonitor {

struct TransmissionResult {
    bool success;
    int http_code;
    std::string response;
    std::string error_message;
};

class Transmitter {
public:
    using TransmitCallback = std::function<void(const TransmissionResult&, const TelemetryData&)>;
    
    Transmitter();
    ~Transmitter();
    
    // Initialize with backend endpoint
    bool initialize(const std::string& host, int port, const std::string& endpoint);
    
    // Start/Stop transmission worker
    void start();
    void stop();
    bool is_running() const { return running_.load(); }
    
    // Queue data for transmission
    void enqueue(const TelemetryData& data);
    void enqueue_batch(const std::vector<TelemetryData>& batch);
    
    // Get queue stats
    size_t queue_size() const;
    size_t total_transmitted() const { return total_transmitted_.load(); }
    size_t total_failed() const { return total_failed_.load(); }
    
    // Set transmission callback
    void set_callback(TransmitCallback callback);
    
    // Configuration
    void set_batch_size(size_t size) { batch_size_ = size; }
    void set_max_retries(int retries) { max_retries_ = retries; }
    void set_retry_delay(std::chrono::milliseconds delay) { retry_delay_ = delay; }
    
private:
    void transmission_loop();
    TransmissionResult transmit(const std::string& json_payload);
    TransmissionResult transmit_with_retry(const std::string& json_payload);
    
    // Save/Load buffer for persistence
    void save_buffer();
    void load_buffer();
    
    std::string endpoint_url_;
    std::atomic<bool> running_{false};
    
    // Thread-safe queue
    std::queue<TelemetryData> queue_;
    mutable std::mutex queue_mutex_;
    std::condition_variable queue_cv_;
    
    // Configuration
    size_t batch_size_{10};
    int max_retries_{3};
    std::chrono::milliseconds retry_delay_{2000};
    
    // Statistics
    std::atomic<size_t> total_transmitted_{0};
    std::atomic<size_t> total_failed_{0};
    
    // Callback
    TransmitCallback callback_;
    std::mutex callback_mutex_;
};

} // namespace sysmonitor
