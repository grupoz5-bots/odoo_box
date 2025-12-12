#!/bin/bash
# Test Flakiness Analyzer
# Identifies flaky tests by running them multiple times

set -e

RUNS=5
PATTERN=""

usage() {
  cat << EOF
Test Flakiness Analyzer

Usage: ./analyze-flakiness.sh [options]

Options:
  --runs <number>      Number of times to run tests (default: 5)
  --match <pattern>    Run tests matching pattern
  --help              Show this help message

Examples:
  ./analyze-flakiness.sh --runs 10              # Run all tests 10 times
  ./analyze-flakiness.sh --match "async" --runs 5  # Run async tests 5 times

EOF
  exit 0
}

while [[ $# -gt 0 ]]; do
  case $1 in
    --runs)
      RUNS="$2"
      shift 2
      ;;
    --match)
      PATTERN="$2"
      shift 2
      ;;
    --help)
      usage
      ;;
    *)
      echo "Unknown option: $1"
      usage
      ;;
  esac
done

echo "🔍 Test Flakiness Analysis"
echo "=========================="
echo "Running tests $RUNS times to detect flakiness..."
echo ""

PASSED=0
FAILED=0

for i in $(seq 1 $RUNS); do
  echo -ne "Run $i/$RUNS... "
  if npm test -- --testNamePattern="$PATTERN" --silent 2>/dev/null; then
    echo "✅"
    ((PASSED++))
  else
    echo "❌"
    ((FAILED++))
  fi
done

echo ""
echo "📊 Results:"
echo "----------"
echo "Passed: $PASSED/$RUNS"
echo "Failed: $FAILED/$RUNS"

if [ $FAILED -eq 0 ]; then
  echo "✅ Tests are stable (not flaky)"
elif [ $FAILED -lt $((RUNS / 2)) ]; then
  echo "⚠️  Some flakiness detected"
else
  echo "❌ Tests are very flaky"
fi
