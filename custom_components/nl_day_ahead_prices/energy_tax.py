"""Dutch household electricity energy tax (VAT included)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from .const import (
    CONF_ENERGY_TAX,
    CONF_ENERGY_TAX_AUTOMATIC,
    CONF_ENERGY_TAX_INCL_VAT,
    DEFAULT_ENERGY_TAX,
)
from .supplier_registry import market_date

# Staatscourant 2026, 41510, articles V and VIII: €0.08802 excl. VAT
# for both bands up to 10,000 kWh, effective 2027-01-01. With 21% VAT:
# €0.1065042, rounded to the existing four-decimal default convention.
# https://zoek.officielebekendmakingen.nl/stcrt-2026-41510.pdf#page=4
ENERGY_TAX_2027 = 0.1065
ENERGY_TAX_2027_FROM = date(2027, 1, 1)


def standard_energy_tax(when: date | datetime | None = None) -> float:
    """Resolve the bundled standard rate by Netherlands market date."""
    return ENERGY_TAX_2027 if market_date(when) >= ENERGY_TAX_2027_FROM else DEFAULT_ENERGY_TAX


def automatic_energy_tax(options: dict[str, Any]) -> bool:
    """Never infer that a stored numeric value was an untouched default."""
    if CONF_ENERGY_TAX_AUTOMATIC in options:
        return options[CONF_ENERGY_TAX_AUTOMATIC] is True
    return CONF_ENERGY_TAX not in options and CONF_ENERGY_TAX_INCL_VAT not in options


def energy_tax_override(options: dict[str, Any]) -> float | None:
    """Return None for date-aware standard rates, otherwise the fixed rate."""
    if automatic_energy_tax(options):
        return None
    return float(options.get(CONF_ENERGY_TAX, options.get(CONF_ENERGY_TAX_INCL_VAT, DEFAULT_ENERGY_TAX)))
