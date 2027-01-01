#!/bin/sh
# Runs on Vercel. Fetches the public source at one commit and builds the page.
# Usage: sh build.sh <commit or branch>
set -eu
REPO=https://github.com/rishichaturvedi2024-dotcom/ask-your-kpis
mkdir -p source
curl -fsSL "$REPO/archive/$1.tar.gz" | tar -xz --strip-components=1 -C source
mv source/backend source/db .
(cd source/frontend && npm ci --no-audit --no-fund && npm run build)
mkdir -p frontend
mv source/frontend/dist frontend/dist
# Only what the demo needs goes online.
rm -rf source
rm backend/main.py backend/llm.py backend/database.py backend/settings.py
rm db/bootstrap.py db/seed.py db/settings.py
