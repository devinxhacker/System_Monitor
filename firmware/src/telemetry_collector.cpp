#include "telemetry_collector.hpp"
#include "config.hpp"

#include <fstream>
#include <sstream>
#include <iomanip>
#include <ctime>
#include <thread>
#include <sys/statvfs.h>
#include <sys/sysinfo.h>
#include <unistd.h>
#include <dirent.h>

namespace sysmonitor {

std::string TelemetryData::to_json() const {
    std::ostringstream oss;
    oss << std::fixed << std::setprecision(2);
    
    oss << "{"
        << "\"device_id\":\"" << device_id << "\","
        << "\"timestamp\":\"" << timestamp << "\","
        << "\"cpu\":{"
        << "\"usage_percent\":" << cpu_usage_percent << ","
        << "\"temperature\":" << cpu_temperature << ","
        << "\"cores\":" << cpu_cores << ","
        << "\"per_core_usage\":[";
    
    for (size_t i = 0; i < per_core_usage.size(); ++i) {
        if (i > 0) oss << ",";
        oss << per_core_usage[i];
    }
    
    oss << "]},"
        << "\"memory\":{"
        << "\"total_bytes\":" << memory_total_bytes << ","
        << "\"used_bytes\":" << memory_used_bytes << ","
        << "\"available_bytes\":" << memory_available_bytes << ","
        << "\"usage_percent\":" << memory_usage_percent
        << "},"
        << "\"disk\":{"
        << "\"total_bytes\":" << disk_total_bytes << ","
        << "\"used_bytes\":" << disk_used_bytes << ","
        << "\"available_bytes\":" << disk_available_bytes << ","
        << "\"usage_percent\":" << disk_usage_percent << ","
        << "\"read_bytes\":" << disk_read_bytes << ","
        << "\"write_bytes\":" << disk_write_bytes
        << "},"
        << "\"network\":{"
        << "\"bytes_sent\":" << network_bytes_sent << ","
        << "\"bytes_received\":" << network_bytes_received << ","
        << "\"packets_sent\":" << network_packets_sent << ","
        << "\"packets_received\":" << network_packets_received
        << "},"
        << "\"system\":{"
        << "\"uptime_seconds\":" << uptime_seconds << ","
        << "\"process_count\":" << process_count << ","
        << "\"load_average_1min\":" << load_average_1min << ","
        << "\"load_average_5min\":" << load_average_5min << ","
        << "\"load_average_15min\":" << load_average_15min
        << "}"
        << "}";
    
    return oss.str();
}

TelemetryCollector::TelemetryCollector() {
    // Initialize CPU cores count
    prev_cpu_times_.resize(sysconf(_SC_NPROCESSORS_ONLN) + 1, 0);
}

TelemetryCollector::~TelemetryCollector() {
    stop();
}

void TelemetryCollector::start() {
    if (running_.exchange(true)) {
        return; // Already running
    }
    
    std::thread([this]() {
        collection_loop();
    }).detach();
}

void TelemetryCollector::stop() {
    running_.store(false);
}

void TelemetryCollector::set_callback(TelemetryCallback callback) {
    std::lock_guard<std::mutex> lock(callback_mutex_);
    callback_ = std::move(callback);
}

void TelemetryCollector::set_collection_interval(std::chrono::milliseconds interval) {
    collection_interval_ = interval;
}

void TelemetryCollector::collection_loop() {
    while (running_.load()) {
        auto data = collect();
        
        {
            std::lock_guard<std::mutex> lock(callback_mutex_);
            if (callback_) {
                callback_(data);
            }
        }
        
        std::this_thread::sleep_for(collection_interval_);
    }
}

TelemetryData TelemetryCollector::collect() {
    TelemetryData data;
    data.device_id = config::DEVICE_ID;
    data.timestamp = get_timestamp();
    
    collect_cpu_metrics(data);
    collect_memory_metrics(data);
    collect_disk_metrics(data);
    collect_network_metrics(data);
    collect_system_metrics(data);
    
    return data;
}

void TelemetryCollector::collect_cpu_metrics(TelemetryData& data) {
    data.cpu_cores = sysconf(_SC_NPROCESSORS_ONLN);
    data.per_core_usage.resize(data.cpu_cores, 0.0);
    
    std::ifstream stat_file("/proc/stat");
    if (!stat_file.is_open()) {
        data.cpu_usage_percent = 0.0;
        data.cpu_temperature = 0.0;
        return;
    }
    
    std::string line;
    std::vector<uint64_t> current_times;
    
    while (std::getline(stat_file, line)) {
        if (line.substr(0, 3) == "cpu") {
            std::istringstream iss(line);
            std::string cpu_label;
            uint64_t user, nice, system, idle, iowait, irq, softirq, steal;
            
            iss >> cpu_label >> user >> nice >> system >> idle >> iowait >> irq >> softirq >> steal;
            
            uint64_t total = user + nice + system + idle + iowait + irq + softirq + steal;
            uint64_t active = total - idle - iowait;
            
            current_times.push_back(total);
            current_times.push_back(active);
        }
    }
    
    // Calculate CPU usage based on delta
    if (!prev_cpu_times_.empty() && prev_cpu_times_.size() == current_times.size()) {
        uint64_t total_delta = current_times[0] - prev_cpu_times_[0];
        uint64_t active_delta = current_times[1] - prev_cpu_times_[1];
        
        if (total_delta > 0) {
            data.cpu_usage_percent = (static_cast<double>(active_delta) / total_delta) * 100.0;
        }
        
        // Per-core usage
        for (int i = 0; i < data.cpu_cores && (i + 1) * 2 + 1 < static_cast<int>(current_times.size()); ++i) {
            size_t idx = (i + 1) * 2;
            uint64_t core_total_delta = current_times[idx] - prev_cpu_times_[idx];
            uint64_t core_active_delta = current_times[idx + 1] - prev_cpu_times_[idx + 1];
            
            if (core_total_delta > 0) {
                data.per_core_usage[i] = (static_cast<double>(core_active_delta) / core_total_delta) * 100.0;
            }
        }
    }
    
    prev_cpu_times_ = current_times;
    
    // Try to read CPU temperature from thermal zones
    data.cpu_temperature = 0.0;
    std::ifstream temp_file("/sys/class/thermal/thermal_zone0/temp");
    if (temp_file.is_open()) {
        int temp_millicelsius;
        temp_file >> temp_millicelsius;
        data.cpu_temperature = temp_millicelsius / 1000.0;
    }
}

void TelemetryCollector::collect_memory_metrics(TelemetryData& data) {
    struct sysinfo info;
    if (sysinfo(&info) == 0) {
        data.memory_total_bytes = info.totalram * info.mem_unit;
        data.memory_available_bytes = info.freeram * info.mem_unit;
        data.memory_used_bytes = data.memory_total_bytes - data.memory_available_bytes;
        data.memory_usage_percent = (static_cast<double>(data.memory_used_bytes) / data.memory_total_bytes) * 100.0;
    }
    
    // More accurate available memory from /proc/meminfo
    std::ifstream meminfo("/proc/meminfo");
    if (meminfo.is_open()) {
        std::string line;
        while (std::getline(meminfo, line)) {
            if (line.find("MemAvailable:") != std::string::npos) {
                std::istringstream iss(line);
                std::string label;
                uint64_t value;
                iss >> label >> value;
                data.memory_available_bytes = value * 1024; // kB to bytes
                data.memory_used_bytes = data.memory_total_bytes - data.memory_available_bytes;
                data.memory_usage_percent = (static_cast<double>(data.memory_used_bytes) / data.memory_total_bytes) * 100.0;
                break;
            }
        }
    }
}

void TelemetryCollector::collect_disk_metrics(TelemetryData& data) {
    struct statvfs stat;
    if (statvfs("/", &stat) == 0) {
        data.disk_total_bytes = stat.f_blocks * stat.f_frsize;
        data.disk_available_bytes = stat.f_bavail * stat.f_frsize;
        data.disk_used_bytes = data.disk_total_bytes - data.disk_available_bytes;
        data.disk_usage_percent = (static_cast<double>(data.disk_used_bytes) / data.disk_total_bytes) * 100.0;
    }
    
    // Disk I/O stats from /proc/diskstats
    std::ifstream diskstats("/proc/diskstats");
    if (diskstats.is_open()) {
        std::string line;
        uint64_t total_read = 0, total_write = 0;
        
        while (std::getline(diskstats, line)) {
            std::istringstream iss(line);
            int major, minor;
            std::string dev_name;
            uint64_t reads, reads_merged, sectors_read, read_time;
            uint64_t writes, writes_merged, sectors_written, write_time;
            
            iss >> major >> minor >> dev_name
                >> reads >> reads_merged >> sectors_read >> read_time
                >> writes >> writes_merged >> sectors_written >> write_time;
            
            // Only count sd* and nvme* devices (physical disks)
            if (dev_name.find("sd") == 0 || dev_name.find("nvme") == 0) {
                if (dev_name.find_first_of("0123456789") == dev_name.length() - 1 ||
                    dev_name.find("p") == std::string::npos) {
                    total_read += sectors_read * 512;
                    total_write += sectors_written * 512;
                }
            }
        }
        
        data.disk_read_bytes = total_read - prev_disk_read_;
        data.disk_write_bytes = total_write - prev_disk_write_;
        prev_disk_read_ = total_read;
        prev_disk_write_ = total_write;
    }
}

void TelemetryCollector::collect_network_metrics(TelemetryData& data) {
    std::ifstream netdev("/proc/net/dev");
    if (!netdev.is_open()) {
        return;
    }
    
    std::string line;
    uint64_t total_rx = 0, total_tx = 0;
    uint64_t total_rx_packets = 0, total_tx_packets = 0;
    
    // Skip header lines
    std::getline(netdev, line);
    std::getline(netdev, line);
    
    while (std::getline(netdev, line)) {
        std::istringstream iss(line);
        std::string iface;
        uint64_t rx_bytes, rx_packets, rx_errs, rx_drop, rx_fifo, rx_frame, rx_compressed, rx_multicast;
        uint64_t tx_bytes, tx_packets, tx_errs, tx_drop, tx_fifo, tx_colls, tx_carrier, tx_compressed;
        
        iss >> iface >> rx_bytes >> rx_packets >> rx_errs >> rx_drop >> rx_fifo >> rx_frame >> rx_compressed >> rx_multicast
            >> tx_bytes >> tx_packets >> tx_errs >> tx_drop >> tx_fifo >> tx_colls >> tx_carrier >> tx_compressed;
        
        // Skip loopback interface
        if (iface.find("lo") == std::string::npos) {
            total_rx += rx_bytes;
            total_tx += tx_bytes;
            total_rx_packets += rx_packets;
            total_tx_packets += tx_packets;
        }
    }
    
    data.network_bytes_received = total_rx - prev_network_rx_;
    data.network_bytes_sent = total_tx - prev_network_tx_;
    data.network_packets_received = total_rx_packets;
    data.network_packets_sent = total_tx_packets;
    
    prev_network_rx_ = total_rx;
    prev_network_tx_ = total_tx;
}

void TelemetryCollector::collect_system_metrics(TelemetryData& data) {
    struct sysinfo info;
    if (sysinfo(&info) == 0) {
        data.uptime_seconds = static_cast<double>(info.uptime);
        data.process_count = info.procs;
        data.load_average_1min = info.loads[0] / 65536.0;
        data.load_average_5min = info.loads[1] / 65536.0;
        data.load_average_15min = info.loads[2] / 65536.0;
    }
}

std::string TelemetryCollector::get_timestamp() const {
    auto now = std::chrono::system_clock::now();
    auto time_t_now = std::chrono::system_clock::to_time_t(now);
    auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(
        now.time_since_epoch()) % 1000;
    
    std::ostringstream oss;
    oss << std::put_time(std::gmtime(&time_t_now), "%Y-%m-%dT%H:%M:%S")
        << '.' << std::setfill('0') << std::setw(3) << ms.count() << 'Z';
    
    return oss.str();
}

} // namespace sysmonitor
