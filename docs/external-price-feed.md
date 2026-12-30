# Afname- en terugleverprijzen voor externe integraties / External import and export price feeds

Afnameprijzen zijn beschikbaar vanaf **EnerPrice v2.7.9** en terugleverprijzen vanaf **v2.7.10**.

## Nederlands

EnerPrice heeft vanaf v2.7.9 een aparte sensor **All-inprijs voor externe integraties**. Die levert de ingestelde Nederlandse afnameprijs in EUR/kWh, met dagreeksen onder `prices_today` en `prices_tomorrow`. Hiermee kan bijvoorbeeld Omnibattery het ENTSO-E-sensorformaat lezen zonder dat je een templatehelper bouwt.

### Wat levert de sensor?

| Onderdeel | Betekenis |
| --- | --- |
| Status | Huidige all-in afnameprijs, EUR/kWh |
| `prices_today` | Volledige gepubliceerde all-in afnameprijzen voor vandaag |
| `prices_tomorrow` | Volledige gepubliceerde all-in afnameprijzen voor morgen; anders `[]` |
| `price_basis` | `import_all_in` |
| `taxes_and_supplier_fees_included` | `true`: de ingestelde btw, energiebelasting en kWh-inkoopvergoeding zitten al in de reeks |
| `price_resolution` | Effectieve uur-/kwartierresolutie uit EnerPrice |
| `provider`, `fallback_used`, `cache_used` | Herkomst en eventueel bruikbare cache/fallback |
| `last_successful_update`, `data_completeness` | Laatste geslaagde prijsopvraag en volledigheid van de aangeboden dagreeksen |
| `price_feed_date`, `source_data_completeness` | Nederlandse datum van de feed en afzonderlijke bron-/cachevolledigheid |

De sensor deelt de bestaande all-inberekening en coordinatorcache. Er komen geen extra API-opvragen bij. Vaste maandbedragen, netbeheerkosten en een volledige jaarafrekening worden niet alsnog over kWh verdeeld. Controleer leveranciersbedragen, btw-keuzes en uur-/kwartierafrekening tegen je eigen contract.

Dit is een **afnameprijs**, geen terugleverprijs. De bestaande gewone prijssensoren blijven onder `prices_today`/`prices_tomorrow` kale marktprijzen aanbieden, ook als hun status zelf een all-inprijs is. Hun `all_in_prices_today`/`all_in_prices_tomorrow` blijven ongewijzigd. Bestaande dashboards krijgen dus geen andere betekenis.

### 1. Vind de nieuwe EnerPrice-entiteit

1. Werk EnerPrice bij naar een release die deze functie bevat en herstart Home Assistant.
2. Open **Instellingen → Apparaten en diensten → EnerPrice → jouw NL-configuratie → Entiteiten**.
3. Zoek **All-inprijs voor externe integraties**. Deze staat standaard aan bij Nederlandse configuraties; Smart Setup en Extended Attributes zijn hiervoor niet nodig.
4. Noteer de werkelijke entiteits-ID. Bijvoorbeeld `sensor.nl_day_ahead_prices_external_all_in_price`; de ID kan vertaald, hernoemd of met een apparaatnaam voorafgegaan zijn. Gebruik bij meerdere EnerPrice-configuraties de entiteit van het juiste contract.
5. Bekijk bij **Hulpmiddelen/Ontwikkelaarstools → Statussen** de status en attributen. Vergelijk de huidige waarde met **Huidige all-inprijs** van dezelfde EnerPrice-configuratie.

Vereenvoudigd voorbeeld van het formaat; dit is geen handmatig in te voeren configuratie:

```yaml
# Status: 0.2952
# Eenheid: EUR/kWh
price_basis: import_all_in
taxes_and_supplier_fees_included: true
prices_today:
  - time: '2026-12-08T00:00:00+01:00'
    price: 0.2952
prices_tomorrow: []
```

De echte reeksen bevatten de beschikbare uur- of kwartierintervallen met tijdzone. Nul- en negatieve prijzen blijven geldig. Een onvolledige vandaagreeks maakt de feed onbeschikbaar; een onvolledige morgenreeks wordt nog niet aangeboden. De dagselectie volgt de werkelijke intervaldatums, ook direct na middernacht vóór de volgende API-update. Ontbrekende morgenprijzen worden niet gedupliceerd of als nul ingevuld. Er is geen vast aantal van 48/192 waarden gegarandeerd: publicatie, resolutie en zomer-/wintertijd bepalen de aantallen.

