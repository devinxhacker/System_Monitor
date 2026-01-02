"""
Pytest configuration and fixtures
"""
import asyncio
import pytest
import pytest_asyncio
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))


@pytest.fixture(scope="session")
def event_loop_policy():
    """Use default event loop policy."""
    return asyncio.DefaultEventLoopPolicy()


@pytest_asyncio.fixture(scope="function", autouse=True)
async def setup_test_environment():
    """Setup test environment before running tests"""
    from utils import wait_for_backend
    
    # Wait for backend to be ready
    backend_ready = await wait_for_backend(max_retries=5, delay=0.5)
    
    if not backend_ready:
        pytest.skip("Backend not available - skipping integration tests")
    
    yield
    
    print("\n=== Cleaning up test environment ===")


def pytest_configure(config):
    """Configure pytest with custom markers"""
    config.addinivalue_line(
        "markers", "integration: mark test as integration test"
    )
    config.addinivalue_line(
        "markers", "smoke: mark test as smoke test"
    )
    config.addinivalue_line(
        "markers", "performance: mark test as performance test"
    )


def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers based on test names"""
    for item in items:
        # Add integration marker to all tests in test_integration.py
        if "integration" in item.nodeid:
            item.add_marker(pytest.mark.integration)
        
        # Add performance marker to tests with 'performance' in name
        if "performance" in item.name.lower():
            item.add_marker(pytest.mark.performance)


def pytest_html_report_title(report):
    """Set HTML report title"""
    report.title = "SysMonitor Validation Suite Report"
