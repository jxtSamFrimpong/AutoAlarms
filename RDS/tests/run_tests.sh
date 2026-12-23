#!/bin/bash
# Test runner script for RDS Auto-Alarms LocalStack integration tests

set -e

echo "🚀 Starting RDS Auto-Alarms Integration Tests"
echo "=============================================="

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if LocalStack is running
check_localstack() {
    echo -e "${YELLOW}📡 Checking LocalStack...${NC}"

    if ! curl -s http://localhost:4566/_localstack/health > /dev/null 2>&1; then
        echo -e "${RED}❌ LocalStack is not running${NC}"
        echo "Starting LocalStack..."
        docker-compose up -d

        # Wait for LocalStack to be ready
        echo "Waiting for LocalStack to be ready..."
        sleep 10

        for i in {1..30}; do
            if curl -s http://localhost:4566/_localstack/health > /dev/null 2>&1; then
                echo -e "${GREEN}✅ LocalStack is ready${NC}"
                return 0
            fi
            echo -n "."
            sleep 1
        done

        echo -e "${RED}❌ LocalStack failed to start${NC}"
        exit 1
    else
        echo -e "${GREEN}✅ LocalStack is running${NC}"
    fi
}

# Check Python dependencies
check_dependencies() {
    echo -e "${YELLOW}📦 Checking Python dependencies...${NC}"

    if ! python3 -c "import pytest" 2>/dev/null; then
        echo "Installing pytest..."
        pip3 install pytest boto3
    fi

    echo -e "${GREEN}✅ Dependencies OK${NC}"
}

# Clean up any existing resources
cleanup_resources() {
    echo -e "${YELLOW}🧹 Cleaning up old test resources...${NC}"

    export AWS_ACCESS_KEY_ID=test
    export AWS_SECRET_ACCESS_KEY=test
    export AWS_DEFAULT_REGION=us-east-1

    # Delete old Lambda functions
    for func in rds-autoalarms-creation rds-autoalarms-deletion rds-autoalarms-refresh; do
        aws lambda delete-function --function-name $func \
            --endpoint-url http://localhost:4566 2>/dev/null || true
    done

    echo -e "${GREEN}✅ Cleanup complete${NC}"
}

# Run tests
run_tests() {
    echo -e "${YELLOW}🧪 Running integration tests...${NC}"

    export LOCALSTACK_ENDPOINT=http://localhost:4566
    export AWS_ACCESS_KEY_ID=test
    export AWS_SECRET_ACCESS_KEY=test
    export AWS_DEFAULT_REGION=us-east-1

    cd "$(dirname "$0")"

    if python3 -m pytest test_integration.py -v -s --tb=short; then
        echo -e "${GREEN}✅ All tests passed!${NC}"
        return 0
    else
        echo -e "${RED}❌ Some tests failed${NC}"
        return 1
    fi
}

# Display LocalStack logs on failure
show_logs_on_failure() {
    if [ $1 -ne 0 ]; then
        echo -e "${RED}📋 LocalStack Logs:${NC}"
        docker-compose logs --tail=50
    fi
}

# Main execution
main() {
    cd "$(dirname "$0")/.."

    check_localstack
    check_dependencies
    cleanup_resources

    if run_tests; then
        echo ""
        echo -e "${GREEN}╔════════════════════════════════════╗${NC}"
        echo -e "${GREEN}║   ✅ ALL TESTS PASSED! ✅         ║${NC}"
        echo -e "${GREEN}╚════════════════════════════════════╝${NC}"
        exit 0
    else
        show_logs_on_failure 1
        echo ""
        echo -e "${RED}╔════════════════════════════════════╗${NC}"
        echo -e "${RED}║   ❌ TESTS FAILED! ❌             ║${NC}"
        echo -e "${RED}╚════════════════════════════════════╝${NC}"
        exit 1
    fi
}

# Handle script arguments
case "${1:-}" in
    "cleanup")
        check_localstack
        cleanup_resources
        echo -e "${GREEN}✅ Cleanup complete${NC}"
        ;;
    "logs")
        docker-compose logs -f
        ;;
    "stop")
        echo "Stopping LocalStack..."
        docker-compose down
        echo -e "${GREEN}✅ LocalStack stopped${NC}"
        ;;
    "restart")
        echo "Restarting LocalStack..."
        docker-compose restart
        sleep 5
        echo -e "${GREEN}✅ LocalStack restarted${NC}"
        ;;
    *)
        main
        ;;
esac