### 2. Kies de sensor in Omnibattery

1. Open **Instellingen → Apparaten en diensten → Omnibattery → Configureren** en kies **Dynamic Pricing**.
2. Kies vanaf **Omnibattery 2.1.0** bij **Price integration** voor **EnerPrice (NL, all-in)** en selecteer **All-inprijs voor externe integraties**.
3. Kies voor teruglevering bij **Export price integration** ook **EnerPrice (NL, all-in)** en selecteer **Terugleverprijs voor externe integraties** uit je Nederlandse EnerPrice-configuratie (v2.7.10 of nieuwer).
4. Sla de configuratie op en controleer de gekozen entiteiten en geplande intervallen.

Op oudere Omnibattery-versies zonder de betreffende EnerPrice-keuze kun je **ENTSO-e (Transparency Platform)** kiezen. Selecteer daarna de EnerPrice-sensor voor afname of teruglevering. Deze route vereist geen ENTSO-e-account of token. Bestaande ENTSO-e-configuraties blijven bruikbaar.

Beide sensoren leveren EUR/kWh. Zonder exportbron rekent de planner met een exportwaarde van nul. **Surplus Price Hold** en **High-Price Sale** gebruiken dan de afnameprijs.

### Controle en probleemoplossing

- **Sensor ontbreekt:** controleer de geïnstalleerde release en NL-modus. Afname vereist minimaal v2.7.9 en teruglevering minimaal v2.7.10. Beide sensoren zijn beschikbaar in NL-modus. België ondersteunt in EnerPrice alleen marktprijzen; er wordt geen Belgische all-inprijs verzonnen.
- **Omnibattery weigert de bron:** controleer de gekozen integratie, de bijbehorende sensor en een niet-lege lijst `prices_today` op de juiste nieuwe entiteit. Een huidige prijsstatus alleen is niet voldoende.
- **Verkeerde prijs:** vergelijk met de gewone all-inprijs van hetzelfde EnerPrice-contract. Controleer of je niet de oude marktprijsattributen hebt geselecteerd of btw/opslagen dubbel toepast.
- **Morgen ontbreekt:** `prices_tomorrow: []` is normaal totdat een volledige morgenreeks beschikbaar is. EnerPrice controleert vanaf 12:00 vaker zolang morgen ontbreekt, maar garandeert geen publicatie om 13:00 of directe herplanning in Omnibattery.
- **Niet beschikbaar:** bij ontbrekende actuele prijsdata, een onvolledige vandaagreeks of een mislukte update zonder bruikbare cache wordt de sensor onbeschikbaar en levert hij geen prijslijsten. Een datum-passende cache kan wel gebruikt worden en blijft herkenbaar via de cacheattributen.
- **Geen slotdiagnostiek:** benamingen kunnen per Omnibattery-versie verschillen; waar aanwezig toont `price_data_status` bijvoorbeeld `ok (N slots)`, `no_slots` of `sensor_unavailable`. Controleer ook de ingestelde plannings- en verversingsmomenten in Omnibattery.

### Zomer- en wintertijd

EnerPrice bewaart de tijdzone-offsets en levert 23, 24 of 25 uren per dag, of 92, 96 of 100 kwartieren. De Omnibattery-parser zet die tijdstippen om naar lokale tijd. Vóór de planning verwijdert `normalize_price_slots` dubbele intervallen en intervallen zonder duur tijdens de overgang naar wintertijd. Bij de overgang naar zomertijd verkort die functie het interval dat over het overgeslagen uur loopt.

De Omnibattery-maintainer controleerde de parser en normalisatie samen met de EnerPrice-feed voor een wintertijdnacht. Er bleven geen dubbele intervallen of intervallen zonder duur over. Aansturing van een fysieke batterij is niet getest.

## English

Import requires EnerPrice v2.7.9 or later. Export requires v2.7.10 or later. The new **All-in price for external integrations** sensor is enabled by default for NL entries. Its numeric state is the current import all-in price in EUR/kWh; `prices_today` and `prices_tomorrow` contain matching `{time, price}` arrays. Existing price sensors retain their market-price attribute semantics. Missing/incomplete tomorrow is `[]`; incomplete today or unavailable current data withholds the arrays. The day lists follow actual interval dates, including midnight before the next provider refresh. Valid cached fallback is labelled. No additional API calls are introduced.

Open **Settings → Devices & services → Omnibattery → Configure** and choose **Dynamic Pricing**.

