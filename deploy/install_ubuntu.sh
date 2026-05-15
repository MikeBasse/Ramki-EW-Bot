#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/ramki-ew-bot}"
SERVICE_USER="${SERVICE_USER:-ramkibot}"
SERVICE_NAME="${SERVICE_NAME:-ramki-ew-bot}"

if [ ! -f "trading_bot/bot.py" ]; then
  echo "Run this script from the project root."
  exit 1
fi

sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip rsync

if ! id "$SERVICE_USER" >/dev/null 2>&1; then
  sudo useradd --system --create-home --home-dir "$APP_DIR" --shell /usr/sbin/nologin "$SERVICE_USER"
fi

sudo mkdir -p "$APP_DIR" "$APP_DIR/bot_state"
sudo rsync -a \
  --exclude ".git" \
  --exclude "__pycache__" \
  --exclude "bot_state" \
  --exclude "*.pyc" \
  ./ "$APP_DIR/"

sudo chown -R "$SERVICE_USER:$SERVICE_USER" "$APP_DIR"
sudo -u "$SERVICE_USER" python3 -m venv "$APP_DIR/.venv"
sudo -u "$SERVICE_USER" "$APP_DIR/.venv/bin/python" -m pip install --upgrade pip
sudo -u "$SERVICE_USER" "$APP_DIR/.venv/bin/python" -m pip install -r "$APP_DIR/requirements.txt"

if [ ! -f "$APP_DIR/bot_config.live_100usdt.json" ]; then
  sudo cp "$APP_DIR/bot_config.live_100usdt.example.json" "$APP_DIR/bot_config.live_100usdt.json"
  sudo chown "$SERVICE_USER:$SERVICE_USER" "$APP_DIR/bot_config.live_100usdt.json"
fi

sudo cp "$APP_DIR/deploy/systemd/ramki-ew-bot.service" "/etc/systemd/system/$SERVICE_NAME.service"

if [ ! -f "/etc/ramki-ew-bot.env" ]; then
  sudo cp "$APP_DIR/deploy/env/ramki-ew-bot.env.example" /etc/ramki-ew-bot.env
  sudo chmod 600 /etc/ramki-ew-bot.env
fi

sudo systemctl daemon-reload
sudo systemctl enable "$SERVICE_NAME"

echo "Install complete."
echo "Next: edit /etc/ramki-ew-bot.env with your Binance API key and secret."
echo "Then run: sudo -u $SERVICE_USER $APP_DIR/.venv/bin/python -m trading_bot.bot --config $APP_DIR/bot_config.live_100usdt.json --validate-config"
echo "Start service: sudo systemctl start $SERVICE_NAME"
