from __future__ import annotations

import signal
import threading

from app.api import RatesApiServer
from app.bot import TelegramBot
from app.cbr import CbrRatesClient
from app.config import load_settings


def main() -> None:
    settings = load_settings()
    rates_client = CbrRatesClient(cache_ttl_seconds=settings.cbr_cache_ttl_seconds)
    api_server = RatesApiServer(settings.api_host, settings.api_port, rates_client, settings.api_keys)

    bot: TelegramBot | None = None
    bot_thread: threading.Thread | None = None

    if settings.telegram_bot_token:
        bot = TelegramBot(settings.telegram_bot_token, rates_client, settings.telegram_poll_timeout_seconds)
        bot_thread = threading.Thread(target=bot.run_forever, name="telegram-bot", daemon=True)
        bot_thread.start()
        print("Telegram bot started", flush=True)
    else:
        print("TELEGRAM_BOT_TOKEN is not set; API started without Telegram bot", flush=True)

    def shutdown(_signum: int, _frame: object) -> None:
        if bot:
            bot.stop()
        api_server.shutdown()

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    print(f"Rates API listening on http://{settings.api_host}:{settings.api_port}", flush=True)
    api_server.serve_forever()

    if bot_thread:
        bot_thread.join(timeout=5)


if __name__ == "__main__":
    main()