1. In **Omnibattery 2.1.0** or later, choose **EnerPrice (NL, all-in)** under **Price integration** and select **All-in price for external integrations**.
2. For export, choose **EnerPrice (NL, all-in)** under **Export price integration** and select **Export price for external integrations** from your Dutch EnerPrice entry (v2.7.10 or later).
3. Save and check the selected entities and planned intervals.

On older Omnibattery versions without the relevant EnerPrice option, choose **ENTSO-e (Transparency Platform)** and select the corresponding EnerPrice sensor. This route requires no ENTSO-e account or token. Existing ENTSO-e setups remain usable.

Both feeds use EUR/kWh and apply the configured per-kWh contract rules. With no export source configured, the planner values export at zero. **Surplus Price Hold** and **High-Price Sale** use the import price in that case.

The feed is NL-only, independent of Extended Attributes, and preserves timezone offsets in hourly and quarter-hour intervals. Omnibattery converts those timestamps to local time and runs `normalize_price_slots` before planning. It removes duplicate and zero-duration slots during the autumn clock change and shortens the slot that spans the spring gap. The Omnibattery maintainer checked the parser and normalization together for an autumn clock change. Battery hardware was outside the scope of that check. Missing publication and consumer refresh/planning rules can delay tomorrow's use; a 13:00 publication time is not guaranteed.

## Source review / Broncontrole

The setup steps follow the [Omnibattery 2.1.0 release notes](https://github.com/ffunes/Omnibattery/releases/tag/v2.1.0) and the [Dynamic Pricing guide](https://ffunes.github.io/Omnibattery/configuration/predictive-charging/dynamic-pricing/).

The original parser review on 8 December 2026 used Omnibattery main commit **d8f8da4ffab28ba5ec27a1a408d21032bfd1ae2a** (manifest 2.0.0). This identifies reviewed source, not a verified installed version for every user.

- [ENTSO-E price parser](https://github.com/ffunes/Omnibattery/blob/d8f8da4ffab28ba5ec27a1a408d21032bfd1ae2a/custom_components/omnibattery/pricing/calculations.py#L551)
- [Planner normalization](https://github.com/ffunes/Omnibattery/blob/d8f8da4ffab28ba5ec27a1a408d21032bfd1ae2a/custom_components/omnibattery/pricing/engine.py#L1794)
- [Maintainer’s autumn clock-change check](https://github.com/ffunes/Omnibattery/pull/1034#issuecomment-7584513287)
- [Price selection and validation flow](https://github.com/ffunes/Omnibattery/blob/d8f8da4ffab28ba5ec27a1a408d21032bfd1ae2a/custom_components/omnibattery/config_flow.py)
- [UI option labels and export default semantics](https://github.com/ffunes/Omnibattery/blob/d8f8da4ffab28ba5ec27a1a408d21032bfd1ae2a/custom_components/omnibattery/strings.json)

The actual pinned `parse_entsoe_prices` function was exercised locally with the generated feed: normal days yielded 48 hourly / 192 quarter-hour slots over two days with unchanged numeric all-in prices. The original DST probe exercised only the parser. The maintainer’s follow-up also covered the planner’s normalization step. Automated EnerPrice tests cover feed contracts, VAT, missing/failing data, cache invalidation and timezone-preserving output without fetching third-party code in CI.

## Terugleverprijs voor externe integraties / Export price for external integrations

Zoek in de entiteiten van je Nederlandse EnerPrice-configuratie naar **Terugleverprijs voor externe integraties**. Gebruik deze als afzonderlijke exportbron in een integratie die het `prices_today` / `prices_tomorrow`-formaat accepteert. De status en beide reeksen zijn in EUR/kWh en hebben `price_basis: export_net`. De feed volgt de ingestelde contractregels per interval, inclusief de toepasselijke btw en terugleverkosten per kWh. Een uitsluitend voor zonne-energie geldende bonus blijft buiten de feed, omdat de afnemer ook export uit een batterij kan plannen. De regels voor volledige dagen, tijdzones en onbeschikbaarheid zijn gelijk aan die van de afnamefeed.

Find **Export price for external integrations** under your Dutch EnerPrice entry. Select it as a separate export source in a consumer that accepts the `prices_today` / `prices_tomorrow` format. The state and both series use EUR/kWh and identify themselves with `price_basis: export_net`. Values apply the configured contract rules per interval, including applicable VAT and per-kWh export fees. The feed excludes solar-only bonuses because a consumer may schedule battery discharge. Completeness, time zones and availability follow the import feed rules.
