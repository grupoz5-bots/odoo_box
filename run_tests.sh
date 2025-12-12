#!/bin/bash
# Test runner script for Odoo POS Hardware Integration
# Runs all test suites (Odoo module, Python service, JavaScript)

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Odoo POS Hardware Integration - Test Suite${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

# Function to print section headers
print_section() {
    echo -e "\n${YELLOW}>>> $1${NC}\n"
}

# Function to print success
print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

# Function to print error
print_error() {
    echo -e "${RED}✗ $1${NC}"
}

# Parse command line arguments
RUN_ODOO=true
RUN_PYTHON=true
RUN_JS=false
COVERAGE=false
VERBOSE=false

while [[ $# -gt 0 ]]; do
    case $1 in
        --odoo-only)
            RUN_PYTHON=false
            RUN_JS=false
            shift
            ;;
        --python-only)
            RUN_ODOO=false
            RUN_JS=false
            shift
            ;;
        --js-only)
            RUN_ODOO=false
            RUN_PYTHON=false
            RUN_JS=true
            shift
            ;;
        --coverage)
            COVERAGE=true
            shift
            ;;
        --verbose)
            VERBOSE=true
            shift
            ;;
        --help)
            echo "Usage: ./run_tests.sh [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --odoo-only     Run only Odoo module tests"
            echo "  --python-only   Run only Python service tests"
            echo "  --js-only       Run only JavaScript tests"
            echo "  --coverage      Generate coverage report"
            echo "  --verbose       Verbose output"
            echo "  --help          Show this help message"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            echo "Use --help for usage information"
            exit 1
            ;;
    esac
done

# 1. Run Python Service Tests (pytest)
if [ "$RUN_PYTHON" = true ]; then
    print_section "Running Python Hardware Service Tests (pytest)"

    if [ ! -d "venv" ]; then
        echo "Creating virtual environment..."
        python3 -m venv venv
    fi

    echo "Activating virtual environment..."
    source venv/bin/activate

    echo "Installing test dependencies..."
    pip install -q -r requirements-test.txt

    echo "Running pytest..."
    if [ "$COVERAGE" = true ]; then
        pytest tests/ -v --cov=src --cov-report=html --cov-report=term-missing
        print_success "Python tests completed with coverage report (see htmlcov/index.html)"
    else
        pytest tests/ -v
        print_success "Python tests completed"
    fi

    deactivate
fi

# 2. Run Odoo Module Tests
if [ "$RUN_ODOO" = true ]; then
    print_section "Running Odoo Module Tests"

    # Check if Odoo container is running
    if ! docker ps | grep -q odoo_app; then
        print_error "Odoo container 'odoo_app' is not running"
        echo "Start it with: docker-compose up -d"
        exit 1
    fi

    # Get database name from environment or use default
    DB_NAME=${ODOO_DB:-"your_database"}

    echo "Running Odoo tests for pos_hardware module..."
    docker exec odoo_app odoo \
        -d "$DB_NAME" \
        --test-enable \
        --stop-after-init \
        -u pos_hardware \
        --log-level=test

    if [ $? -eq 0 ]; then
        print_success "Odoo module tests completed"
    else
        print_error "Odoo module tests failed"
        exit 1
    fi
fi

# 3. Run JavaScript Tests (QUnit)
if [ "$RUN_JS" = true ]; then
    print_section "Running JavaScript Tests (QUnit)"

    echo "JavaScript tests must be run through Odoo test interface:"
    echo "1. Open browser: http://localhost:8069/web/tests?mod=pos_hardware"
    echo "2. Or run via CLI with Odoo test runner"

    print_success "JavaScript test instructions displayed"
fi

# Summary
echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Test Suite Completed Successfully!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

if [ "$COVERAGE" = true ]; then
    echo "Coverage report: htmlcov/index.html"
fi

exit 0
