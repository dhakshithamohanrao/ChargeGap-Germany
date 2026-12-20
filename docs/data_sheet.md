# Data sheet: ChargeGap Germany

Author: Dhakshitha Mohan Rao · Version 1.0 · December 2026

## Summary

ChargeGap works at district level (Landkreis or kreisfreie Stadt, 5-digit AGS code), one row per district and year. The repository ships a **synthetic sample** (`data/sample/`, 78 districts, 2015-2024) in the same layouts as the real public sources, so the whole project runs from a fresh clone. Real downloads go into `data/raw/` with the same file names and are switched on with `data_source: raw` in `config/config.yaml`.

**The sample numbers are simulated.** District names and approximate centroids are real; every count is not. Do not quote results from the sample as facts about real districts.

## Sources

| Table | Real source | Format | Granularity | Years | Licence (check before use) | Update frequency |
|---|---|---|---|---|---|---|
| `chargers.csv` | Bundesnetzagentur Ladesäulenregister | CSV / XLSX | One row per charge point: power kW, plug, operator, commissioning date, coordinates | 2009 onwards | CC BY 4.0 | Monthly |
| `registrations.csv` | Kraftfahrt-Bundesamt FZ1 / FZ3 | XLSX | BEV and PHEV stock per Zulassungsbezirk | 2008 onwards (fuel-type detail varies) | dl-de/by-2-0 | Yearly (1 January) |
| `demographics.csv` | Destatis Regionalstatistik (GENESIS 12411, 31231), Zensus 2022 | CSV | Population, income per capita, dwellings by building type | Yearly; Zensus 2011, 2022 | dl-de/by-2-0 | Yearly |
| `commuting.csv` | Bundesagentur für Arbeit Pendlerstatistik | XLSX | In- and out-commuters per district | Yearly | BA terms of use | Yearly |
| `traffic.csv` | BASt automatic counting stations | CSV | Average daily traffic, motorway length per district | Yearly | BASt terms of use | Yearly |
| `districts.csv` | BKG VG250 | Shapefile / GeoPackage | District codes, names, polygons (centroids used here) | Yearly | dl-de/by-2-0 | Yearly |

Record the download date of every real file in this table when you swap them in.

## File layouts (what the loaders expect)

- `chargers.csv`: `charger_id, district_code, commissioned_date, power_kw, plug_type, operator, lat, lon`
- `registrations.csv`: `district_code, year, bev_count, phev_count, total_vehicles`
- `demographics.csv`: `district_code, year, population, income_eur, apartment_share`
- `commuting.csv`: `district_code, year, in_commuters, out_commuters`
- `traffic.csv`: `district_code, year, motorway_km, avg_daily_traffic`
- `districts.csv`: `district_id, name, state, lat, lon, district_type`

## Feasibility decision (Phase 2 gate)

District-level EV counts over several years are the main risk. KBA publishes stock by Zulassungsbezirk each year, which maps almost one to one to districts, so the plan stays at district level with **annual** periods. Fallback if a year is missing: interpolate within the district and flag it, or move that year to state level.

## Cleaning and validation

- Charger register: exact duplicates, duplicate IDs, unparseable dates, dates after the last observed year, missing power and power outside 1-400 kW are dropped. Counts per reason are logged to `reports/ingestion_log.json`.
- AC or DC: from plug type first (CCS, CHAdeMO = DC; Type 2, Schuko = AC), then power (50 kW or more = DC).
- Every master table passes a Pandera schema with unique keys and value ranges (`src/chargegap/ingestion/validate.py`).
- Coverage: every district must appear in every year.
- Drift: each run compares tables with a stored reference profile (columns, row count, value ranges, null shares) and stops on large changes (`src/chargegap/ingestion/drift.py`).

## Boundary changes

`config/districts.yaml` maps old codes to the 2024 reference set and every change is logged. The sample contains the real 2016 merger of Göttingen (03152) and Osterode am Harz (03156) into the new Landkreis Göttingen (03159): counts are summed and shares are population-weighted.

## Deliberate problems in the sample

25 duplicate charger rows, 15 missing and 4 impossible (9,999 kW) power values, 3 future dates, a district merger, a misreported registration year (Duisburg 2020), two fleet purchases (Ingolstadt 2021, Böblingen 2022), and the end of the federal purchase subsidy in December 2023. These exist so validation, harmonization and error analysis have real work to do.

## Known mismatches

- Census housing data is older than registration data; apartment share is held near constant over time.
- Registrations count vehicles by owner address, not where they charge. Commuter and corridor features partly correct for this.
- The register measures availability, not use.
