#include "transmitter.hpp"
#include "config.hpp"

#include <curl/curl.h>
#include <thread>
#include <sstream>
#include <fstream>
#include <iostream>

namespace sysmonitor {

namespace {

size_t write_callback(char* ptr, size_t size, size_t nmemb, std::string* data) {
    size_t total_size = size * nmemb;
    data->append(ptr, total_size);
    return total_size;
}

} // anonymous namespace

Transmitter::Transmitter() {
    curl_global_init(CURL_GLOBAL_ALL);
}

Transmitter::~Transmitter() {
    stop();
    save_buffer();
    curl_global_cleanup();
}

bool Transmitter::initialize(const std::string& host, int port, const std::string& endpoint) {
    std::ostringstream oss;
    oss << "http://" << host << ":" << port << endpoint;
    endpoint_url_ = oss.str();
    
    load_buffer();
    
    if (config::ENABLE_VERBOSE_LOGGING) {
        std::cout << "[Transmitter] Initialized with endpoint: " << endpoint_url_ << std::endl;
    }
    
    return true;
}

void Transmitter::start() {
    if (running_.exchange(true)) {
        return;
    }
    
    std::thread([this]() {
        transmission_loop();
    }).detach();
    
    if (config::ENABLE_VERBOSE_LOGGING) {
        std::cout << "[Transmitter] Started transmission worker" << std::endl;
    }
}

void Transmitter::stop() {
    running_.store(false);
    queue_cv_.notify_all();
}

void Transmitter::enqueue(const TelemetryData& data) {
    {
        std::lock_guard<std::mutex> lock(queue_mutex_);
        
        if (queue_.size() >= config::MAX_BUFFER_SIZE) {
            // Drop oldest data if buffer is full
            queue_.pop();
            if (config::ENABLE_VERBOSE_LOGGING) {
                std::cerr << "[Transmitter] Buffer full, dropping oldest data" << std::endl;
            }
        }
        
        queue_.push(data);
    }
    queue_cv_.notify_one();
}

void Transmitter::enqueue_batch(const std::vector<TelemetryData>& batch) {
    {
        std::lock_guard<std::mutex> lock(queue_mutex_);
        
        for (const auto& data : batch) {
            if (queue_.size() >= config::MAX_BUFFER_SIZE) {
                queue_.pop();
            }
            queue_.push(data);
        }
    }
    queue_cv_.notify_one();
}

size_t Transmitter::queue_size() const {
    std::lock_guard<std::mutex> lock(queue_mutex_);
    return queue_.size();
}

void Transmitter::set_callback(TransmitCallback callback) {
    std::lock_guard<std::mutex> lock(callback_mutex_);
    callback_ = std::move(callback);
}

void Transmitter::transmission_loop() {
    while (running_.load()) {
        std::vector<TelemetryData> batch;
        
        {
            std::unique_lock<std::mutex> lock(queue_mutex_);
            
            // Wait for data or stop signal
            queue_cv_.wait(lock, [this]() {
                return !queue_.empty() || !running_.load();
            });
            
            if (!running_.load() && queue_.empty()) {
                break;
            }
            
            // Collect batch
            while (!queue_.empty() && batch.size() < batch_size_) {
                batch.push_back(queue_.front());
                queue_.pop();
            }
        }
        
        if (batch.empty()) {
            continue;
        }
        
        // Build JSON array payload
        std::ostringstream payload;
        payload << "[";
        for (size_t i = 0; i < batch.size(); ++i) {
            if (i > 0) payload << ",";
            payload << batch[i].to_json();
        }
        payload << "]";
        
        auto result = transmit_with_retry(payload.str());
        
        for (const auto& data : batch) {
            if (result.success) {
                total_transmitted_++;
            } else {
                total_failed_++;
                
                // Re-queue failed data
                std::lock_guard<std::mutex> lock(queue_mutex_);
                if (queue_.size() < config::MAX_BUFFER_SIZE) {
                    queue_.push(data);
                }
            }
            
            // Notify callback
            {
                std::lock_guard<std::mutex> lock(callback_mutex_);
                if (callback_) {
                    callback_(result, data);
                }
            }
        }
    }
}

TransmissionResult Transmitter::transmit(const std::string& json_payload) {
    TransmissionResult result;
    result.success = false;
    result.http_code = 0;
    
    CURL* curl = curl_easy_init();
    if (!curl) {
        result.error_message = "Failed to initialize CURL";
        return result;
    }
    
    struct curl_slist* headers = nullptr;
    headers = curl_slist_append(headers, "Content-Type: application/json");
    headers = curl_slist_append(headers, "Accept: application/json");
    
    curl_easy_setopt(curl, CURLOPT_URL, endpoint_url_.c_str());
    curl_easy_setopt(curl, CURLOPT_POST, 1L);
    curl_easy_setopt(curl, CURLOPT_POSTFIELDS, json_payload.c_str());
    curl_easy_setopt(curl, CURLOPT_POSTFIELDSIZE, static_cast<long>(json_payload.size()));
    curl_easy_setopt(curl, CURLOPT_HTTPHEADER, headers);
    curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, write_callback);
    curl_easy_setopt(curl, CURLOPT_WRITEDATA, &result.response);
    curl_easy_setopt(curl, CURLOPT_TIMEOUT, 30L);
    curl_easy_setopt(curl, CURLOPT_CONNECTTIMEOUT, 10L);
    
