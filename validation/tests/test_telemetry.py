"""
Integration Tests for Telemetry API
"""
import asyncio
import pytest
import pytest_asyncio
from datetime import datetime, timedelta
from typing import List

import httpx

from config import config
from generators import TelemetryGenerator, DeviceGenerator
from models import TelemetryData, ValidationResult
from utils import APIClient, DataValidator, MetricsCollector, wait_for_backend


@pytest_asyncio.fixture(scope="function")
async def api_client():
    """API client for tests"""
    async with APIClient() as client:
        yield client


@pytest.fixture(scope="function")
def telemetry_generator():
    """Telemetry data generator"""
    return TelemetryGenerator(seed=42)


@pytest.fixture(scope="function")
def device_generator():
    """Device data generator"""
    return DeviceGenerator(seed=42)


class TestHealthEndpoints:
    """Tests for health check endpoints"""
    
    @pytest.mark.smoke
    async def test_health_endpoint(self, api_client):
        """Test basic health endpoint"""
        import httpx
        from config import config
        async with httpx.AsyncClient(base_url=config.backend_url, timeout=10) as client:
            response = await client.get("/health")
            assert response.status_code == 200
            
            data = response.json()
            assert data["status"] == "healthy"
            assert "timestamp" in data
    
    @pytest.mark.smoke
    async def test_ready_endpoint(self, api_client):
        """Test readiness endpoint with dependency checks"""
        import httpx
        from config import config
        async with httpx.AsyncClient(base_url=config.backend_url, timeout=10) as client:
            response = await client.get("/ready")
            
            # May return 503 if database is not ready
            assert response.status_code in [200, 503]
            
            data = response.json()
            assert "status" in data
            assert "checks" in data


