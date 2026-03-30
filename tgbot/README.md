# CryptoTrack Bot

Telegram bot for real-time crypto prices and alerts. Built with Python + python-telegram-bot + CoinGecko API (free, no key required).

## Features

- `/price btc` — current price + 24h change
- `/top` — top 5 coins by market cap
- `/alert btc 70000` — price alert notification
- Inline keyboard for quick BTC/ETH/SOL/TON lookup

## Setup

```bash
pip install -r requirements.txt
BOT_TOKEN=your_token python bot.py
```

## Stack

- Python 3.11+
- python-telegram-bot 21.x (async)
- httpx for async HTTP
- CoinGecko public API
