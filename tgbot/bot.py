"""
CryptoTrack Bot — Telegram bot for crypto price tracking.
Portfolio demo by Denis (@Welders-don)

Commands:
  /start       — welcome + quick pick
  /price <coin> — current price + 24h change
  /top          — top 5 coins by market cap
  /alert <coin> <price> — set price alert (in-memory)
  /alerts       — list active alerts
  /help         — command list
"""

import os
import asyncio
import logging
from datetime import datetime

import httpx
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

TOKEN = os.environ["BOT_TOKEN"]
COINGECKO = "https://api.coingecko.com/api/v3"

# In-memory alerts: {chat_id: [{coin, target, direction}]}
alerts: dict[int, list[dict]] = {}

COIN_IDS = {
    "btc": "bitcoin",
    "eth": "ethereum",
    "sol": "solana",
    "bnb": "binancecoin",
    "ton": "the-open-network",
    "usdt": "tether",
}

QUICK_COINS = ["BTC", "ETH", "SOL", "TON"]


# ── helpers ──────────────────────────────────────────────────────────────────

async def fetch_price(coin_id: str) -> dict | None:
    """Returns price data dict or None on error."""
    url = f"{COINGECKO}/simple/price"
    params = {
        "ids": coin_id,
        "vs_currencies": "usd",
        "include_24hr_change": "true",
        "include_market_cap": "true",
    }
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(url, params=params)
            r.raise_for_status()
            return r.json().get(coin_id)
    except Exception as e:
        log.warning("fetch_price error: %s", e)
        return None


async def fetch_top5() -> list[dict] | None:
    url = f"{COINGECKO}/coins/markets"
    params = {
        "vs_currency": "usd",
        "order": "market_cap_desc",
        "per_page": 5,
        "page": 1,
        "price_change_percentage": "24h",
    }
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(url, params=params)
            r.raise_for_status()
            return r.json()
    except Exception as e:
        log.warning("fetch_top5 error: %s", e)
        return None


def format_price(data: dict, symbol: str) -> str:
    price = data.get("usd", 0)
    change = data.get("usd_24h_change", 0)
    arrow = "▲" if change >= 0 else "▼"
    sign = "+" if change >= 0 else ""
    mcap = data.get("usd_market_cap", 0)
    mcap_str = f"${mcap/1e9:.1f}B" if mcap > 1e9 else f"${mcap/1e6:.0f}M"

    return (
        f"<b>{symbol.upper()}</b>  <code>${price:,.2f}</code>\n"
        f"{arrow} 24h: <b>{sign}{change:.2f}%</b>\n"
        f"Market cap: {mcap_str}\n"
        f"<i>{datetime.utcnow().strftime('%H:%M UTC')}</i>"
    )


def quick_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(c, callback_data=f"price:{c.lower()}")
        for c in QUICK_COINS
    ]
    return InlineKeyboardMarkup([buttons])


# ── handlers ─────────────────────────────────────────────────────────────────

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = (
        "👾 <b>CryptoTrack</b>\n\n"
        "Real-time prices, 24h changes, and price alerts — right in Telegram.\n\n"
        "Pick a coin or use /help for all commands:"
    )
    await update.message.reply_text(text, parse_mode="HTML", reply_markup=quick_keyboard())


async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = (
        "<b>Commands</b>\n\n"
        "/price btc — price + 24h change\n"
        "/top — top 5 coins by market cap\n"
        "/alert btc 70000 — alert when BTC hits $70,000\n"
        "/alerts — your active alerts\n\n"
        "Supported tickers: BTC ETH SOL BNB TON USDT"
    )
    await update.message.reply_text(text, parse_mode="HTML")