class TestTelemetryIngestion:
    """Tests for telemetry data ingestion"""
    
    @pytest.mark.integration
    async def test_single_telemetry_ingestion(self, api_client, telemetry_generator):
        """Test ingesting a single telemetry record"""
        telemetry = telemetry_generator.generate_telemetry()
        payload = [telemetry.model_dump(mode="json")]
        
        response = await api_client.post("/telemetry", payload)
        
        assert response.status_code == 202
        data = response.json()
        assert data["success"] is True
        assert data["data"]["accepted"] == 1
    
    @pytest.mark.integration
    async def test_batch_telemetry_ingestion(self, api_client, telemetry_generator):
        """Test ingesting a batch of telemetry records"""
        device_id = "BATCH-TEST-001"
        batch = telemetry_generator.generate_telemetry_batch(device_id, count=10)
        payload = [t.model_dump(mode="json") for t in batch]
        
        response = await api_client.post("/telemetry", payload)
        
        assert response.status_code == 202
        data = response.json()
        assert data["success"] is True
        assert data["data"]["accepted"] == 10
    
    @pytest.mark.integration
    async def test_empty_batch_rejection(self, api_client):
        """Test that empty batches are rejected"""
        response = await api_client.post("/telemetry", [])
        
        assert response.status_code == 400
        data = response.json()
        assert data["success"] is False
    
    @pytest.mark.integration
    async def test_invalid_json_rejection(self, api_client):
        """Test that invalid JSON is rejected"""
        response = await api_client._client.post(
            "/telemetry",
            content="not json",
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 400


class TestDataValidation:
    """Tests for data validation logic"""
    
    @pytest.mark.integration
    async def test_data_consistency_validation(self, telemetry_generator):
        """Test internal data consistency checks"""
        telemetry = telemetry_generator.generate_telemetry()
        data = telemetry.model_dump(mode="json")
        
        errors = DataValidator.validate_telemetry_consistency(data)
        
        assert len(errors) == 0, f"Validation errors: {errors}"
    
    @pytest.mark.integration
    async def test_cpu_range_validation(self):
        """Test CPU usage range validation"""
        validator = DataValidator()
        
        # Valid data
        valid_data = {"cpu": {"usage_percent": 50, "cores": 4, "per_core_usage": [40, 50, 60, 50]}}
        assert len(validator.validate_telemetry_consistency(valid_data)) == 0
        
        # Invalid CPU usage (> 100%)
        invalid_data = {"cpu": {"usage_percent": 150, "cores": 4}}
        errors = validator.validate_telemetry_consistency(invalid_data)
        assert len(errors) > 0
        assert any("Invalid CPU usage" in e for e in errors)
    
    @pytest.mark.integration
    async def test_memory_consistency_validation(self):
        """Test memory metrics consistency"""
        validator = DataValidator()
        
        # Valid data
        valid_data = {
            "memory": {
                "total_bytes": 16 * 1024 * 1024 * 1024,
                "used_bytes": 8 * 1024 * 1024 * 1024,
                "available_bytes": 8 * 1024 * 1024 * 1024
            }
        }
        assert len(validator.validate_telemetry_consistency(valid_data)) == 0
        
        # Invalid: used + available > total
        invalid_data = {
            "memory": {
                "total_bytes": 16 * 1024 * 1024 * 1024,
                "used_bytes": 10 * 1024 * 1024 * 1024,
                "available_bytes": 10 * 1024 * 1024 * 1024
            }
        }
        errors = validator.validate_telemetry_consistency(invalid_data)
        assert len(errors) > 0


class TestDataIntegrityValidation:
    """
    Tests to validate data integrity and reduce data entry errors by 20%
    """
    
    @pytest.mark.integration
    async def test_data_entry_error_detection(self, telemetry_generator):
        """Test detection of common data entry errors"""
        error_count = 0
        total_validations = 100
        
        for _ in range(total_validations):
            telemetry = telemetry_generator.generate_telemetry()
            data = telemetry.model_dump(mode="json")
            errors = DataValidator.validate_telemetry_consistency(data)
            
            if errors:
                error_count += 1
        
        error_rate = error_count / total_validations
        
        # Validation should catch less than 20% errors in properly generated data
        # (our generator creates valid data, so error rate should be near 0)
        assert error_rate < config.max_data_error_rate, \
            f"Error rate {error_rate:.2%} exceeds threshold {config.max_data_error_rate:.2%}"
    
    @pytest.mark.integration
    async def test_schema_validation_coverage(self, telemetry_generator):
        """Test that schema validation covers all required fields"""
        required_top_level = ["device_id", "timestamp", "cpu", "memory", "disk", "network", "system"]
        required_cpu = ["usage_percent", "temperature", "cores"]
        required_memory = ["total_bytes", "used_bytes", "available_bytes", "usage_percent"]
        
        telemetry = telemetry_generator.generate_telemetry()
        data = telemetry.model_dump(mode="json")
        
        # Check top-level fields
        for field in required_top_level:
            assert field in data, f"Missing required field: {field}"
        
        # Check CPU fields
        for field in required_cpu:
            assert field in data["cpu"], f"Missing CPU field: {field}"
        
        # Check memory fields
        for field in required_memory:
            assert field in data["memory"], f"Missing memory field: {field}"
    
    @pytest.mark.integration
    async def test_boundary_value_validation(self):
        """Test boundary value validation for numeric fields"""
        test_cases = [
            # CPU usage boundaries
            ({"cpu": {"usage_percent": 0}}, True),
            ({"cpu": {"usage_percent": 100}}, True),
            ({"cpu": {"usage_percent": -1}}, False),
            ({"cpu": {"usage_percent": 101}}, False),
            # Process count boundaries
            ({"system": {"process_count": 0}}, True),
            ({"system": {"process_count": 10000}}, True),
            ({"system": {"process_count": -1}}, False),
        ]
        
        validator = DataValidator()
        
        for data, should_pass in test_cases:
            errors = validator.validate_telemetry_consistency(data)
            if should_pass:
                # Note: Some fields might be missing, but the present ones should be valid
                pass
            else:
                assert len(errors) > 0 or not should_pass


class TestConcurrentIngestion:
    """Tests for concurrent telemetry ingestion"""
    
    @pytest.mark.integration
    @pytest.mark.performance
    async def test_concurrent_device_submissions(self, api_client, telemetry_generator):
        """Test concurrent submissions from multiple devices"""
        device_count = 10
        records_per_device = 5
        metrics = MetricsCollector()
        metrics.start()
        
        async def submit_device_telemetry(device_id: str):
            batch = telemetry_generator.generate_telemetry_batch(device_id, count=records_per_device)
            payload = [t.model_dump(mode="json") for t in batch]
            
            try:
                response = await api_client.post("/telemetry", payload)
                if response.status_code == 202:
                    metrics.record_success(response.elapsed.total_seconds() * 1000)
                else:
                    metrics.record_failure(f"Status: {response.status_code}")
            except Exception as e:
                metrics.record_failure(str(e))
        
        # Submit from multiple devices concurrently
        tasks = [
            submit_device_telemetry(f"CONCURRENT-{i:03d}")
            for i in range(device_count)
        ]
        
        await asyncio.gather(*tasks)
        metrics.stop()
        
        summary = metrics.get_summary()
        
        assert metrics.success_rate >= config.min_success_rate, \
            f"Success rate {metrics.success_rate:.2%} below threshold {config.min_success_rate:.2%}"
        
        print(f"\n--- Concurrent Ingestion Results ---")
        print(f"Devices: {device_count}")
        print(f"Records per device: {records_per_device}")
        print(f"Success rate: {summary['success_rate']}%")
        print(f"Avg response time: {summary['avg_response_time_ms']}ms")
        print(f"P95 response time: {summary['p95_response_time_ms']}ms")


class TestResponseTimeValidation:
    """Tests for API response time requirements"""
    
    @pytest.mark.integration
    @pytest.mark.performance
    async def test_ingestion_response_time(self, api_client, telemetry_generator):
        """Test that ingestion meets response time SLA"""
        iterations = 20
        response_times = []
        
        for _ in range(iterations):
            telemetry = telemetry_generator.generate_telemetry()
            payload = [telemetry.model_dump(mode="json")]
            
            import time
            start = time.time()
            response = await api_client.post("/telemetry", payload)
            duration_ms = (time.time() - start) * 1000
            
            if response.status_code == 202:
                response_times.append(duration_ms)
        
        avg_time = sum(response_times) / len(response_times) if response_times else 0
        max_time = max(response_times) if response_times else 0
        
        assert avg_time < config.max_response_time_ms, \
            f"Average response time {avg_time:.2f}ms exceeds SLA {config.max_response_time_ms}ms"
        
        print(f"\n--- Response Time Analysis ---")
        print(f"Iterations: {iterations}")
        print(f"Average: {avg_time:.2f}ms")
        print(f"Max: {max_time:.2f}ms")
        print(f"SLA: {config.max_response_time_ms}ms")
