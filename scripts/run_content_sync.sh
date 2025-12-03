#!/bin/bash
# HubSpot Content Sync Script
# Syncs blog posts from HubSpot CMS to MariaDB contents table
#
# Usage:
#   ./scripts/run_content_sync.sh           # Incremental sync
#   ./scripts/run_content_sync.sh --full    # Full sync
#
# Cron example (run daily at 1 AM):
#   0 1 * * * /path/to/project/scripts/run_content_sync.sh >> /var/log/content-sync.log 2>&1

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

# Run the sync
echo "$(date '+%Y-%m-%d %H:%M:%S') - Starting content sync..."

if [ "$1" == "--full" ]; then
    python -m src.content_sync.main --full-sync
else
    python -m src.content_sync.main
fi

EXIT_CODE=$?

if [ $EXIT_CODE -eq 0 ]; then
    echo "$(date '+%Y-%m-%d %H:%M:%S') - Content sync completed successfully"
else
    echo "$(date '+%Y-%m-%d %H:%M:%S') - Content sync failed with exit code $EXIT_CODE"

    # Send Slack notification if configured
    if [ -n "$SLACK_WEBHOOK_URL" ]; then
        curl -s -X POST -H 'Content-type: application/json' \
            --data "{\"text\":\"Content Sync 실패: Exit code $EXIT_CODE\"}" \
            "$SLACK_WEBHOOK_URL"
    fi
fi

exit $EXIT_CODE
