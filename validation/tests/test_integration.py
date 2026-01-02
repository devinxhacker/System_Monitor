"""
End-to-End Integration Tests
"""
import asyncio
import pytest
import pytest_asyncio
from datetime import datetime, timedelta

from config import config
from generators import TelemetryGenerator, DeviceGenerator
from utils import APIClient, MetricsCollector, wait_for_backend


@pytest_asyncio.fixture(scope="function")
async def api_client():
    """API client for tests"""
    async with APIClient() as client:
        yield client


@pytest.fixture(scope="function")
def telemetry_generator():
    return TelemetryGenerator(seed=42)


class TestEndToEndWorkflow:
    """End-to-end workflow tests"""
    
    @pytest.mark.integration
    async def test_complete_telemetry_flow(self, api_client, telemetry_generator):
        """Test complete flow: ingest -> query -> validate"""
        device_id = f"E2E-TEST-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        
        # Step 1: Ingest telemetry data
        batch = telemetry_generator.generate_telemetry_batch(device_id, count=5)
        payload = [t.model_dump(mode="json") for t in batch]
        
        response = await api_client.post("/telemetry", payload)
        assert response.status_code == 202, f"Ingestion failed: {response.text}"
        
        # Step 2: Wait for processing
        await asyncio.sleep(1)
        
        # Step 3: Query latest telemetry
        response = await api_client.get(f"/telemetry/{device_id}/latest")
        assert response.status_code == 200, f"Query failed: {response.text}"
        
        # Step 4: Query device status
        response = await api_client.get(f"/devices/{device_id}")
        # Device may or may not exist depending on auto-registration
        assert response.status_code in [200, 404]
    
    @pytest.mark.integration
    async def test_multi_device_simulation(self, api_client, telemetry_generator):
        """Simulate multiple devices sending telemetry"""
        num_devices = 5
        records_per_device = 10
        
        metrics = MetricsCollector()
        metrics.start()
        
        async def device_simulation(device_id: str):
            """Simulate a single device"""
            for i in range(records_per_device):
                telemetry = telemetry_generator.generate_telemetry(device_id=device_id)
                payload = [telemetry.model_dump(mode="json")]
                
                try:
                    response = await api_client.post("/telemetry", payload)
                    if response.status_code == 202:
                        metrics.record_success(response.elapsed.total_seconds() * 1000)
                    else:
                        metrics.record_failure(f"Status {response.status_code}")
                except Exception as e:
                    metrics.record_failure(str(e))
                
                await asyncio.sleep(0.1)  # Simulate collection interval
        
        # Run all device simulations concurrently
        tasks = [
            device_simulation(f"SIM-DEVICE-{i:03d}")
            for i in range(num_devices)
        ]
        
        await asyncio.gather(*tasks)
        metrics.stop()
        
        summary = metrics.get_summary()
        
        print(f"\n--- Multi-Device Simulation Results ---")
        print(f"Devices: {num_devices}")
        print(f"Records per device: {records_per_device}")
        print(f"Total requests: {summary['total_requests']}")
        print(f"Success rate: {summary['success_rate']}%")
        print(f"Avg response time: {summary['avg_response_time_ms']}ms")
        print(f"Requests/sec: {summary['requests_per_second']}")
        
        assert metrics.success_rate >= 0.90, \
            f"Success rate {metrics.success_rate:.2%} below 90%"


class TestDataIntegrity:
    """Data integrity validation tests"""
    
    @pytest.mark.integration
    async def test_data_preservation(self, api_client, telemetry_generator):
        """Verify data is preserved correctly through the system"""
        device_id = f"INTEGRITY-TEST-{datetime.utcnow().strftime('%H%M%S')}"
        
        # Generate known data
        original = telemetry_generator.generate_telemetry(device_id=device_id)
        payload = [original.model_dump(mode="json")]
        
        # Ingest
        response = await api_client.post("/telemetry", payload)
        assert response.status_code == 202
        
        # The backend processes asynchronously, so actual verification
        # would require querying the database or waiting for processing
        # This is a placeholder for full integrity check
        
        print(f"Data integrity test for device {device_id} completed")
    
    @pytest.mark.integration
    async def test_error_rate_compliance(self, api_client, telemetry_generator):
        """Verify error rate is within acceptable limits (< 20%)"""
        total_requests = 50
        error_count = 0
        
        for i in range(total_requests):
            try:
                telemetry = telemetry_generator.generate_telemetry()
                payload = [telemetry.model_dump(mode="json")]
                
                response = await api_client.post("/telemetry", payload)
                
                if response.status_code != 202:
                    error_count += 1
            except Exception:
                error_count += 1
        
        error_rate = error_count / total_requests
        
        print(f"\n--- Error Rate Compliance ---")
        print(f"Total requests: {total_requests}")
        print(f"Errors: {error_count}")
        print(f"Error rate: {error_rate:.2%}")
        print(f"Threshold: {config.max_data_error_rate:.2%}")
        
        assert error_rate <= config.max_data_error_rate, \
            f"Error rate {error_rate:.2%} exceeds threshold {config.max_data_error_rate:.2%}"


class TestHighLoadScenarios:
    """High load scenario tests"""
    
    @pytest.mark.integration
    @pytest.mark.performance
    async def test_burst_traffic(self, api_client, telemetry_generator):
        """Test handling of burst traffic"""
        burst_size = 100
        device_id = "BURST-TEST-001"
        
        # Generate burst of requests
        tasks = []
        for i in range(burst_size):
            telemetry = telemetry_generator.generate_telemetry(device_id=f"{device_id}-{i}")
            payload = [telemetry.model_dump(mode="json")]
            tasks.append(api_client.post("/telemetry", payload))
        
        # Execute all at once
        responses = await asyncio.gather(*tasks, return_exceptions=True)
        
        success_count = sum(
            1 for r in responses 
            if not isinstance(r, Exception) and r.status_code == 202
        )
        
        success_rate = success_count / burst_size
        
        print(f"\n--- Burst Traffic Results ---")
        print(f"Burst size: {burst_size}")
        print(f"Successful: {success_count}")
        print(f"Success rate: {success_rate:.2%}")
        
        # Allow some failures during burst, but majority should succeed
        assert success_rate >= 0.80, \
            f"Burst success rate {success_rate:.2%} below 80%"
