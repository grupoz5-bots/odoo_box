#!/bin/bash
# Test Coverage Analysis Script
# Run this from your project root to analyze test coverage

set -e

echo "🧪 Test Coverage Analysis"
echo "========================="

# Check if we're in a Node.js project
if [ ! -f "package.json" ]; then
  echo "❌ Error: package.json not found. Run this from your project root."
  exit 1
fi

# Determine test runner
if grep -q '"vitest"' package.json; then
  TEST_RUNNER="vitest"
  TEST_CMD="npm run test:coverage"
elif grep -q '"jest"' package.json; then
  TEST_RUNNER="jest"
  TEST_CMD="npm test -- --coverage --silent"
else
  echo "❌ Error: Jest or Vitest not found in package.json"
  exit 1
fi

echo "Using $TEST_RUNNER for coverage analysis..."
echo ""

# Run tests with coverage
if npm run test:coverage 2>/dev/null; then
  COVERAGE_DIR="coverage"
else
  # Fallback for Jest
  if npm test -- --coverage --silent 2>/dev/null; then
    COVERAGE_DIR="coverage"
  else
    echo "❌ Tests failed. Fix failing tests before analyzing coverage."
    exit 1
  fi
fi

# Display coverage summary
if [ -f "$COVERAGE_DIR/coverage-summary.json" ]; then
  echo "📊 Coverage Summary:"
  echo "-------------------"
  
  # Parse JSON (requires jq)
  if command -v jq &> /dev/null; then
    cat "$COVERAGE_DIR/coverage-summary.json" | jq '.total | "Statements: \(.statements.pct)%\nBranches: \(.branches.pct)%\nFunctions: \(.functions.pct)%\nLines: \(.lines.pct)%"' | tr -d '"'
  else
    echo "Install jq for detailed parsing: sudo apt-get install jq"
    echo "Or check: coverage/coverage-summary.json"
  fi
fi

if [ -d "$COVERAGE_DIR/lcov-report" ]; then
  echo ""
  echo "✅ Coverage report generated!"
  echo "View HTML report: open $COVERAGE_DIR/lcov-report/index.html"
fi

# Identify uncovered files
echo ""
echo "📁 Coverage by File (from lcov.info):"
echo "------------------------------------"
if [ -f "$COVERAGE_DIR/lcov.info" ] && command -v grep &> /dev/null; then
  grep "^SF:" "$COVERAGE_DIR/lcov.info" | head -20
fi
