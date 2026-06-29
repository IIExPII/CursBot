from __future__ import annotations

from decimal import Decimal
from unittest import TestCase, main
from unittest.mock import patch

from app.cbr import CbrRatesClient


SAMPLE_JSON = b"""{
    "apiVersion": "1.0.0",
    "date": "29.06.2026",
    "dateIso": "2026-06-29",
    "source": "cbr",
    "sourceUrl": "https://www.cbr.ru/hd_base/valuta/",
    "currencies": {
        "USD": {
            "code": "USD",
            "name": "Dollar",
            "nominal": 1,
            "ratePerUnit": 80.0
        },
        "EUR": {
            "code": "EUR",
            "name": "Euro",
            "nominal": 1,
            "ratePerUnit": 100.0
        },
        "KZT": {
            "code": "KZT",
            "name": "Tenge",
            "nominal": 100,
            "ratePerUnit": 0.16
        }
    }
}"""


class FakeResponse:
    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read(self) -> bytes:
        return SAMPLE_JSON


class CbrRatesClientTest(TestCase):
    @patch("urllib.request.urlopen", return_value=FakeResponse())
    def test_parses_rates_and_converts(self, _urlopen: object) -> None:
        client = CbrRatesClient(cache_ttl_seconds=300)
        snapshot = client.get_rates()

        self.assertEqual(snapshot.date, "29.06.2026")
        self.assertEqual(snapshot.rates["USD"].rub_per_unit, Decimal("80.0000"))
        self.assertEqual(snapshot.rates["RUB"].rub_per_unit, Decimal("1"))

        _, result = client.convert(Decimal("2"), "USD", "EUR")
        self.assertEqual(result, Decimal("1.6000"))


if __name__ == "__main__":
    main()
