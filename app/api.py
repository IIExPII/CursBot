from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from app.cbr import CbrRatesClient, CurrencyRate, RatesSnapshot, UnknownCurrencyError


class RatesApiServer:
    def __init__(self, host: str, port: int, rates_client: CbrRatesClient, api_keys: set[str]) -> None:
        self.host = host
        self.port = port
        self.rates_client = rates_client
        self.api_keys = api_keys
        self.httpd = ThreadingHTTPServer((host, port), self._handler_class())

    def serve_forever(self) -> None:
        self.httpd.serve_forever()

    def shutdown(self) -> None:
        self.httpd.shutdown()

    def _handler_class(self) -> type[BaseHTTPRequestHandler]:
        rates_client = self.rates_client
        api_keys = self.api_keys

        class Handler(BaseHTTPRequestHandler):
            server_version = "TGBotRatesAPI/1.0"

            def do_GET(self) -> None:
                parsed_url = urlparse(self.path)
                query = parse_qs(parsed_url.query)

                if parsed_url.path == "/health":
                    self._json(HTTPStatus.OK, {"ok": True})
                    return

                if parsed_url.path.startswith("/api/") and not self._authorized(query):
                    self._json(HTTPStatus.UNAUTHORIZED, {"error": "invalid_api_key"})
                    return

                try:
                    if parsed_url.path == "/api/v1/rates":
                        snapshot = rates_client.get_rates(force_refresh=_bool_query(query, "refresh"))
                        self._json(HTTPStatus.OK, _snapshot_payload(snapshot))
                        return

                    if parsed_url.path.startswith("/api/v1/rates/"):
                        code = parsed_url.path.removeprefix("/api/v1/rates/").strip("/").upper()
                        snapshot, rate = rates_client.get_rate(code)
                        self._json(HTTPStatus.OK, _single_rate_payload(snapshot, rate))
                        return

                    if parsed_url.path == "/api/v1/convert":
                        amount = _decimal_query(query, "amount")
                        source = _text_query(query, "from").upper()
                        target = _text_query(query, "to").upper()
                        snapshot, result = rates_client.convert(amount, source, target)
                        self._json(
                            HTTPStatus.OK,
                            {
                                "date": snapshot.date,
                                "source": snapshot.source,
                                "amount": str(amount),
                                "from": source,
                                "to": target,
                                "result": _money(result),
                            },
                        )
                        return

                    self._json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
                except MissingQueryParamError as exc:
                    self._json(HTTPStatus.BAD_REQUEST, {"error": "missing_query_param", "param": exc.param})
                except InvalidDecimalError as exc:
                    self._json(HTTPStatus.BAD_REQUEST, {"error": "invalid_decimal", "param": exc.param})
                except UnknownCurrencyError as exc:
                    self._json(HTTPStatus.NOT_FOUND, {"error": "unknown_currency", "code": exc.code})
                except Exception as exc:
                    self._json(HTTPStatus.BAD_GATEWAY, {"error": "rates_source_unavailable", "detail": str(exc)})

            def log_message(self, format: str, *args: Any) -> None:
                return

            def _authorized(self, query: dict[str, list[str]]) -> bool:
                if not api_keys:
                    return True
                key = self.headers.get("X-API-Key") or query.get("api_key", [""])[0]
                return key in api_keys

            def _json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
                body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                self.send_response(status.value)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        return Handler


class MissingQueryParamError(ValueError):
    def __init__(self, param: str) -> None:
        super().__init__(param)
        self.param = param


class InvalidDecimalError(ValueError):
    def __init__(self, param: str) -> None:
        super().__init__(param)
        self.param = param


def _snapshot_payload(snapshot: RatesSnapshot) -> dict[str, Any]:
    return {
        "date": snapshot.date,
        "source": snapshot.source,
        "fetched_at_unix": snapshot.fetched_at_unix,
        "base": "RUB",
        "rates": {code: _rate_payload(rate) for code, rate in sorted(snapshot.rates.items())},
    }


def _single_rate_payload(snapshot: RatesSnapshot, rate: CurrencyRate) -> dict[str, Any]:
    return {
        "date": snapshot.date,
        "source": snapshot.source,
        "rate": _rate_payload(rate),
    }


def _rate_payload(rate: CurrencyRate) -> dict[str, Any]:
    return {
        "code": rate.code,
        "name": rate.name,
        "nominal": rate.nominal,
        "value_rub": _money(rate.value_rub),
        "rub_per_unit": _money(rate.rub_per_unit),
    }


def _money(value: Decimal) -> str:
    if value == value.to_integral_value():
        return format(value.quantize(Decimal("1")), "f")
    if abs(value) < Decimal("0.01"):
        rounded = value.quantize(Decimal("0.0001"))
        if rounded != 0:
            return format(rounded, "f")
        return format(value.quantize(Decimal("0.00000001")).normalize(), "f")
    return format(value.quantize(Decimal("0.01")), "f")


def _text_query(query: dict[str, list[str]], name: str) -> str:
    values = query.get(name)
    if not values or values[0].strip() == "":
        raise MissingQueryParamError(name)
    return values[0].strip()


def _decimal_query(query: dict[str, list[str]], name: str) -> Decimal:
    raw_value = _text_query(query, name).replace(",", ".")
    try:
        return Decimal(raw_value)
    except InvalidOperation as exc:
        raise InvalidDecimalError(name) from exc


def _bool_query(query: dict[str, list[str]], name: str) -> bool:
    raw_value = query.get(name, ["false"])[0].lower()
    return raw_value in {"1", "true", "yes", "y"}
