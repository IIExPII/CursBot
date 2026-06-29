from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from app.cbr import CbrRatesClient, UnknownCurrencyError


POPULAR_CODES = ("USD", "EUR", "CNY", "KZT", "GBP", "CHF", "JPY", "BYN", "TRY")
MAIN_KEYBOARD = {
    "keyboard": [
        [{"text": "Популярные курсы"}, {"text": "Все курсы"}],
        [{"text": "USD"}, {"text": "EUR"}, {"text": "CNY"}],
        [{"text": "Конвертация"}, {"text": "API"}],
    ],
    "resize_keyboard": True,
    "is_persistent": True,
}


class TelegramBot:
    def __init__(self, token: str, rates_client: CbrRatesClient, poll_timeout_seconds: int = 30) -> None:
        self.token = token
        self.rates_client = rates_client
        self.poll_timeout_seconds = poll_timeout_seconds
        self.api_base = f"https://api.telegram.org/bot{token}"
        self._offset = 0
        self._stopped = False

    def run_forever(self) -> None:
        while not self._stopped:
            try:
                for update in self._get_updates():
                    self._offset = max(self._offset, update.get("update_id", 0) + 1)
                    self._handle_update(update)
            except Exception as exc:
                print(f"Telegram polling error: {exc}", flush=True)
                time.sleep(3)

    def stop(self) -> None:
        self._stopped = True

    def _get_updates(self) -> list[dict[str, Any]]:
        params = urllib.parse.urlencode(
            {
                "timeout": self.poll_timeout_seconds,
                "offset": self._offset,
                "allowed_updates": json.dumps(["message"]),
            }
        )
        payload = self._request_json("getUpdates", params.encode("utf-8"))
        if not payload.get("ok"):
            raise RuntimeError(payload)
        return payload.get("result", [])

    def _handle_update(self, update: dict[str, Any]) -> None:
        message = update.get("message") or {}
        chat = message.get("chat") or {}
        chat_id = chat.get("id")
        text = (message.get("text") or "").strip()

        if chat_id is None or not text:
            return

        reply = self._reply_for(text)
        self._send_message(chat_id, reply)

    def _reply_for(self, text: str) -> str:
        normalized_text = text.strip()
        lowered_text = normalized_text.lower()

        if lowered_text == "популярные курсы":
            return self._popular_rates()

        if lowered_text == "все курсы":
            return self._all_rates()

        if lowered_text == "конвертация":
            return "Формат конвертации: /convert 100 USD RUB"

        if lowered_text == "api":
            return (
                "API доступен по HTTP:\n"
                "GET /api/v1/rates\n"
                "GET /api/v1/rates/USD\n"
                "GET /api/v1/convert?amount=100&from=USD&to=RUB\n\n"
                "Ключ клиента передается в заголовке X-API-Key."
            )

        if normalized_text.upper() in POPULAR_CODES:
            return self._single_rate(normalized_text)

        command, *args = normalized_text.split()
        command = command.lower().split("@", 1)[0]

        if command in {"/start", "/help"}:
            return (
                "Курсы валют по официальному XML-сервису Банка России.\n\n"
                "Команды:\n"
                "/rates - популярные валюты\n"
                "/all - все валюты\n"
                "/rate USD - курс валюты\n"
                "/convert 100 USD RUB - конвертация\n"
                "/api - доступ для клиентов API"
            )

        if command == "/rates":
            return self._popular_rates()

        if command == "/all":
            return self._all_rates()

        if command == "/rate":
            if not args:
                return "Укажите код валюты: /rate USD"
            return self._single_rate(args[0])

        if command == "/convert":
            return self._convert(args)

        if command == "/api":
            return (
                "API доступен по HTTP:\n"
                "GET /api/v1/rates\n"
                "GET /api/v1/rates/USD\n"
                "GET /api/v1/convert?amount=100&from=USD&to=RUB\n\n"
                "Ключ клиента передается в заголовке X-API-Key."
            )

        return "Не понял команду. Используйте /help."

    def _popular_rates(self) -> str:
        snapshot = self.rates_client.get_rates()
        lines = [_rates_title("Популярные курсы ЦБ РФ", snapshot.date)]
        for code in POPULAR_CODES:
            rate = snapshot.rates.get(code)
            if rate:
                lines.append(f"{rate.code}: {_format_rate(rate.rub_per_unit)} RUB")
        return "\n".join(lines)

    def _all_rates(self) -> str:
        snapshot = self.rates_client.get_rates()
        lines = [_rates_title("Все курсы ЦБ РФ", snapshot.date)]
        for code, rate in sorted(snapshot.rates.items()):
            if code == "RUB":
                continue
            lines.append(f"{code}: {_format_rate(rate.rub_per_unit)} RUB")
        return "\n".join(lines)

    def _single_rate(self, code: str) -> str:
        try:
            snapshot, rate = self.rates_client.get_rate(code)
        except UnknownCurrencyError:
            return f"Валюта {code.upper()} не найдена."
        return f"{rate.name} ({rate.code}), {_rate_date_text(snapshot.date)}: {_format_rate(rate.rub_per_unit)} RUB"

    def _convert(self, args: list[str]) -> str:
        if len(args) != 3:
            return "Формат: /convert 100 USD RUB"
        amount_raw, source, target = args
        try:
            amount = Decimal(amount_raw.replace(",", "."))
            snapshot, result = self.rates_client.convert(amount, source, target)
        except InvalidOperation:
            return "Сумма должна быть числом. Пример: /convert 100 USD RUB"
        except UnknownCurrencyError as exc:
            return f"Валюта {exc.code} не найдена."
        return f"{_format_amount(amount, source)} {source.upper()} = {_format_amount(result, target)} {target.upper()} по курсу ЦБ РФ, {_rate_date_text(snapshot.date)}"

    def _send_message(self, chat_id: int, text: str) -> None:
        body = urllib.parse.urlencode(
            {
                "chat_id": chat_id,
                "text": text,
                "reply_markup": json.dumps(MAIN_KEYBOARD, ensure_ascii=False),
            }
        ).encode("utf-8")
        self._request_json("sendMessage", body)

    def _request_json(self, method: str, body: bytes) -> dict[str, Any]:
        request = urllib.request.Request(
            f"{self.api_base}/{method}",
            data=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        with urllib.request.urlopen(request, timeout=self.poll_timeout_seconds + 10) as response:
            return json.loads(response.read().decode("utf-8"))


def _format_rate(value: Decimal) -> str:
    if value == value.to_integral_value():
        return format(value.quantize(Decimal("1")), "f")
    if abs(value) < Decimal("0.01"):
        return _format_tiny_decimal(value)
    return format(value.quantize(Decimal("0.01")), "f")


def _format_amount(value: Decimal, _currency_code: str | None = None) -> str:
    if value == value.to_integral_value():
        return format(value.quantize(Decimal("1")), "f")
    if abs(value) < Decimal("0.01"):
        return _format_tiny_decimal(value)
    return format(value.quantize(Decimal("0.01")), "f")


def _format_tiny_decimal(value: Decimal) -> str:
    rounded = value.quantize(Decimal("0.0001"))
    if rounded != 0:
        return format(rounded, "f")
    return format(value.quantize(Decimal("0.00000001")).normalize(), "f")


def _today_text() -> str:
    return date.today().strftime("%d.%m.%Y")


def _rates_title(title: str, published_date: str) -> str:
    today = _today_text()
    if published_date and published_date != today:
        return f"{title} на {today} (последняя публикация ЦБ: {published_date}):"
    return f"{title} на {today}:"


def _rate_date_text(published_date: str) -> str:
    today = _today_text()
    if published_date and published_date != today:
        return f"актуально на {today}, последняя публикация ЦБ: {published_date}"
    return f"на {today}"
