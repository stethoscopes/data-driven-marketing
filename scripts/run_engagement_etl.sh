#!/bin/bash
# HubSpot Engagement ETL Script
# Syncs engagement events from HubSpot to MariaDB engagement_events table
#
# Usage:
#   ./scripts/run_engagement_etl.sh           # Incremental sync
#   ./scripts/run_engagement_etl.sh --full    # Full sync
#
# Cron example (run daily at 2 AM, after content sync):
#   0 2 * * * /path/to/project/scripts/run_engagement_etl.sh >> /var/log/engagement-etl.log 2>&1

set -e

# Change to project root directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

# Load environment variables
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
fi

# Activate virtual environment if exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Run the ETL
echo "$(date '+%Y-%m-%d %H:%M:%S') - Starting engagement ETL..."

if [ "$1" == "--full" ]; then
    python -m src.engagement_etl.main --full-sync
else
    python -m src.engagement_etl.main
fi

EXIT_CODE=$?

if [ $EXIT_CODE -eq 0 ]; then
    echo "$(date '+%Y-%m-%d %H:%M:%S') - Engagement ETL completed successfully"
else
    echo "$(date '+%Y-%m-%d %H:%M:%S') - Engagement ETL failed with exit code $EXIT_CODE"

    # Send Slack notification if configured
    if [ -n "$SLACK_WEBHOOK_URL" ]; then
        curl -s -X POST -H 'Content-type: application/json' \
            --data "{\"text\":\"Engagement ETL 실패: Exit code $EXIT_CODE\"}" \
            "$SLACK_WEBHOOK_URL"
    fi
fi

exit $EXIT_CODE
