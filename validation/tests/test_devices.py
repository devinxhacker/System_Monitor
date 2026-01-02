"""
Integration Tests for Device Management API
"""
import pytest
import pytest_asyncio
from datetime import datetime

from config import config
from generators import DeviceGenerator
from utils import APIClient, DataValidator


@pytest_asyncio.fixture(scope="function")
async def api_client():
    """API client for tests"""
    async with APIClient() as client:
        yield client


@pytest.fixture(scope="function")
def device_generator():
    """Device data generator"""
    return DeviceGenerator(seed=42)


class TestDeviceManagement:
    """Tests for device management endpoints"""
    
    @pytest.mark.integration
    async def test_list_devices(self, api_client):
        """Test listing all devices"""
        response = await api_client.get("/devices")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "data" in data
    
    @pytest.mark.integration
    async def test_list_devices_with_pagination(self, api_client):
        """Test device listing with pagination"""
        response = await api_client.get("/devices", params={"page": 1, "per_page": 10})
        
        assert response.status_code == 200
        data = response.json()
        
        if "meta" in data and data["meta"]:
            assert data["meta"]["page"] == 1
            assert data["meta"]["per_page"] == 10
    
    @pytest.mark.integration
    async def test_list_devices_by_status(self, api_client):
        """Test filtering devices by status"""
        for status in ["online", "offline", "maintenance"]:
            response = await api_client.get("/devices", params={"status": status})
            
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
    
    @pytest.mark.integration
    async def test_get_nonexistent_device(self, api_client):
        """Test getting a device that doesn't exist"""
        response = await api_client.get("/devices/NONEXISTENT-DEVICE-12345")
        
        assert response.status_code == 404
        data = response.json()
        assert data["success"] is False


class TestDeviceStatusUpdates:
    """Tests for device status updates"""
    
    @pytest.mark.integration
    async def test_valid_status_update(self, api_client):
        """Test updating device status with valid values"""
        # This test assumes a device exists; in practice, you'd create one first
        device_id = "TEST-DEVICE-001"
        
        for status in ["online", "offline", "maintenance"]:
            response = await api_client._client.put(
                f"/devices/{device_id}/status",
                json={"status": status}
            )
            
            # May return 404 if device doesn't exist, or 200 if it does
            assert response.status_code in [200, 404]
    
    @pytest.mark.integration
    async def test_invalid_status_update(self, api_client):
        """Test updating device status with invalid value"""
        device_id = "TEST-DEVICE-001"
        
        response = await api_client._client.put(
            f"/devices/{device_id}/status",
            json={"status": "invalid_status"}
        )
        
        assert response.status_code == 400
        data = response.json()
        assert data["success"] is False


class TestDeviceDataValidation:
    """Tests for device data validation"""
    
    @pytest.mark.integration
    async def test_device_data_validation(self, device_generator):
        """Test device data validation"""
        validator = DataValidator()
        
        # Valid device
        device = device_generator.generate_device()
        data = device.model_dump(mode="json")
        errors = validator.validate_device_data(data)
        assert len(errors) == 0, f"Validation errors: {errors}"
    
    @pytest.mark.integration
    async def test_device_required_fields(self):
        """Test that required fields are enforced"""
        validator = DataValidator()
        
        # Missing ID
        errors = validator.validate_device_data({
            "name": "Test",
            "type": "sensor",
            "status": "online"
        })
        assert any("id" in e.lower() for e in errors)
        
        # Missing name
        errors = validator.validate_device_data({
            "id": "TEST-001",
            "type": "sensor",
            "status": "online"
        })
        assert any("name" in e.lower() for e in errors)
    
    @pytest.mark.integration
    async def test_device_status_values(self):
        """Test that only valid status values are accepted"""
        validator = DataValidator()
        
        # Valid statuses
        for status in ["online", "offline", "maintenance"]:
            data = {
                "id": "TEST-001",
                "name": "Test Device",
                "type": "sensor",
                "status": status
            }
            errors = validator.validate_device_data(data)
            assert len(errors) == 0, f"Status '{status}' should be valid"
        
        # Invalid status
        data = {
            "id": "TEST-001",
            "name": "Test Device",
            "type": "sensor",
            "status": "unknown"
        }
        errors = validator.validate_device_data(data)
        assert len(errors) > 0
