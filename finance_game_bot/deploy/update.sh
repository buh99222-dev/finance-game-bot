#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/home/ubuntu/finance-game-bot"
SERVICE_NAME="finance-game-bot"

cd "$APP_DIR"

git pull --ff-only
"$APP_DIR/.venv/bin/python" -m pip install -r finance_game_bot/requirements.txt
sudo systemctl restart "$SERVICE_NAME"
sudo systemctl status "$SERVICE_NAME" --no-pager
