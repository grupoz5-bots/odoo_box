#!/bin/bash
# Test Runner Utility
# Helps run tests with various options and formats

set -e

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

usage() {
  cat << EOF
Test Runner Utility

Usage: ./run-tests.sh [options]

Options:
  --watch, -w          Run tests in watch mode
  --coverage, -c       Generate coverage report
  --debug, -d          Run tests in debug mode
  --match <pattern>    Run tests matching pattern
  --ci                 Run in CI mode (no watch)
  --help, -h          Show this help message

Examples:
  ./run-tests.sh                    # Run all tests
  ./run-tests.sh --watch            # Run in watch mode
  ./run-tests.sh --match "User"     # Run tests with "User" in name
  ./run-tests.sh --coverage         # Generate coverage report

EOF
  exit 0
}

# Parse arguments
WATCH_MODE=false
COVERAGE=false
DEBUG=false
PATTERN=""
CI_MODE=false

while [[ $# -gt 0 ]]; do
  case $1 in
    --watch|-w)
      WATCH_MODE=true
      shift
      ;;
    --coverage|-c)
      COVERAGE=true
      shift
      ;;
    --debug|-d)
      DEBUG=true
      shift
      ;;
    --match)
      PATTERN="$2"
      shift 2
      ;;
    --ci)
      CI_MODE=true
      shift
      ;;
    --help|-h)
      usage
      ;;
    *)
      echo "Unknown option: $1"
      usage
      ;;
  esac
done

# Detect test runner
if grep -q '"vitest"' package.json; then
  TEST_RUNNER="vitest"
  echo -e "${BLUE}ℹ Using Vitest${NC}"
elif grep -q '"jest"' package.json; then
  TEST_RUNNER="jest"
  echo -e "${BLUE}ℹ Using Jest${NC}"
else
  echo -e "${RED}✗ No test runner found in package.json${NC}"
  exit 1
fi

# Build command
CMD=""

if [ "$TEST_RUNNER" = "vitest" ]; then
  CMD="npx vitest"
  [ "$WATCH_MODE" = false ] && [ "$CI_MODE" = true ] && CMD="$CMD run"
  [ "$COVERAGE" = true ] && CMD="$CMD --coverage"
else
  CMD="npm test --"
  [ "$WATCH_MODE" = true ] && CMD="$CMD --watch"
  [ "$COVERAGE" = true ] && CMD="$CMD --coverage"
fi

[ -n "$PATTERN" ] && CMD="$CMD --testNamePattern=\"$PATTERN\""

# Run with appropriate flags
if [ "$DEBUG" = true ]; then
  echo -e "${YELLOW}🐛 Running in debug mode...${NC}"
  echo -e "${BLUE}Debugger available at: chrome://inspect${NC}"
  node --inspect-brk node_modules/.bin/jest --runInBand $CMD
elif [ "$CI_MODE" = true ]; then
  echo -e "${BLUE}🔄 Running in CI mode...${NC}"
  eval "$CMD"
else
  echo -e "${BLUE}▶ Running tests...${NC}"
  eval "$CMD"
fi
