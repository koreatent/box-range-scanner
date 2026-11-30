#!/bin/bash
# $1 port, $2 app file
cd "$(dirname "$0")"
APP_FILE="$2" exec python3 -m streamlit run harness_app.py --server.headless true --server.port "$1" --browser.gatherUsageStats false --server.fileWatcherType none
