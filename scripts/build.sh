#!/bin/bash
# Build script for all components

set -e

echo "=========================================="
echo "SysMonitor Build Script"
echo "=========================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Determine script directory and project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

print_status() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[!]${NC} $1"
}

print_error() {
    echo -e "${RED}[✗]${NC} $1"
}

# Build firmware
build_firmware() {
    echo ""
    echo "Building C++ Firmware..."
    echo "-------------------------"
    
    cd "$PROJECT_ROOT/firmware"
    
    if ! command -v cmake &> /dev/null; then
        print_error "CMake not found. Please install CMake 3.16+"
        return 1
    fi
    
    mkdir -p build
    cd build
    
    cmake -DCMAKE_BUILD_TYPE=Release ..
    make -j$(nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 4)
    
    print_status "Firmware built successfully: build/sysmonitor_firmware"
}

# Build backend
build_backend() {
    echo ""
    echo "Building Go Backend..."
    echo "----------------------"
    
    cd "$PROJECT_ROOT/backend"
    
    if ! command -v go &> /dev/null; then
        print_error "Go not found. Please install Go 1.21+"
        return 1
    fi
    
    go mod download
    go build -ldflags="-s -w" -o sysmonitor-backend
    
    print_status "Backend built successfully: sysmonitor-backend"
}

# Setup validation suite
setup_validation() {
    echo ""
    echo "Setting up Python Validation Suite..."
    echo "--------------------------------------"
    
    cd "$PROJECT_ROOT/validation"
    
    if ! command -v python3 &> /dev/null; then
        print_error "Python 3 not found. Please install Python 3.10+"
        return 1
    fi
    
    if [ ! -d ".venv" ]; then
        python3 -m venv .venv
    fi
    
    source .venv/bin/activate
    pip install -e . --quiet
    
    print_status "Validation suite setup complete"
}

# Build Docker images
build_docker() {
    echo ""
    echo "Building Docker Images..."
    echo "-------------------------"
    
    cd "$PROJECT_ROOT"
    
    if ! command -v docker &> /dev/null; then
        print_error "Docker not found. Please install Docker"
        return 1
    fi
    
    docker build -f infrastructure/docker/Dockerfile.backend -t sysmonitor-backend:latest .
    docker build -f infrastructure/docker/Dockerfile.firmware -t sysmonitor-firmware:latest .
    
    print_status "Docker images built successfully"
}

# Parse arguments
case "${1:-all}" in
    firmware)
        build_firmware
        ;;
    backend)
        build_backend
        ;;
    validation)
        setup_validation
        ;;
    docker)
        build_docker
        ;;
    all)
        build_firmware || print_warning "Firmware build failed (may need dependencies)"
        build_backend || print_warning "Backend build failed (may need Go)"
        setup_validation || print_warning "Validation setup failed (may need Python)"
        ;;
    *)
        echo "Usage: $0 [firmware|backend|validation|docker|all]"
        exit 1
        ;;
esac

echo ""
echo "=========================================="
echo "Build complete!"
echo "=========================================="
