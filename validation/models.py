"""
Data Models for Validation Suite
"""
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class CPUMetrics(BaseModel):
    usage_percent: float = Field(..., ge=0, le=100, description="CPU usage percentage")
    temperature: float = Field(..., ge=-50, le=150, description="CPU temperature in Celsius")
    cores: int = Field(..., ge=1, le=256, description="Number of CPU cores")
    per_core_usage: List[float] = Field(default_factory=list)
    
    @field_validator('per_core_usage')
    @classmethod
    def validate_per_core(cls, v: List[float]) -> List[float]:
        for usage in v:
            if not 0 <= usage <= 100:
                raise ValueError(f"Per-core usage must be between 0 and 100, got {usage}")
        return v


class MemoryMetrics(BaseModel):
    total_bytes: int = Field(..., ge=0, description="Total memory in bytes")
    used_bytes: int = Field(..., ge=0, description="Used memory in bytes")
    available_bytes: int = Field(..., ge=0, description="Available memory in bytes")
    usage_percent: float = Field(..., ge=0, le=100, description="Memory usage percentage")
    
    @field_validator('used_bytes')
    @classmethod
    def validate_used(cls, v: int, info) -> int:
        if 'total_bytes' in info.data and v > info.data['total_bytes']:
            raise ValueError("Used bytes cannot exceed total bytes")
        return v


class DiskMetrics(BaseModel):
    total_bytes: int = Field(..., ge=0)
    used_bytes: int = Field(..., ge=0)
    available_bytes: int = Field(..., ge=0)
    usage_percent: float = Field(..., ge=0, le=100)
    read_bytes: int = Field(..., ge=0)
    write_bytes: int = Field(..., ge=0)


class NetworkMetrics(BaseModel):
    bytes_sent: int = Field(..., ge=0)
    bytes_received: int = Field(..., ge=0)
    packets_sent: int = Field(..., ge=0)
    packets_received: int = Field(..., ge=0)


class SystemMetrics(BaseModel):
    uptime_seconds: float = Field(..., ge=0)
    process_count: int = Field(..., ge=0, le=100000)
    load_average_1min: float = Field(..., ge=0)
    load_average_5min: float = Field(..., ge=0)
    load_average_15min: float = Field(..., ge=0)


class TelemetryData(BaseModel):
    device_id: str = Field(..., min_length=1, max_length=64)
    timestamp: datetime
    cpu: CPUMetrics
    memory: MemoryMetrics
    disk: DiskMetrics
    network: NetworkMetrics
    system: SystemMetrics


class Device(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=255)
    type: str = Field(..., min_length=1, max_length=64)
    status: str = Field(..., pattern="^(online|offline|maintenance)$")
    firmware_version: Optional[str] = None
    last_seen: Optional[datetime] = None


class APIResponse(BaseModel):
    success: bool
    data: Optional[dict | list] = None
    error: Optional[str] = None


class ValidationResult(BaseModel):
    """Result of a validation check"""
    test_name: str
    passed: bool
    message: str
    details: Optional[dict] = None
    duration_ms: float = 0
    timestamp: datetime = Field(default_factory=datetime.utcnow)