async def cmd_price(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    args = ctx.args
    if not args:
        await update.message.reply_text(
            "Usage: /price btc\nSupported: BTC ETH SOL BNB TON USDT"
        )
        return

    symbol = args[0].lower()
    coin_id = COIN_IDS.get(symbol)
    if not coin_id:
        await update.message.reply_text(f"Unknown coin: <b>{symbol.upper()}</b>", parse_mode="HTML")
        return

    msg = await update.message.reply_text("Fetching…")
    data = await fetch_price(coin_id)
    if not data:
        await msg.edit_text("CoinGecko API error. Try again later.")
        return

    await msg.edit_text(format_price(data, symbol), parse_mode="HTML")


async def cmd_top(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    msg = await update.message.reply_text("Fetching top 5…")
    coins = await fetch_top5()
    if not coins:
        await msg.edit_text("API error. Try again.")
        return

    lines = ["<b>Top 5 by market cap</b>\n"]
    for i, c in enumerate(coins, 1):
        change = c.get("price_change_percentage_24h") or 0
        arrow = "▲" if change >= 0 else "▼"
        lines.append(
            f"{i}. <b>{c['symbol'].upper()}</b> — <code>${c['current_price']:,.2f}</code> "
            f"{arrow} {change:+.2f}%"
        )

    lines.append(f"\n<i>{datetime.utcnow().strftime('%H:%M UTC')}</i>")
    await msg.edit_text("\n".join(lines), parse_mode="HTML")


async def cmd_alert(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    args = ctx.args
    if len(args) < 2:
        await update.message.reply_text("Usage: /alert btc 70000")
        return

    symbol = args[0].lower()
    if symbol not in COIN_IDS:
        await update.message.reply_text(f"Unknown coin: {symbol.upper()}")
        return

    try:
        target = float(args[1].replace(",", ""))
    except ValueError:
        await update.message.reply_text("Invalid price. Example: /alert btc 70000")
        return

    # Check current price to determine direction
    data = await fetch_price(COIN_IDS[symbol])
    if not data:
        await update.message.reply_text("Couldn't fetch current price. Try again.")
        return

    current = data["usd"]
    direction = "above" if target > current else "below"

    chat_id = update.effective_chat.id
    if chat_id not in alerts:
        alerts[chat_id] = []

    alerts[chat_id].append({"coin": symbol, "target": target, "direction": direction})

    await update.message.reply_text(
        f"Alert set: notify me when <b>{symbol.upper()}</b> goes {direction} "
        f"<code>${target:,.0f}</code>\n"
        f"(current: ${current:,.2f})",
        parse_mode="HTML",
    )


async def cmd_alerts(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user_alerts = alerts.get(chat_id, [])
    if not user_alerts:
        await update.message.reply_text("No active alerts. Set one with /alert btc 70000")
        return

    lines = ["<b>Your alerts</b>\n"]
    for i, a in enumerate(user_alerts, 1):
        lines.append(f"{i}. {a['coin'].upper()} → ${a['target']:,.0f} ({a['direction']})")

    await update.message.reply_text("\n".join(lines), parse_mode="HTML")


async def callback_price(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    _, symbol = query.data.split(":")
    coin_id = COIN_IDS.get(symbol)
    if not coin_id:
        return

    data = await fetch_price(coin_id)
    if not data:
        await query.edit_message_text("API error. Try again.")
        return

    await query.edit_message_text(
        format_price(data, symbol),
        parse_mode="HTML",
        reply_markup=quick_keyboard(),
    )


# ── background alert checker ─────────────────────────────────────────────────

async def check_alerts(app: Application):
    """Runs every 60s, checks price alerts and notifies users."""
    while True:
        await asyncio.sleep(60)
        if not alerts:
            continue

        all_coins = set()
        for user_alerts in alerts.values():
            for a in user_alerts:
                all_coins.add(a["coin"])

        prices: dict[str, float] = {}
        for symbol in all_coins:
            data = await fetch_price(COIN_IDS[symbol])
            if data:
                prices[symbol] = data["usd"]

        triggered: dict[int, list[dict]] = {}
        remaining: dict[int, list[dict]] = {}

        for chat_id, user_alerts in alerts.items():
            keep = []
            fired = []
            for a in user_alerts:
                price = prices.get(a["coin"])
                if price is None:
                    keep.append(a)
                    continue
                hit = (a["direction"] == "above" and price >= a["target"]) or \
                      (a["direction"] == "below" and price <= a["target"])
                if hit:
                    fired.append({**a, "current": price})
                else:
                    keep.append(a)
            remaining[chat_id] = keep
            if fired:
                triggered[chat_id] = fired

        for chat_id, fired in triggered.items():
            for a in fired:
                text = (
                    f"🔔 <b>Alert triggered!</b>\n"
                    f"{a['coin'].upper()} is now <code>${a['current']:,.2f}</code> "
                    f"— {a['direction']} your target of ${a['target']:,.0f}"
                )
                try:
                    await app.bot.send_message(chat_id, text, parse_mode="HTML")
                except Exception as e:
                    log.warning("Alert send failed: %s", e)

        alerts.update(remaining)


# ── main ─────────────────────────────────────────────────────────────────────

def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("price", cmd_price))
    app.add_handler(CommandHandler("top", cmd_top))
    app.add_handler(CommandHandler("alert", cmd_alert))
    app.add_handler(CommandHandler("alerts", cmd_alerts))
    app.add_handler(CallbackQueryHandler(callback_price, pattern=r"^price:"))

    async def post_init(app: Application):
        asyncio.create_task(check_alerts(app))

    app.post_init = post_init

    log.info("Bot started")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
