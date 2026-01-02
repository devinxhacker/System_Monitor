"""
SysMonitor Validation Suite Configuration
"""
import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    """Test configuration settings"""
    
    # Backend API
    backend_host: str = os.getenv("BACKEND_HOST", "localhost")
    backend_port: int = int(os.getenv("BACKEND_PORT", "8080"))
    backend_timeout: int = int(os.getenv("BACKEND_TIMEOUT", "30"))
    
    # Database
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgres://sysmonitor:sysmonitor@localhost:5432/sysmonitor"
    )
    
    # Test Configuration
    test_device_count: int = int(os.getenv("TEST_DEVICE_COUNT", "5"))
    test_telemetry_count: int = int(os.getenv("TEST_TELEMETRY_COUNT", "100"))
    
    # Validation Thresholds
    max_response_time_ms: int = int(os.getenv("MAX_RESPONSE_TIME_MS", "500"))
    min_success_rate: float = float(os.getenv("MIN_SUCCESS_RATE", "0.95"))
    max_data_error_rate: float = float(os.getenv("MAX_DATA_ERROR_RATE", "0.20"))  # 20% max error rate
    
    # Performance Testing
    concurrent_users: int = int(os.getenv("CONCURRENT_USERS", "50"))
    test_duration_seconds: int = int(os.getenv("TEST_DURATION_SECONDS", "60"))
    
    @property
    def backend_url(self) -> str:
        return f"http://{self.backend_host}:{self.backend_port}"
    
    @property
    def api_base_url(self) -> str:
        return f"{self.backend_url}/api/v1"


config = Config()
