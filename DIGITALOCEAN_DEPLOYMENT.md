# DigitalOcean 24/7 Deployment

Yes, this bot can run 24/7 on a DigitalOcean Ubuntu droplet. Use a small droplet, keep only the 100 USDT trading balance exposed, and never paste API keys into chat or commit them to Git.

## Recommended Server Setup

- Ubuntu LTS droplet
- SSH key login only
- UFW firewall allowing only SSH
- Binance API key with futures trading enabled
- Withdrawals disabled
- IP whitelist enabled if your droplet IP is stable
- Binance Futures One-way Mode

## Upload The Project

Upload this project folder to the droplet, then SSH into the server and go to the project root.

Example target path:

```bash
/opt/ramki-ew-bot
```

## Install

From the project root on the droplet:

```bash
sudo bash deploy/install_ubuntu.sh
```

The installer creates:

- app directory: `/opt/ramki-ew-bot`
- service user: `ramkibot`
- virtual environment: `/opt/ramki-ew-bot/.venv`
- systemd service: `ramki-ew-bot`
- secret env file: `/etc/ramki-ew-bot.env`

## Add Binance Keys

Edit the server-only environment file:

```bash
sudo nano /etc/ramki-ew-bot.env
```

Put your keys there:

```bash
BINANCE_API_KEY=your_key_here
BINANCE_API_SECRET=your_secret_here
PYTHONUNBUFFERED=1
```

Lock permissions:

```bash
sudo chmod 600 /etc/ramki-ew-bot.env
```

## Review Live Config

The live config is:

```bash
/opt/ramki-ew-bot/bot_config.live_100usdt.json
```

Default live settings:

- `ETHUSDT` only
- 1h timeframe
- 100 USDT cap
- 0.5% planned risk per trade
- one active live signal at a time
- isolated margin
- 2x leverage

## Validate Without Trading

This checks the config and credentials but does not place orders:

```bash
sudo -u ramkibot /opt/ramki-ew-bot/.venv/bin/python -m trading_bot.bot --config /opt/ramki-ew-bot/bot_config.live_100usdt.json --validate-config
```

## Start 24/7 Service

```bash
sudo systemctl start ramki-ew-bot
sudo systemctl status ramki-ew-bot
```

Watch logs:

```bash
journalctl -u ramki-ew-bot -f
```

Stop the bot:

```bash
sudo systemctl stop ramki-ew-bot
```

Restart after changes:

```bash
sudo systemctl restart ramki-ew-bot
```

## Important Live Note

Keep the service running while any live order or position is active. Binance will hold the reduce-only stop and take-profit orders, but the bot handles sibling-order cancellation and breakeven stop movement after TP1.
