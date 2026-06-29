from __future__ import annotations

import json
import threading
import time
import urllib.request
from dataclasses import dataclass
from decimal import Decimal


RATES_LATEST_URL = "https://kurs-rublya.ru/api/v1/rates/latest/"


@dataclass(frozen=True)
class CurrencyRate:
    code: str
    name: str
    nominal: int
    value_rub: Decimal

    @property
    def rub_per_unit(self) -> Decimal:
        return self.value_rub / Decimal(self.nominal)


@dataclass(frozen=True)
class RatesSnapshot:
    date: str
    source: str
    fetched_at_unix: int
    rates: dict[str, CurrencyRate]


class CbrRatesClient:
    def __init__(self, cache_ttl_seconds: int = 300, source_url: str = RATES_LATEST_URL) -> None:
        self.cache_ttl_seconds = cache_ttl_seconds
        self.source_url = source_url
        self._lock = threading.RLock()
        self._snapshot: RatesSnapshot | None = None

    def get_rates(self, force_refresh: bool = False) -> RatesSnapshot:
        with self._lock:
            if not force_refresh and self._snapshot and not self._is_expired(self._snapshot):
                return self._snapshot

            snapshot = self._fetch_rates()
            self._snapshot = snapshot
            return snapshot

    def get_rate(self, code: str) -> tuple[RatesSnapshot, CurrencyRate]:
        snapshot = self.get_rates()
        normalized_code = code.upper()
        try:
            return snapshot, snapshot.rates[normalized_code]
        except KeyError as exc:
            raise UnknownCurrencyError(normalized_code) from exc

    def convert(self, amount: Decimal, source_code: str, target_code: str) -> tuple[RatesSnapshot, Decimal]:
        snapshot = self.get_rates()
        source = self._lookup(snapshot, source_code)
        target = self._lookup(snapshot, target_code)
        result = amount * source.rub_per_unit / target.rub_per_unit
        return snapshot, result

    def _is_expired(self, snapshot: RatesSnapshot) -> bool:
        return int(time.time()) - snapshot.fetched_at_unix >= self.cache_ttl_seconds

    def _fetch_rates(self) -> RatesSnapshot:
        request = urllib.request.Request(
            self.source_url,
            headers={"User-Agent": "TGBot-CBR-Rates/1.0"},
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = response.read()

        data = json.loads(payload.decode("utf-8"), parse_float=Decimal, parse_int=Decimal)
        currencies = data.get("currencies")
        if not isinstance(currencies, dict):
            raise ValueError("Rates API response has no currencies")

        rates: dict[str, CurrencyRate] = {
            "RUB": CurrencyRate(code="RUB", name="Российский рубль", nominal=1, value_rub=Decimal("1")),
        }

        for item in currencies.values():
            if not isinstance(item, dict):
                continue
            code = str(item.get("code", "")).upper()
            name = str(item.get("name", "")).strip()
            nominal = int(item.get("nominal", 1))
            rate_per_unit = Decimal(str(item.get("ratePerUnit")))
            if not code or not name:
                continue
            value = rate_per_unit * Decimal(nominal)
            rates[code] = CurrencyRate(code=code, name=name, nominal=nominal, value_rub=value)

        return RatesSnapshot(
            date=str(data.get("date", "")),
            source=self.source_url,
            fetched_at_unix=int(time.time()),
            rates=rates,
        )

    def _lookup(self, snapshot: RatesSnapshot, code: str) -> CurrencyRate:
        normalized_code = code.upper()
        try:
            return snapshot.rates[normalized_code]
        except KeyError as exc:
            raise UnknownCurrencyError(normalized_code) from exc


class UnknownCurrencyError(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(f"Unknown currency: {code}")
        self.code = code
