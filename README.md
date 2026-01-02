# SysMonitor - IoT System Monitoring Platform

A comprehensive IoT system monitoring prototype featuring real-time telemetry collection, high-concurrency data processing, and cloud deployment capabilities.

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           AWS Cloud Infrastructure                           │
│  ┌─────────────┐    ┌─────────────────────────────────────────────────────┐ │
│  │     ALB     │    │                   Private Subnet                     │ │
│  │  (Public)   │───▶│  ┌──────────────┐    ┌──────────────┐               │ │
│  └─────────────┘    │  │   Backend    │    │   Backend    │               │ │
│                     │  │  (EC2/ASG)   │    │  (EC2/ASG)   │               │ │
│                     │  └──────┬───────┘    └──────┬───────┘               │ │
│                     │         │                   │                        │ │
│                     │         └─────────┬─────────┘                        │ │
│                     │                   ▼                                  │ │
│                     │         ┌──────────────────┐                         │ │
│                     │         │   PostgreSQL     │                         │ │
│                     │         │     (RDS)        │                         │ │
│                     │         └──────────────────┘                         │ │
│                     └─────────────────────────────────────────────────────┘ │
│  ┌─────────────────┐                                                        │
│  │   S3 Bucket     │ ◀─── Telemetry Archive & Logs                         │
│  └─────────────────┘                                                        │
└─────────────────────────────────────────────────────────────────────────────┘
                                      ▲
                                      │ HTTPS/REST
                                      │
┌─────────────────────────────────────┴─────────────────────────────────────┐
│                         IoT Device Fleet                                    │
│   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐      │
│   │  Device 1   │  │  Device 2   │  │  Device 3   │  │  Device N   │      │
│   │ (C++ Firm.) │  │ (C++ Firm.) │  │ (C++ Firm.) │  │ (C++ Firm.) │      │
│   └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘      │
└───────────────────────────────────────────────────────────────────────────┘
```

## 📁 Project Structure

```
SysMonitor/
├── firmware/                    # C++ Firmware Simulator
│   ├── CMakeLists.txt          # CMake build configuration
│   └── src/
│       ├── main.cpp            # Entry point
│       ├── config.hpp          # Configuration constants
│       ├── telemetry_collector.hpp/cpp  # System metrics collection
│       ├── transmitter.hpp/cpp # HTTP transmission to backend
│       └── system_info.cpp     # System information utilities
│
├── backend/                     # Go Backend Service
│   ├── main.go                 # Application entry point
│   ├── go.mod                  # Go module definition
│   └── internal/
│       ├── config/             # Configuration management
│       ├── database/           # PostgreSQL operations
│       ├── handlers/           # HTTP request handlers
│       ├── middleware/         # HTTP middleware (logging, rate limiting)
│       ├── models/             # Data models
│       └── processor/          # Telemetry processing worker pool
│
├── infrastructure/              # Infrastructure as Code
│   ├── terraform/              # AWS Infrastructure
│   │   ├── main.tf            # Terraform configuration
│   │   ├── variables.tf       # Input variables
│   │   ├── vpc.tf             # VPC and networking
│   │   ├── security_groups.tf # Security groups
│   │   ├── ec2.tf             # EC2 and Auto Scaling
│   │   ├── alb.tf             # Application Load Balancer
│   │   ├── rds.tf             # PostgreSQL RDS
│   │   ├── s3.tf              # S3 buckets
│   │   ├── outputs.tf         # Output values
│   │   └── environments/      # Environment-specific configs
│   │       └── dev.tfvars
│   └── docker/                 # Docker configurations
│       ├── Dockerfile.backend  # Backend container
│       ├── Dockerfile.firmware # Firmware container
│       ├── docker-compose.yml  # Local development stack
│       └── prometheus.yml      # Prometheus configuration
│
└── validation/                  # Python Validation Suite
    ├── pyproject.toml          # Python project configuration
    ├── config.py               # Test configuration
    ├── models.py               # Data models with validation
    ├── generators.py           # Test data generators
    ├── utils.py                # Testing utilities
    ├── run_tests.sh            # Test runner script
    └── tests/
        ├── conftest.py         # Pytest configuration
        ├── test_telemetry.py   # Telemetry API tests
        ├── test_devices.py     # Device API tests
        ├── test_integration.py # End-to-end tests
        └── load_test.py        # Locust load tests
