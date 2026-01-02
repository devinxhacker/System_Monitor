#include <iostream>
#include <fstream>
#include <sstream>
#include <string>
#include <algorithm>
#include <sys/utsname.h>
#include <unistd.h>

namespace sysmonitor {

struct SystemInfo {
    std::string hostname;
    std::string kernel_version;
    std::string os_name;
    std::string os_version;
    std::string architecture;
    int cpu_cores;
    uint64_t total_memory_mb;
};

SystemInfo get_system_info() {
    SystemInfo info;
    
    // Get hostname
    char hostname[256];
    if (gethostname(hostname, sizeof(hostname)) == 0) {
        info.hostname = hostname;
    }
    
    // Get kernel and architecture info
    struct utsname uts;
    if (uname(&uts) == 0) {
        info.kernel_version = uts.release;
        info.architecture = uts.machine;
    }
    
    // Get OS info from /etc/os-release
    std::ifstream os_release("/etc/os-release");
    if (os_release.is_open()) {
        std::string line;
        while (std::getline(os_release, line)) {
            if (line.find("NAME=") == 0) {
                info.os_name = line.substr(5);
                // Remove quotes
                info.os_name.erase(std::remove(info.os_name.begin(), info.os_name.end(), '"'), info.os_name.end());
            } else if (line.find("VERSION_ID=") == 0) {
                info.os_version = line.substr(11);
                info.os_version.erase(std::remove(info.os_version.begin(), info.os_version.end(), '"'), info.os_version.end());
            }
        }
    }
    
    // Get CPU cores
    info.cpu_cores = sysconf(_SC_NPROCESSORS_ONLN);
    
    // Get total memory
    std::ifstream meminfo("/proc/meminfo");
    if (meminfo.is_open()) {
        std::string line;
        while (std::getline(meminfo, line)) {
            if (line.find("MemTotal:") == 0) {
                std::istringstream iss(line);
                std::string label;
                uint64_t value;
                iss >> label >> value;
                info.total_memory_mb = value / 1024; // kB to MB
                break;
            }
        }
    }
    
    return info;
}

void print_system_info() {
    auto info = get_system_info();
    
    std::cout << "=== System Information ===" << std::endl;
    std::cout << "Hostname:       " << info.hostname << std::endl;
    std::cout << "OS:             " << info.os_name << " " << info.os_version << std::endl;
    std::cout << "Kernel:         " << info.kernel_version << std::endl;
    std::cout << "Architecture:   " << info.architecture << std::endl;
    std::cout << "CPU Cores:      " << info.cpu_cores << std::endl;
    std::cout << "Total Memory:   " << info.total_memory_mb << " MB" << std::endl;
    std::cout << "==========================" << std::endl;
}

} // namespace sysmonitor
