"""
Validation Utilities and Helpers
"""
import asyncio
import time
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

import httpx
import structlog

from config import config
from models import ValidationResult

logger = structlog.get_logger()


class ValidationError(Exception):
    """Custom exception for validation failures"""
    pass


class DataValidator:
    """Validates data integrity and consistency"""
    
    @staticmethod
    def validate_telemetry_consistency(data: dict) -> List[str]:
        """Validate internal consistency of telemetry data"""
        errors = []
        
        # CPU validation
        cpu = data.get("cpu", {})
        if cpu.get("usage_percent", 0) < 0 or cpu.get("usage_percent", 0) > 100:
            errors.append(f"Invalid CPU usage: {cpu.get('usage_percent')}")
        
        per_core = cpu.get("per_core_usage", [])
        if per_core and cpu.get("cores", 0) != len(per_core):
            errors.append(f"Core count mismatch: {cpu.get('cores')} vs {len(per_core)}")
        
        # Memory validation
        memory = data.get("memory", {})
        total = memory.get("total_bytes", 0)
        used = memory.get("used_bytes", 0)
        available = memory.get("available_bytes", 0)
        
        if used + available > total * 1.01:  # Allow 1% tolerance
            errors.append(f"Memory inconsistency: used({used}) + available({available}) > total({total})")
        
        # Disk validation
        disk = data.get("disk", {})
        total = disk.get("total_bytes", 0)
        used = disk.get("used_bytes", 0)
        
        if used > total:
            errors.append(f"Disk used ({used}) exceeds total ({total})")
        
        # System validation
        system = data.get("system", {})
        if system.get("process_count", 0) < 0:
            errors.append(f"Invalid process count: {system.get('process_count')}")
        
        return errors
    
    @staticmethod
    def validate_device_data(data: dict) -> List[str]:
        """Validate device data"""
        errors = []
        
        required_fields = ["id", "name", "type", "status"]
        for field in required_fields:
            if not data.get(field):
                errors.append(f"Missing required field: {field}")
        
        valid_statuses = ["online", "offline", "maintenance"]
        if data.get("status") and data["status"] not in valid_statuses:
            errors.append(f"Invalid status: {data['status']}")
        
        return errors


class MetricsCollector:
    """Collects and analyzes test metrics"""
    
    def __init__(self):
        self.response_times: List[float] = []
        self.success_count: int = 0
        self.failure_count: int = 0
        self.errors: List[str] = []
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None
    
    def start(self):
        self.start_time = datetime.utcnow()
    
    def stop(self):
        self.end_time = datetime.utcnow()
    
    def record_success(self, response_time_ms: float):
        self.response_times.append(response_time_ms)
        self.success_count += 1
    
    def record_failure(self, error: str, response_time_ms: float = 0):
        if response_time_ms:
            self.response_times.append(response_time_ms)
        self.failure_count += 1
        self.errors.append(error)
    
    @property
    def total_requests(self) -> int:
        return self.success_count + self.failure_count
    
    @property
    def success_rate(self) -> float:
        if self.total_requests == 0:
            return 0.0
        return self.success_count / self.total_requests
    
    @property
    def error_rate(self) -> float:
        if self.total_requests == 0:
            return 0.0
        return self.failure_count / self.total_requests
    
    @property
    def avg_response_time(self) -> float:
        if not self.response_times:
            return 0.0
        return sum(self.response_times) / len(self.response_times)
    
    @property
    def max_response_time(self) -> float:
        if not self.response_times:
            return 0.0
        return max(self.response_times)
    
    @property
    def min_response_time(self) -> float:
        if not self.response_times:
            return 0.0
        return min(self.response_times)
    
    @property
    def p95_response_time(self) -> float:
        if not self.response_times:
            return 0.0
        sorted_times = sorted(self.response_times)
        index = int(len(sorted_times) * 0.95)
        return sorted_times[index]
    
    @property
    def duration_seconds(self) -> float:
        if not self.start_time or not self.end_time:
            return 0.0
        return (self.end_time - self.start_time).total_seconds()
    
    def get_summary(self) -> Dict[str, Any]:
        return {
            "total_requests": self.total_requests,
            "successful": self.success_count,
            "failed": self.failure_count,
            "success_rate": round(self.success_rate * 100, 2),
            "error_rate": round(self.error_rate * 100, 2),
            "avg_response_time_ms": round(self.avg_response_time, 2),
            "max_response_time_ms": round(self.max_response_time, 2),
            "min_response_time_ms": round(self.min_response_time, 2),
            "p95_response_time_ms": round(self.p95_response_time, 2),
            "duration_seconds": round(self.duration_seconds, 2),
            "requests_per_second": round(self.total_requests / max(self.duration_seconds, 0.001), 2),
        }


class APIClient:
    """HTTP client for API testing"""
    
    def __init__(self, base_url: str = None, timeout: int = None):
        self.base_url = base_url or config.api_base_url
        self.timeout = timeout or config.backend_timeout
        self._client: Optional[httpx.AsyncClient] = None
    
    async def __aenter__(self):
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=self.timeout,
            headers={"Content-Type": "application/json"}
        )
        return self
    
    async def __aexit__(self, *args):
        if self._client:
            await self._client.aclose()
    
    async def post(self, path: str, data: Any) -> httpx.Response:
        start = time.time()
        try:
            response = await self._client.post(path, json=data)
            return response
        finally:
            duration = (time.time() - start) * 1000
            logger.debug("HTTP POST", path=path, duration_ms=round(duration, 2))
    
    async def get(self, path: str, params: dict = None) -> httpx.Response:
        start = time.time()
        try:
            response = await self._client.get(path, params=params)
            return response
        finally:
            duration = (time.time() - start) * 1000
            logger.debug("HTTP GET", path=path, duration_ms=round(duration, 2))
    
    async def health_check(self) -> bool:
        """Check if the backend is healthy"""
        try:
            response = await self._client.get("/health")
            return response.status_code == 200
        except Exception as e:
            logger.error("Health check failed", error=str(e))
            return False


async def wait_for_backend(max_retries: int = 30, delay: float = 2.0) -> bool:
    """Wait for backend to become available"""
    async with APIClient(base_url=config.backend_url) as client:
        for attempt in range(max_retries):
            try:
                if await client.health_check():
                    logger.info("Backend is ready", attempts=attempt + 1)
                    return True
            except Exception:
                pass
            
            logger.debug("Waiting for backend", attempt=attempt + 1, max=max_retries)
            await asyncio.sleep(delay)
    
    logger.error("Backend not available after max retries")
    return False


def timed_test(func: Callable) -> Callable:
    """Decorator to time test execution"""
    async def wrapper(*args, **kwargs):
        start = time.time()
        result = await func(*args, **kwargs)
        duration = (time.time() - start) * 1000
        logger.info(f"Test completed", test=func.__name__, duration_ms=round(duration, 2))
        return result
    return wrapper