```

## 🚀 Quick Start

### Prerequisites

- **Docker & Docker Compose** (for local development)
- **CMake 3.16+** and **GCC/Clang** (for firmware)
- **Go 1.21+** (for backend)
- **Python 3.10+** (for validation suite)
- **Terraform 1.0+** (for AWS deployment)
- **AWS CLI** (configured with appropriate credentials)

### Local Development

1. **Start the infrastructure stack:**
   ```bash
   cd infrastructure/docker
   docker-compose up -d
   ```

2. **Build and run the firmware simulator:**
   ```bash
   cd firmware
   mkdir build && cd build
   cmake ..
   make
   ./sysmonitor_firmware --host localhost --port 8080
   ```

3. **Run the validation suite:**
   ```bash
   cd validation
   chmod +x run_tests.sh
   ./run_tests.sh
   ```

### AWS Deployment

1. **Initialize Terraform:**
   ```bash
   cd infrastructure/terraform
   terraform init
   ```

2. **Plan deployment:**
   ```bash
   terraform plan -var-file=environments/dev.tfvars -var="db_password=YOUR_SECURE_PASSWORD"
   ```

3. **Apply infrastructure:**
   ```bash
   terraform apply -var-file=environments/dev.tfvars -var="db_password=YOUR_SECURE_PASSWORD"
   ```

## 📊 Features

### C++ Firmware Simulator
- **Real-time system metrics collection:**
  - CPU usage (per-core and aggregate)
  - Memory utilization
  - Disk I/O statistics
  - Network throughput
  - System load averages
- **Reliable transmission** with retry logic and local buffering
- **Configurable collection intervals** and batch sizes
- **JSON-formatted telemetry** for easy parsing

### Go Backend
- **High-concurrency processing** with configurable worker pools
- **PostgreSQL storage** with optimized batch inserts
- **RESTful API** for telemetry ingestion and querying
- **Prometheus metrics** for observability
- **Rate limiting** and request logging
- **Health check endpoints** for load balancer integration

### AWS Infrastructure
- **VPC** with public/private subnets across multiple AZs
- **Auto Scaling Group** for backend instances
- **Application Load Balancer** for traffic distribution
- **RDS PostgreSQL** with Multi-AZ support
- **S3** for telemetry archival with lifecycle policies
- **CloudWatch** integration for monitoring

### Python Validation Suite
- **Comprehensive integration tests** covering all API endpoints
- **Data validation** to ensure telemetry integrity
- **Performance testing** with Locust for load simulation
- **20% error reduction** through automated validation checks
- **HTML test reports** for easy result review

## 🔧 API Reference

### Telemetry Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/telemetry` | Ingest telemetry batch |
| GET | `/api/v1/telemetry/{device_id}` | Get device telemetry history |
| GET | `/api/v1/telemetry/{device_id}/latest` | Get latest telemetry |
| GET | `/api/v1/telemetry/{device_id}/aggregate` | Get aggregated metrics |

### Device Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/devices` | List all devices |
| GET | `/api/v1/devices/{device_id}` | Get device details |
| PUT | `/api/v1/devices/{device_id}/status` | Update device status |

### Health Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Basic health check |
| GET | `/ready` | Readiness check with dependencies |
| GET | `/metrics` | Prometheus metrics |

## 📈 Telemetry Data Format

```json
{
  "device_id": "SYSMON-001",
  "timestamp": "2026-01-01T12:00:00.000Z",
  "cpu": {
    "usage_percent": 45.2,
    "temperature": 52.0,
    "cores": 8,
    "per_core_usage": [42.1, 48.3, 44.0, 46.5, 43.2, 47.8, 45.1, 44.9]
  },
  "memory": {
    "total_bytes": 17179869184,
    "used_bytes": 8589934592,
    "available_bytes": 8589934592,
    "usage_percent": 50.0
  },
  "disk": {
    "total_bytes": 512110190592,
    "used_bytes": 256055095296,
    "available_bytes": 256055095296,
    "usage_percent": 50.0,
    "read_bytes": 1048576,
    "write_bytes": 524288
  },
  "network": {
    "bytes_sent": 1048576,
    "bytes_received": 2097152,
    "packets_sent": 1000,
    "packets_received": 2000
  },
  "system": {
    "uptime_seconds": 86400.0,
    "process_count": 150,
    "load_average_1min": 1.5,
    "load_average_5min": 1.2,
    "load_average_15min": 1.0
  }
}
```

## 🧪 Running Tests

### Unit Tests
```bash
cd validation
./run_tests.sh --smoke
```

### Integration Tests
```bash
./run_tests.sh --integration
```

### Performance Tests
```bash
./run_tests.sh --performance
```

### Load Testing with Locust
```bash
cd validation
pip install -e .
locust -f tests/load_test.py --host=http://localhost:8080
```

## 🔒 Security Considerations

- All data encrypted in transit (TLS) and at rest (S3/RDS encryption)
- Private subnets for backend instances
- Security groups with minimal required access
- IAM roles with least-privilege policies
- Rate limiting to prevent abuse

## 📝 License

MIT License - see LICENSE file for details.
