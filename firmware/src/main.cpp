#include "config.hpp"
#include "telemetry_collector.hpp"
#include "transmitter.hpp"

#include <iostream>
#include <csignal>
#include <atomic>
#include <thread>
#include <iomanip>

namespace sysmonitor {
extern void print_system_info();
}

std::atomic<bool> g_running{true};

void signal_handler(int signum) {
    std::cout << "\n[Main] Received signal " << signum << ", shutting down..." << std::endl;
    g_running.store(false);
}

void print_banner() {
    std::cout << R"(
  ____            __  __             _ _             
 / ___| _   _ ___|  \/  | ___  _ __ (_) |_ ___  _ __ 
 \___ \| | | / __| |\/| |/ _ \| '_ \| | __/ _ \| '__|
  ___) | |_| \__ \ |  | | (_) | | | | | || (_) | |   
 |____/ \__, |___/_|  |_|\___/|_| |_|_|\__\___/|_|   
        |___/                                         
    IoT Firmware Simulator v)" << sysmonitor::config::FIRMWARE_VERSION << R"(
)" << std::endl;
}

void print_telemetry_summary(const sysmonitor::TelemetryData& data) {
    std::cout << std::fixed << std::setprecision(1);
    std::cout << "[" << data.timestamp << "] "
              << "CPU: " << data.cpu_usage_percent << "% | "
              << "Mem: " << data.memory_usage_percent << "% | "
              << "Disk: " << data.disk_usage_percent << "% | "
              << "Load: " << data.load_average_1min << std::endl;
}

int main(int argc, char* argv[]) {
    // Register signal handlers
    std::signal(SIGINT, signal_handler);
    std::signal(SIGTERM, signal_handler);
    
    print_banner();
    sysmonitor::print_system_info();
    std::cout << std::endl;
    
    // Parse command line arguments
    std::string host = sysmonitor::config::BACKEND_HOST;
    int port = sysmonitor::config::BACKEND_PORT;
    
    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--host" && i + 1 < argc) {
            host = argv[++i];
        } else if (arg == "--port" && i + 1 < argc) {
            port = std::stoi(argv[++i]);
        } else if (arg == "--help" || arg == "-h") {
            std::cout << "Usage: " << argv[0] << " [options]\n"
                      << "Options:\n"
                      << "  --host <hostname>  Backend host (default: " << sysmonitor::config::BACKEND_HOST << ")\n"
                      << "  --port <port>      Backend port (default: " << sysmonitor::config::BACKEND_PORT << ")\n"
                      << "  --help, -h         Show this help message\n";
            return 0;
        }
    }
    
    std::cout << "[Main] Device ID: " << sysmonitor::config::DEVICE_ID << std::endl;
    std::cout << "[Main] Backend: " << host << ":" << port << std::endl;
    std::cout << "[Main] Collection Interval: " 
              << std::chrono::duration_cast<std::chrono::seconds>(
                     sysmonitor::config::COLLECTION_INTERVAL).count() 
              << "s" << std::endl;
    std::cout << std::endl;
    
    // Initialize transmitter
    sysmonitor::Transmitter transmitter;
    if (!transmitter.initialize(host, port, sysmonitor::config::TELEMETRY_ENDPOINT)) {
        std::cerr << "[Main] Failed to initialize transmitter" << std::endl;
        return 1;
    }
    
    transmitter.set_batch_size(sysmonitor::config::BATCH_SIZE);
    transmitter.set_max_retries(sysmonitor::config::MAX_RETRY_ATTEMPTS);
    transmitter.set_retry_delay(sysmonitor::config::RETRY_DELAY);
    
    transmitter.set_callback([](const sysmonitor::TransmissionResult& result, 
                                 const sysmonitor::TelemetryData& data) {
        if (result.success) {
            if (sysmonitor::config::ENABLE_VERBOSE_LOGGING) {
                std::cout << "[Transmitter] Sent: " << data.device_id << " @ " << data.timestamp << std::endl;
            }
        } else {
            std::cerr << "[Transmitter] Failed: " << result.error_message << std::endl;
        }
    });
    
    // Initialize telemetry collector
    sysmonitor::TelemetryCollector collector;
    collector.set_collection_interval(
        std::chrono::duration_cast<std::chrono::milliseconds>(
            sysmonitor::config::COLLECTION_INTERVAL));
    
    collector.set_callback([&transmitter](const sysmonitor::TelemetryData& data) {
        print_telemetry_summary(data);
        transmitter.enqueue(data);
    });
    
    // Start components
    std::cout << "[Main] Starting telemetry collection..." << std::endl;
    transmitter.start();
    collector.start();
    
    // Main loop
    while (g_running.load()) {
        std::this_thread::sleep_for(std::chrono::seconds(1));
    }
    
    // Shutdown
    std::cout << "[Main] Stopping collector..." << std::endl;
    collector.stop();
    
    std::cout << "[Main] Stopping transmitter..." << std::endl;
    transmitter.stop();
    
    // Print statistics
    std::cout << "\n=== Transmission Statistics ===" << std::endl;
    std::cout << "Total Transmitted: " << transmitter.total_transmitted() << std::endl;
    std::cout << "Total Failed:      " << transmitter.total_failed() << std::endl;
    std::cout << "Queue Size:        " << transmitter.queue_size() << std::endl;
    std::cout << "================================" << std::endl;
    
    std::cout << "[Main] Shutdown complete." << std::endl;
    return 0;
}
