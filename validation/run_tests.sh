#!/bin/bash
# Run validation suite

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
fi

# Activate virtual environment
source .venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -e . --quiet

# Create reports directory
mkdir -p reports

# Parse arguments
RUN_SMOKE=false
RUN_INTEGRATION=false
RUN_PERFORMANCE=false
RUN_ALL=true

while [[ $# -gt 0 ]]; do
    case $1 in
        --smoke)
            RUN_SMOKE=true
            RUN_ALL=false
            shift
            ;;
        --integration)
            RUN_INTEGRATION=true
            RUN_ALL=false
            shift
            ;;
        --performance)
            RUN_PERFORMANCE=true
            RUN_ALL=false
            shift
            ;;
        --help)
            echo "Usage: $0 [options]"
            echo "Options:"
            echo "  --smoke        Run smoke tests only"
            echo "  --integration  Run integration tests only"
            echo "  --performance  Run performance tests only"
            echo "  --help         Show this help message"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

echo "==================================="
echo "SysMonitor Validation Suite"
echo "==================================="
echo ""

if [ "$RUN_ALL" = true ]; then
    echo "Running all tests..."
    pytest tests/ -v --html=reports/test_report.html --self-contained-html --cov=. --cov-report=html:reports/coverage
elif [ "$RUN_SMOKE" = true ]; then
    echo "Running smoke tests..."
    pytest tests/ -v -m smoke --html=reports/smoke_report.html --self-contained-html
elif [ "$RUN_INTEGRATION" = true ]; then
    echo "Running integration tests..."
    pytest tests/ -v -m integration --html=reports/integration_report.html --self-contained-html
elif [ "$RUN_PERFORMANCE" = true ]; then
    echo "Running performance tests..."
    pytest tests/ -v -m performance --html=reports/performance_report.html --self-contained-html
fi

echo ""
echo "==================================="
echo "Test run complete!"
echo "Reports available in: reports/"
echo "==================================="
