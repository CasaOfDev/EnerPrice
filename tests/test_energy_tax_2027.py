"""The Dutch statutory rate changes by delivery interval, not refresh time."""

import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.nl_day_ahead_prices.energy_tax import (
    automatic_energy_tax,
    energy_tax_override,
    standard_energy_tax,
)
from tests.test_external_price_feed import make_feed
from tests.test_registry_ux import _load_config_flow_for_test, _smart_setup_flow
from tests.test_sensor_attributes import sensor_module as sensor_module

BEFORE = datetime(2026, 12, 31, 22, 59, tzinfo=timezone.utc)
AFTER = datetime(2026, 12, 31, 23, 0, tzinfo=timezone.utc)


def test_statutory_rate_uses_netherlands_midnight_in_utc():
    assert standard_energy_tax(BEFORE) == .1108
    assert standard_energy_tax(AFTER) == .1065


@pytest.mark.parametrize(
    "options,expected",
    [
        ({}, None),
        ({"energy_tax": .1108}, .1108),
        ({"energy_tax_incl_vat": .1108}, .1108),
        ({"energy_tax": .15, "energy_tax_incl_vat": .11}, .15),
        ({"energy_tax": 0}, 0),
        ({"energy_tax": .12, "energy_tax_automatic": False}, .12),
        ({"energy_tax": .12, "energy_tax_automatic": True}, None),
    ],
)
def test_stored_values_remain_fixed_without_explicit_opt_in(options, expected):
    assert energy_tax_override(options) == expected
    assert automatic_energy_tax(options) == (expected is None)


@pytest.mark.parametrize("minutes", [15, 60])
@pytest.mark.parametrize("stored", [{}, {"energy_tax": .1108}, {"energy_tax_incl_vat": .1108},
                                   {"energy_tax": 0}, {"energy_tax_automatic": True, "energy_tax": .1108}])
def test_external_feed_and_cache_span_year_boundary(sensor_module, monkeypatch, minutes, stored):
    feed, ordinary = make_feed(sensor_module, monkeypatch, day="2026-12-31", minutes=minutes)
    feed.entry.options.pop("energy_tax")
    feed.entry.options.update(stored)
    expected_tax = energy_tax_override(stored)
    old_tax, new_tax = (.1108, .1065) if expected_tax is None else (expected_tax, expected_tax)
    cache = {}

    def cached(key, factory):
        if key not in cache:
            cache[key] = factory()
        return cache[key]

    feed.coordinator.cached_analysis = cached
    monkeypatch.setattr(sensor_module.dt_util, "now", lambda: BEFORE)
    attrs = feed.extra_state_attributes
    assert attrs["prices_today"] == ordinary.extra_state_attributes["all_in_prices_today"]
    assert attrs["prices_today"][-1]["price"] == pytest.approx((.1 + .02) * 1.21 + old_tax)
    assert attrs["prices_tomorrow"][0]["price"] == pytest.approx((.2 + .02) * 1.21 + new_tax)
    assert feed.native_value == pytest.approx((.1 + .02) * 1.21 + old_tax)
    assert sensor_module._energy_tax(feed.entry) == old_tax
    # Same cache and raw array, after local midnight and before market refresh.
    monkeypatch.setattr(sensor_module.dt_util, "now", lambda: AFTER)
    assert feed.extra_state_attributes["prices_today"] == attrs["prices_tomorrow"]
    assert feed.native_value == pytest.approx((.2 + .02) * 1.21 + new_tax)
    assert sensor_module._energy_tax(feed.entry) == new_tax
    # Coordinator invalidation and tomorrow promotion must give the same price.
    cache.clear()
    result = feed.coordinator.data.result
    result.prices_today, result.prices_tomorrow = result.prices_tomorrow, []
    assert feed.native_value == pytest.approx((.2 + .02) * 1.21 + new_tax)
    assert feed.extra_state_attributes["prices_today"] == attrs["prices_tomorrow"]


async def test_options_defaults_distinguish_legacy_from_automatic(monkeypatch):
    module = _load_config_flow_for_test(monkeypatch)
    flow = _smart_setup_flow(module)
    flow._async_supplier_profiles = AsyncMock(return_value={})
    monkeypatch.setattr(module, "standard_energy_tax", lambda: .1065)
    for options, automatic, rate in (
        ({}, True, .1065),
        ({"energy_tax": .1108}, False, .1108),
        ({"energy_tax_incl_vat": .1108}, False, .1108),
        ({"energy_tax_automatic": True, "energy_tax": .1108}, True, .1108),
    ):
        schema = await flow._async_base_options_schema(options)
        fields = {marker.key: marker.default for marker in schema}
        assert fields["energy_tax_automatic"] is automatic
        assert fields["energy_tax"] == rate
    be = await flow._async_base_options_schema({"country": "BE"})
    assert not {"energy_tax", "energy_tax_automatic"} & {marker.key for marker in be}


def test_belgian_market_ignores_automatic_tax(sensor_module, monkeypatch):
    feed, ordinary = make_feed(sensor_module, monkeypatch, day="2026-12-31")
    feed.entry.options.update(country="BE", energy_tax_automatic=True)
    raw = ordinary.coordinator.data.result.prices
    assert sensor_module._all_in_entries(ordinary.coordinator.data, feed.entry) == raw
    assert sensor_module._energy_tax(feed.entry) == 0
    assert not feed.available


