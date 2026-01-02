"""
Test Data Generators for Validation Suite
"""
import random
from datetime import datetime, timedelta
from typing import List
from faker import Faker

from models import (
    TelemetryData,
    CPUMetrics,
    MemoryMetrics,
    DiskMetrics,
    NetworkMetrics,
    SystemMetrics,
    Device,
)

fake = Faker()


class TelemetryGenerator:
    """Generates realistic telemetry data for testing"""
    
    def __init__(self, seed: int = None):
        if seed:
            random.seed(seed)
            fake.seed_instance(seed)
    
    def generate_cpu_metrics(self, cores: int = None) -> CPUMetrics:
        cores = cores or random.randint(2, 16)
        base_usage = random.uniform(5, 85)
        
        return CPUMetrics(
            usage_percent=round(base_usage, 2),
            temperature=round(random.uniform(35, 80), 1),
            cores=cores,
            per_core_usage=[
                round(random.uniform(max(0, base_usage - 20), min(100, base_usage + 20)), 2)
                for _ in range(cores)
            ]
        )
    
    def generate_memory_metrics(self, total_gb: int = None) -> MemoryMetrics:
        total_gb = total_gb or random.choice([4, 8, 16, 32, 64])
        total_bytes = total_gb * 1024 * 1024 * 1024
        usage_percent = random.uniform(20, 90)
        used_bytes = int(total_bytes * usage_percent / 100)
        available_bytes = total_bytes - used_bytes
        
        return MemoryMetrics(
            total_bytes=total_bytes,
            used_bytes=used_bytes,
            available_bytes=available_bytes,
            usage_percent=round(usage_percent, 2)
        )
    
    def generate_disk_metrics(self, total_gb: int = None) -> DiskMetrics:
        total_gb = total_gb or random.choice([128, 256, 512, 1024, 2048])
        total_bytes = total_gb * 1024 * 1024 * 1024
        usage_percent = random.uniform(10, 85)
        used_bytes = int(total_bytes * usage_percent / 100)
        available_bytes = total_bytes - used_bytes
        
        return DiskMetrics(
            total_bytes=total_bytes,
            used_bytes=used_bytes,
            available_bytes=available_bytes,
            usage_percent=round(usage_percent, 2),
            read_bytes=random.randint(0, 100 * 1024 * 1024),  # 0-100 MB
            write_bytes=random.randint(0, 50 * 1024 * 1024)   # 0-50 MB
        )
    
    def generate_network_metrics(self) -> NetworkMetrics:
        return NetworkMetrics(
            bytes_sent=random.randint(0, 10 * 1024 * 1024),
            bytes_received=random.randint(0, 50 * 1024 * 1024),
            packets_sent=random.randint(0, 10000),
            packets_received=random.randint(0, 50000)
        )
    
    def generate_system_metrics(self) -> SystemMetrics:
        return SystemMetrics(
            uptime_seconds=random.uniform(3600, 365 * 24 * 3600),  # 1 hour to 1 year
            process_count=random.randint(50, 500),
            load_average_1min=round(random.uniform(0.1, 4.0), 2),
            load_average_5min=round(random.uniform(0.1, 3.5), 2),
            load_average_15min=round(random.uniform(0.1, 3.0), 2)
        )
    
    def generate_telemetry(
        self,
        device_id: str = None,
        timestamp: datetime = None
    ) -> TelemetryData:
        """Generate a single telemetry record"""
        return TelemetryData(
            device_id=device_id or f"SYSMON-{fake.random_number(digits=6):06d}",
            timestamp=timestamp or datetime.utcnow(),
            cpu=self.generate_cpu_metrics(),
            memory=self.generate_memory_metrics(),
            disk=self.generate_disk_metrics(),
            network=self.generate_network_metrics(),
            system=self.generate_system_metrics()
        )
    
    def generate_telemetry_batch(
        self,
        device_id: str,
        count: int = 10,
        interval_seconds: int = 5
    ) -> List[TelemetryData]:
        """Generate a batch of telemetry records for a device"""
        base_time = datetime.utcnow() - timedelta(seconds=count * interval_seconds)
        
        return [
            self.generate_telemetry(
                device_id=device_id,
                timestamp=base_time + timedelta(seconds=i * interval_seconds)
            )
            for i in range(count)
        ]
    
    def generate_invalid_telemetry(self) -> dict:
        """Generate invalid telemetry data for error testing"""
        invalid_cases = [
            # Missing required field
            {"device_id": "TEST-001", "cpu": {}},
            # Invalid CPU usage (> 100%)
            {
                "device_id": "TEST-001",
                "timestamp": datetime.utcnow().isoformat(),
                "cpu": {"usage_percent": 150, "temperature": 50, "cores": 4}
            },
            # Negative memory
            {
                "device_id": "TEST-001",
                "timestamp": datetime.utcnow().isoformat(),
                "cpu": {"usage_percent": 50, "temperature": 50, "cores": 4},
                "memory": {"total_bytes": -1000, "used_bytes": 0}
            },
            # Empty device ID
            {
                "device_id": "",
                "timestamp": datetime.utcnow().isoformat(),
                "cpu": {"usage_percent": 50, "temperature": 50, "cores": 4}
            },
        ]
        return random.choice(invalid_cases)


class DeviceGenerator:
    """Generates device data for testing"""
    
    def __init__(self, seed: int = None):
        if seed:
            fake.seed_instance(seed)
    
    def generate_device(self, device_id: str = None) -> Device:
        """Generate a single device"""
        return Device(
            id=device_id or f"SYSMON-{fake.random_number(digits=6):06d}",
            name=f"{fake.word()}-{fake.random_number(digits=3)}",
            type=random.choice(["linux-sensor", "edge-device", "server", "iot-gateway"]),
            status=random.choice(["online", "offline", "maintenance"]),
            firmware_version=f"{random.randint(1, 3)}.{random.randint(0, 9)}.{random.randint(0, 99)}",
            last_seen=datetime.utcnow() - timedelta(minutes=random.randint(0, 60))
        )
    
    def generate_devices(self, count: int) -> List[Device]:
        """Generate multiple devices"""
        return [
            self.generate_device(f"SYSMON-{i:06d}")
            for i in range(1, count + 1)
        ]
