from __future__ import annotations

from decimal import Decimal
from unittest import TestCase, main

from app.api import _money
from app.bot import _format_amount, _format_rate


class BotFormatTest(TestCase):
    def test_formats_rates_without_hiding_tiny_values(self) -> None:
        self.assertEqual(_format_rate(Decimal("77.0611")), "77.06")
        self.assertEqual(_format_rate(Decimal("0.1588")), "0.16")
        self.assertEqual(_format_rate(Decimal("0.0001")), "0.0001")
        self.assertEqual(_format_rate(Decimal("10.0000")), "10")

    def test_formats_conversion_amounts(self) -> None:
        self.assertEqual(_format_amount(Decimal("100")), "100")
        self.assertEqual(_format_amount(Decimal("100.5")), "100.50")
        self.assertEqual(_format_amount(Decimal("7706.111")), "7706.11")
        self.assertEqual(_format_amount(Decimal("0.0001")), "0.0001")
        self.assertEqual(_format_amount(Decimal("0.00001")), "0.00001")

    def test_formats_api_money_like_bot(self) -> None:
        self.assertEqual(_money(Decimal("77.0611")), "77.06")
        self.assertEqual(_money(Decimal("0.1588")), "0.16")
        self.assertEqual(_money(Decimal("0.0001")), "0.0001")
        self.assertEqual(_money(Decimal("0.00001")), "0.00001")


if __name__ == "__main__":
    main()
