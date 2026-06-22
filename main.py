"""
main.py
=======
Entry point for Render (free tier).

IMPORTANT: The event loop must be created before importing Pyrogram,
because pyrogram/sync.py calls asyncio.get_event_loop() at import time.
This broke on Python 3.10+ when no loop exists yet.  runtime.txt pins
us to Python 3.11, and we also pre-create the loop here as a belt-and-
suspenders guard.

Runs two things in the same asyncio event loop:
  1. aiohttp HTTP server on $PORT — Render requires a listening port.
     /health is the health-check endpoint (set in render.yaml).
  2. Pyrogram bot using long-polling (app.start / idle / app.stop).

Keep-alive: Render free tier sleeps after 15 min of no HTTP traffic.
Point UptimeRobot (free) at https://<service>.onrender.com/health
every 10 min to stay awake.
"""

from __future__ import annotations

import asyncio
import logging
import os

# ── MUST happen before any pyrogram import ──────────────────────────────────
_loop = asyncio.new_event_loop()
asyncio.set_event_loop(_loop)
# ────────────────────────────────────────────────────────────────────────────

from aiohttp import web                     # noqa: E402
from pyrogram.idle import idle              # noqa: E402  (loop is set above)
from bot import app, API_ID, API_HASH, BOT_TOKEN, log  # noqa: E402

PORT = int(os.environ.get("PORT", "8080"))


async def health(_request: web.Request) -> web.Response:
    return web.json_response({"status": "ok"})


async def index(_request: web.Request) -> web.Response:
    return web.Response(text="Bot is running.")


def build_web_app() -> web.Application:
    wa = web.Application()
    wa.router.add_get("/", index)
    wa.router.add_get("/health", health)
    return wa


async def main() -> None:
    if not (API_ID and API_HASH and BOT_TOKEN):
        raise SystemExit(
            "Missing env vars. Set API_ID, API_HASH, and BOT_TOKEN.\n"
            "  API_ID / API_HASH  — https://my.telegram.org\n"
            "  BOT_TOKEN          — @BotFather"
        )

    wa = build_web_app()
    runner = web.AppRunner(wa)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    log.info("Health-check server listening on port %d", PORT)

    log.info("Starting Pyrogram bot...")
    await app.start()
    log.info("Bot is online.")

    try:
        await idle()
    finally:
        await app.stop()
        await runner.cleanup()
        log.info("Shutdown complete.")


if __name__ == "__main__":
    logging.basicConfig(
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        level=logging.INFO,
    )
    try:
        _loop.run_until_complete(main())
    except KeyboardInterrupt:
        pass
    finally:
        _loop.close()