    CURLcode res = curl_easy_perform(curl);
    
    if (res == CURLE_OK) {
        curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &result.http_code);
        result.success = (result.http_code >= 200 && result.http_code < 300);
        
        if (!result.success) {
            result.error_message = "HTTP error: " + std::to_string(result.http_code);
        }
    } else {
        result.error_message = curl_easy_strerror(res);
    }
    
    curl_slist_free_all(headers);
    curl_easy_cleanup(curl);
    
    return result;
}

TransmissionResult Transmitter::transmit_with_retry(const std::string& json_payload) {
    TransmissionResult result;
    
    for (int attempt = 0; attempt <= max_retries_; ++attempt) {
        result = transmit(json_payload);
        
        if (result.success) {
            if (config::ENABLE_VERBOSE_LOGGING && attempt > 0) {
                std::cout << "[Transmitter] Succeeded after " << attempt << " retries" << std::endl;
            }
            return result;
        }
        
        if (attempt < max_retries_) {
            if (config::ENABLE_VERBOSE_LOGGING) {
                std::cerr << "[Transmitter] Transmission failed (attempt " << (attempt + 1) 
                          << "/" << (max_retries_ + 1) << "): " << result.error_message << std::endl;
            }
            std::this_thread::sleep_for(retry_delay_);
        }
    }
    
    if (config::ENABLE_VERBOSE_LOGGING) {
        std::cerr << "[Transmitter] All retry attempts exhausted" << std::endl;
    }
    
    return result;
}

void Transmitter::save_buffer() {
    if (!config::ENABLE_DISK_PERSISTENCE) {
        return;
    }
    
    std::lock_guard<std::mutex> lock(queue_mutex_);
    
    if (queue_.empty()) {
        return;
    }
    
    std::ofstream file(config::PERSISTENCE_PATH);
    if (!file.is_open()) {
        std::cerr << "[Transmitter] Failed to save buffer to disk" << std::endl;
        return;
    }
    
    while (!queue_.empty()) {
        file << queue_.front().to_json() << "\n";
        queue_.pop();
    }
    
    if (config::ENABLE_VERBOSE_LOGGING) {
        std::cout << "[Transmitter] Buffer saved to disk" << std::endl;
    }
}

void Transmitter::load_buffer() {
    if (!config::ENABLE_DISK_PERSISTENCE) {
        return;
    }
    
    std::ifstream file(config::PERSISTENCE_PATH);
    if (!file.is_open()) {
        return;
    }
    
    // Note: In a production system, we would parse the JSON and reconstruct TelemetryData
    // For this prototype, we skip loading persisted data on startup
    
    if (config::ENABLE_VERBOSE_LOGGING) {
        std::cout << "[Transmitter] Buffer file found (loading not implemented in prototype)" << std::endl;
    }
    
    // Remove the file after acknowledging
    std::remove(config::PERSISTENCE_PATH);
}

} // namespace sysmonitor
