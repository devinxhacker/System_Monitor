"""
Performance Tests using Locust for Load Testing
"""
import random
from datetime import datetime
from locust import HttpUser, task, between

from generators import TelemetryGenerator


class IoTDeviceUser(HttpUser):
    """Simulates an IoT device sending telemetry data"""
    
    wait_time = between(1, 5)  # Wait 1-5 seconds between tasks
    
    def on_start(self):
        """Initialize device when user starts"""
        self.device_id = f"LOAD-TEST-{random.randint(10000, 99999)}"
        self.generator = TelemetryGenerator()
    
    @task(10)
    def send_telemetry(self):
        """Send telemetry data (main task, weighted 10)"""
        telemetry = self.generator.generate_telemetry(device_id=self.device_id)
        payload = [telemetry.model_dump(mode="json")]
        
        with self.client.post(
            "/api/v1/telemetry",
            json=payload,
            catch_response=True
        ) as response:
            if response.status_code == 202:
                response.success()
            else:
                response.failure(f"Got status code {response.status_code}")
    
    @task(1)
    def health_check(self):
        """Check health endpoint (weighted 1)"""
        self.client.get("/health")
    
    @task(2)
    def get_device_info(self):
        """Get device info (weighted 2)"""
        self.client.get(f"/api/v1/devices/{self.device_id}")


class BurstDeviceUser(HttpUser):
    """Simulates burst traffic from devices"""
    
    wait_time = between(0.1, 0.5)  # Aggressive timing
    
    def on_start(self):
        self.device_id = f"BURST-{random.randint(10000, 99999)}"
        self.generator = TelemetryGenerator()
    
    @task
    def send_telemetry_burst(self):
        """Send burst of telemetry data"""
        batch = self.generator.generate_telemetry_batch(
            self.device_id,
            count=random.randint(5, 20)
        )
        payload = [t.model_dump(mode="json") for t in batch]
        
        with self.client.post(
            "/api/v1/telemetry",
            json=payload,
            catch_response=True
        ) as response:
            if response.status_code == 202:
                response.success()
            else:
                response.failure(f"Got status code {response.status_code}")