def test_switching_tax_mode_requires_reload():
    from custom_components.nl_day_ahead_prices import _requires_reload

    assert _requires_reload({"energy_tax": .1108}, {"energy_tax": .1108, "energy_tax_automatic": True})
    assert _requires_reload({"energy_tax_automatic": True}, {"energy_tax_automatic": False})


def test_planning_service_uses_same_dated_prices(sensor_module, monkeypatch):
    from tests.test_registry_ux import _load_services_v2_for_smart_defaults

    feed, ordinary = make_feed(sensor_module, monkeypatch, day="2026-12-31", minutes=15)
    feed.entry.options["energy_tax_automatic"] = True
    services = _load_services_v2_for_smart_defaults(monkeypatch)
    monkeypatch.setattr(services, "_energy_tax_override", sensor_module._energy_tax_override)
    monkeypatch.setattr(services, "_selected_supplier_profile", sensor_module._selected_supplier_profile)
    monkeypatch.setattr(services, "_vat", sensor_module._vat)
    ordinary.coordinator.entry = feed.entry
    rows = services._prices(ordinary.coordinator, "all_in", True)
    assert rows[95].price == pytest.approx((.1 + .02) * 1.21 + .1108)
    assert rows[96].price == pytest.approx((.2 + .02) * 1.21 + .1065)
    exports_before = services._prices(ordinary.coordinator, "sell", True)
    feed.entry.options["energy_tax_automatic"] = False
    assert services._prices(ordinary.coordinator, "sell", True) == exports_before


def test_daily_worker_converts_with_dated_tax_and_reuses_price_cache(sensor_module, monkeypatch):
    from custom_components.nl_day_ahead_prices import daily_runtime

    feed, ordinary = make_feed(sensor_module, monkeypatch, day="2026-12-31", minutes=15)
    feed.entry.options["energy_tax_automatic"] = True
    ordinary.coordinator.entry = feed.entry
    ordinary.coordinator.hass = SimpleNamespace()
    ordinary.coordinator.daily_forecast = SimpleNamespace(snapshot=lambda: {})
    monkeypatch.setitem(sys.modules, "custom_components.nl_day_ahead_prices.sensor", sensor_module)
    runtime = daily_runtime.DailyAdviceRuntime(ordinary.coordinator, lambda: BEFORE)
    snapshot, _ = runtime._snapshot("en")
    assert snapshot[3] is None
    builder = Mock(return_value={"daily_advisor": {}})
    monkeypatch.setattr(daily_runtime, "build_smart_energy_advice", builder)
    _, converted = daily_runtime._calculate_snapshot(snapshot, None)
    assert converted[1][-97].price == pytest.approx((.1 + .02) * 1.21 + .1108)
    assert converted[1][-96].price == pytest.approx((.2 + .02) * 1.21 + .1065)
    _, cached = daily_runtime._calculate_snapshot(snapshot, converted)
    assert cached is converted
    feed.entry.options["energy_tax_automatic"] = False
    manual_snapshot, _ = runtime._snapshot("en")
    _, manual = daily_runtime._calculate_snapshot(manual_snapshot, converted)
    assert manual is not converted
    assert manual[1][-96].price == pytest.approx((.2 + .02) * 1.21 + .15)
    assert manual[2] == converted[2]


async def test_chart_export_service_uses_dated_tax(sensor_module, monkeypatch):
    from custom_components.nl_day_ahead_prices.const import DOMAIN
    from tests.test_registry_ux import _load_services_v2_for_smart_defaults
    from tests.test_service_lifecycle import FakeServices

    feed, ordinary = make_feed(sensor_module, monkeypatch, day="2026-12-31", minutes=15)
    feed.entry.options["energy_tax_automatic"] = True
    services = _load_services_v2_for_smart_defaults(monkeypatch)
    monkeypatch.setitem(sys.modules, "custom_components.nl_day_ahead_prices.sensor", sensor_module)
    monkeypatch.setitem(sys.modules, "custom_components.nl_day_ahead_prices.services_v2", services)
    spec = importlib.util.spec_from_file_location(
        "custom_components.nl_day_ahead_prices._tax_chart_services",
        Path(__file__).parents[1] / "custom_components/nl_day_ahead_prices/services.py",
    )
    charts = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(charts)
    ordinary.coordinator.entry = feed.entry
    hass = SimpleNamespace(services=FakeServices(), data={DOMAIN: {"test": ordinary.coordinator}})
    charts.async_register_services(hass)
    handler, _ = hass.services.registered[(DOMAIN, "export_chart_data")]
    response = await handler(SimpleNamespace(data={
        "include_today": True, "include_tomorrow": True, "price_type": "all_in",
        "resolution": "quarter_hour", "include_best_periods": False, "include_peak_periods": False,
    }))
    assert response["prices"][95]["price"] == pytest.approx((.1 + .02) * 1.21 + .1108)
    assert response["prices"][96]["price"] == pytest.approx((.2 + .02) * 1.21 + .1065)
