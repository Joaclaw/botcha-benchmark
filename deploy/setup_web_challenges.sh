#!/usr/bin/env bash
# Deploy web challenge content to here.now and update config.yaml
#
# Usage: bash deploy/setup_web_challenges.sh
#
# This script:
# 1. Publishes challenges/web-content/ to here.now
# 2. Updates config.yaml with the deployed base URL

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
WEB_CONTENT_DIR="$PROJECT_ROOT/challenges/web-content"
CONFIG_FILE="$PROJECT_ROOT/config.yaml"

echo "=== BOTCHA Web Challenge Deployment ==="
echo "Publishing: $WEB_CONTENT_DIR"
echo ""

# Check that web content directory exists
if [ ! -d "$WEB_CONTENT_DIR" ]; then
    echo "Error: $WEB_CONTENT_DIR not found"
    exit 1
fi

# Deploy using here.now (via Claude Code skill)
echo "Deploying to here.now..."
echo ""
echo "To deploy, run the following in Claude Code:"
echo ""
echo "  /here-now challenges/web-content/"
echo ""
echo "After deployment, update config.yaml with the base URL:"
echo ""
echo "  web_challenges:"
echo "    base_url: \"https://<your-slug>.here.now\""
echo ""
echo "Or pass the URL as an argument to this script:"
echo "  bash deploy/setup_web_challenges.sh https://<your-slug>.here.now"
echo ""

# If a URL was provided as argument, update config.yaml
if [ -n "${1:-}" ]; then
    BASE_URL="$1"
    echo "Updating config.yaml with base_url: $BASE_URL"

    # Use sed to update the base_url line
    if [[ "$OSTYPE" == "darwin"* ]]; then
        sed -i '' "s|base_url: \".*\"|base_url: \"$BASE_URL\"|" "$CONFIG_FILE"
    else
        sed -i "s|base_url: \".*\"|base_url: \"$BASE_URL\"|" "$CONFIG_FILE"
    fi

    echo "Done. config.yaml updated."
fi
