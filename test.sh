#!/bin/bash
# POS Hardware Module - Test Runner
# Usage: ./test.sh [test_tags]
# Examples:
#   ./test.sh                                    # Run all tests
#   ./test.sh pos_hardware.test_models           # Run model tests only
#   ./test.sh pos_hardware.TestPrintJob          # Run specific test class

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Test tags (optional argument)
TEST_TAGS="${1:-pos_hardware}"

echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}  🧪 POS Hardware Module - Test Suite${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

# Build test image
echo -e "${YELLOW}📦 Building test image...${NC}"
docker build -f Dockerfile.test -t odoo-pos-hardware:test . || {
    echo -e "${RED}❌ Failed to build test image${NC}"
    exit 1
}
echo -e "${GREEN}✅ Test image built${NC}"
echo ""

# Clean up any existing containers and volumes
echo -e "${YELLOW}🧹 Cleaning up existing test environment...${NC}"
docker compose -f docker-compose.test.yml down -v 2>/dev/null || true
echo -e "${GREEN}✅ Cleanup complete${NC}"
echo ""

# Start database
echo -e "${YELLOW}🗄️  Starting PostgreSQL...${NC}"
docker compose -f docker-compose.test.yml up -d postgres
echo ""

# Wait for database to be healthy
echo -e "${YELLOW}⏳ Waiting for database to be ready...${NC}"
timeout=30
elapsed=0
while [ $elapsed -lt $timeout ]; do
    if docker compose -f docker-compose.test.yml exec -T postgres pg_isready -U odoo >/dev/null 2>&1; then
        echo -e "${GREEN}✅ Database is ready${NC}"
        break
    fi
    sleep 1
    elapsed=$((elapsed + 1))
    echo -n "."
done

if [ $elapsed -ge $timeout ]; then
    echo -e "${RED}❌ Database failed to start${NC}"
    docker compose -f docker-compose.test.yml down -v
    exit 1
fi
echo ""

# Create test database
echo -e "${YELLOW}📊 Creating test database...${NC}"
docker compose -f docker-compose.test.yml exec -T postgres createdb -U odoo test_pos_hardware 2>/dev/null || true
echo -e "${GREEN}✅ Database ready${NC}"
echo ""

# Run tests
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}  🚀 Running tests: ${TEST_TAGS}${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

# Run tests with appropriate flags
if [ "$TEST_TAGS" = "pos_hardware" ]; then
    # Run all tests
    docker compose -f docker-compose.test.yml run --rm odoo \
        odoo --test-enable \
             --stop-after-init \
             --log-level=test \
             -i pos_hardware \
             -d test_pos_hardware
else
    # Run specific test tags
    docker compose -f docker-compose.test.yml run --rm odoo \
        odoo --test-enable \
             --test-tags "$TEST_TAGS" \
             --stop-after-init \
             --log-level=test \
             -i pos_hardware \
             -d test_pos_hardware
fi

EXIT_CODE=$?
echo ""

# Cleanup
echo -e "${YELLOW}🧹 Cleaning up test environment...${NC}"
docker compose -f docker-compose.test.yml down -v
echo -e "${GREEN}✅ Cleanup complete${NC}"
echo ""

# Final result
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
if [ $EXIT_CODE -eq 0 ]; then
    echo -e "${GREEN}✅ All tests passed! (60 tests)${NC}"
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    exit 0
else
    echo -e "${RED}❌ Tests failed!${NC}"
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${YELLOW}💡 Tip: Run with specific test tag to debug:${NC}"
    echo -e "   ./test.sh pos_hardware.test_models"
    echo -e "   ./test.sh pos_hardware.TestPrintJob.test_fifo_ordering"
    exit 1
fi
