"""Generate the reproducible ChargeGap sample dataset.

The real sources (Bundesnetzagentur charging register, KBA registrations,
Destatis/Regionalstatistik, BA commuter data, BASt traffic counts) are large and
change format often. So that anyone can clone the repository and run the whole
pipeline, this script writes a *synthetic* but realistic sample in the same raw
layouts the loaders expect:

    data/sample/districts.csv      district master (real names, approximate centroids)
    data/sample/chargers.csv       one row per public charge point (BNetzA-like)
    data/sample/registrations.csv  BEV/PHEV stock per district and year (KBA-like)
    data/sample/demographics.csv   population, income, apartment share (Destatis-like)
    data/sample/commuting.csv      in/out commuters (BA-like)
    data/sample/traffic.csv        motorway km and average daily traffic (BASt-like)

The numbers are simulated. They are NOT official statistics. The sample also
contains deliberate data problems (duplicates, missing and outlier kW values, a
future date, the 2016 Göttingen/Osterode district merger, a fleet purchase, the
end of the federal EV subsidy in Dec 2023, a misreported year) so that the
validation, harmonization and error-analysis steps have something real to do.

Run:  python scripts/make_sample_data.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
YEARS = list(range(2015, 2025))
OUT = Path(__file__).resolve().parents[1] / "data" / "sample"

# district_id, name, state, lat, lon, population (thousands), type
DISTRICTS = [
    ("01002", "Kiel", "Schleswig-Holstein", 54.32, 10.13, 247, "urban"),
    ("01003", "Lübeck", "Schleswig-Holstein", 53.87, 10.69, 218, "urban"),
    ("01058", "Rendsburg-Eckernförde", "Schleswig-Holstein", 54.30, 9.70, 274, "rural"),
    ("01060", "Segeberg", "Schleswig-Holstein", 53.94, 10.30, 280, "rural"),
    ("02000", "Hamburg", "Hamburg", 53.55, 10.00, 1890, "urban"),
    ("03241", "Region Hannover", "Niedersachsen", 52.37, 9.73, 1170, "urban"),
    ("03101", "Braunschweig", "Niedersachsen", 52.27, 10.52, 250, "urban"),
    ("03159", "Göttingen", "Niedersachsen", 51.54, 9.93, 325, "rural"),
    ("03403", "Oldenburg (Oldb)", "Niedersachsen", 53.14, 8.21, 170, "urban"),
    ("03355", "Lüneburg", "Niedersachsen", 53.25, 10.41, 186, "rural"),
    ("03459", "Osnabrück (Landkreis)", "Niedersachsen", 52.35, 7.95, 360, "rural"),
    ("03454", "Emsland", "Niedersachsen", 52.70, 7.30, 330, "rural"),
    ("04011", "Bremen", "Bremen", 53.08, 8.80, 570, "urban"),
    ("05111", "Düsseldorf", "Nordrhein-Westfalen", 51.23, 6.78, 620, "urban"),
    ("05112", "Duisburg", "Nordrhein-Westfalen", 51.43, 6.76, 500, "urban"),
    ("05113", "Essen", "Nordrhein-Westfalen", 51.46, 7.01, 580, "urban"),
    ("05315", "Köln", "Nordrhein-Westfalen", 50.94, 6.96, 1080, "urban"),
    ("05314", "Bonn", "Nordrhein-Westfalen", 50.73, 7.10, 330, "urban"),
    ("05913", "Dortmund", "Nordrhein-Westfalen", 51.51, 7.47, 590, "urban"),
    ("05515", "Münster", "Nordrhein-Westfalen", 51.96, 7.63, 320, "urban"),
    ("05711", "Bielefeld", "Nordrhein-Westfalen", 52.02, 8.53, 335, "urban"),
    ("05334", "Städteregion Aachen", "Nordrhein-Westfalen", 50.78, 6.08, 555, "urban"),
    ("05566", "Steinfurt", "Nordrhein-Westfalen", 52.15, 7.45, 450, "rural"),
    ("05962", "Märkischer Kreis", "Nordrhein-Westfalen", 51.25, 7.70, 410, "rural"),
    ("05370", "Heinsberg", "Nordrhein-Westfalen", 51.06, 6.10, 255, "rural"),
    ("06412", "Frankfurt am Main", "Hessen", 50.11, 8.68, 770, "urban"),
    ("06414", "Wiesbaden", "Hessen", 50.08, 8.24, 280, "urban"),
    ("06411", "Darmstadt", "Hessen", 49.87, 8.65, 160, "urban"),
    ("06611", "Kassel", "Hessen", 51.31, 9.48, 200, "urban"),
    ("06433", "Groß-Gerau", "Hessen", 49.92, 8.48, 275, "rural"),
    ("06535", "Vogelsbergkreis", "Hessen", 50.60, 9.25, 105, "rural"),
    ("06631", "Fulda", "Hessen", 50.55, 9.68, 225, "rural"),
    ("07315", "Mainz", "Rheinland-Pfalz", 49.99, 8.25, 220, "urban"),
    ("07211", "Trier", "Rheinland-Pfalz", 49.75, 6.64, 110, "urban"),
    ("07131", "Ahrweiler", "Rheinland-Pfalz", 50.54, 7.10, 130, "rural"),
    ("07340", "Südwestpfalz", "Rheinland-Pfalz", 49.20, 7.60, 95, "rural"),
    ("08111", "Stuttgart", "Baden-Württemberg", 48.78, 9.18, 630, "urban"),
    ("08212", "Karlsruhe", "Baden-Württemberg", 49.01, 8.40, 305, "urban"),
    ("08221", "Heidelberg", "Baden-Württemberg", 49.40, 8.67, 160, "urban"),
    ("08222", "Mannheim", "Baden-Württemberg", 49.49, 8.47, 315, "urban"),
    ("08311", "Freiburg im Breisgau", "Baden-Württemberg", 47.99, 7.85, 235, "urban"),
    ("08115", "Böblingen", "Baden-Württemberg", 48.68, 9.00, 395, "rural"),
    ("08118", "Ludwigsburg", "Baden-Württemberg", 48.90, 9.19, 545, "rural"),
    ("08425", "Alb-Donau-Kreis", "Baden-Württemberg", 48.40, 9.80, 200, "rural"),
    ("08337", "Waldshut", "Baden-Württemberg", 47.65, 8.20, 172, "rural"),
    ("09162", "München", "Bayern", 48.14, 11.58, 1510, "urban"),
    ("09184", "München (Landkreis)", "Bayern", 48.05, 11.65, 350, "rural"),
    ("09564", "Nürnberg", "Bayern", 49.45, 11.08, 520, "urban"),
    ("09761", "Augsburg", "Bayern", 48.37, 10.90, 300, "urban"),
    ("09362", "Regensburg", "Bayern", 49.01, 12.10, 155, "urban"),
    ("09161", "Ingolstadt", "Bayern", 48.76, 11.42, 140, "urban"),
    ("09663", "Würzburg", "Bayern", 49.79, 9.95, 128, "urban"),
    ("09188", "Starnberg", "Bayern", 47.99, 11.34, 137, "rural"),
    ("09272", "Freyung-Grafenau", "Bayern", 48.85, 13.50, 78, "rural"),
    ("09475", "Hof (Landkreis)", "Bayern", 50.30, 11.90, 95, "rural"),
    ("09780", "Oberallgäu", "Bayern", 47.50, 10.30, 157, "rural"),
    ("10041", "Regionalverband Saarbrücken", "Saarland", 49.23, 7.00, 325, "urban"),
    ("11000", "Berlin", "Berlin", 52.52, 13.40, 3760, "urban"),
    ("12054", "Potsdam", "Brandenburg", 52.40, 13.06, 185, "urban"),
    ("12063", "Havelland", "Brandenburg", 52.60, 12.70, 165, "rural"),
    ("12073", "Uckermark", "Brandenburg", 53.10, 13.85, 120, "rural"),
    ("12061", "Dahme-Spreewald", "Brandenburg", 52.00, 13.70, 175, "rural"),
    ("13003", "Rostock", "Mecklenburg-Vorpommern", 54.09, 12.13, 210, "urban"),
    ("13075", "Vorpommern-Greifswald", "Mecklenburg-Vorpommern", 53.80, 13.70, 236, "rural"),
    ("13076", "Ludwigslust-Parchim", "Mecklenburg-Vorpommern", 53.40, 11.50, 213, "rural"),
    ("14612", "Dresden", "Sachsen", 51.05, 13.74, 565, "urban"),
    ("14713", "Leipzig", "Sachsen", 51.34, 12.37, 620, "urban"),
    ("14511", "Chemnitz", "Sachsen", 50.83, 12.92, 248, "urban"),
    ("14521", "Erzgebirgskreis", "Sachsen", 50.60, 12.90, 330, "rural"),
    ("14625", "Bautzen", "Sachsen", 51.20, 14.30, 296, "rural"),
    ("15002", "Halle (Saale)", "Sachsen-Anhalt", 51.48, 11.97, 240, "urban"),
    ("15003", "Magdeburg", "Sachsen-Anhalt", 52.13, 11.63, 240, "urban"),
    ("15081", "Altmarkkreis Salzwedel", "Sachsen-Anhalt", 52.75, 11.20, 83, "rural"),
    ("15090", "Stendal", "Sachsen-Anhalt", 52.60, 11.85, 112, "rural"),
    ("16051", "Erfurt", "Thüringen", 50.98, 11.03, 215, "urban"),
    ("16053", "Jena", "Thüringen", 50.93, 11.59, 110, "urban"),
    ("16061", "Eichsfeld", "Thüringen", 51.40, 10.20, 100, "rural"),
    ("16070", "Ilm-Kreis", "Thüringen", 50.70, 10.90, 108, "rural"),
]

# Göttingen (03152) and Osterode am Harz (03156) merged into 03159 on 1 Nov 2016.
# Before 2017 the raw tables report the two old districts separately.
MERGER_NEW = "03159"
MERGER_OLD = {"03152": 0.77, "03156": 0.23}  # population split of the old districts
MERGER_LAST_OLD_YEAR = 2016

# Districts sitting on major motorway corridors (A1, A2, A3, A5, A7, A8, A9 ...)
CORRIDOR = {
    "03241",
    "03159",
    "03454",
    "05566",
    "05962",
    "06412",
    "06433",
    "06631",
    "08115",
    "08118",
    "08425",
    "09184",
    "09161",
    "12061",
    "15090",
    "14625",
    "13076",
    "01060",
    "03355",
    "06535",
    "16070",
    "09475",
    "07340",
}


def _logistic(t: np.ndarray, cap: float, k: float, t0: float) -> np.ndarray:
    return cap / (1.0 + np.exp(-k * (t - t0)))


def build_master(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for did, name, state, lat, lon, pop_k, dtype in DISTRICTS:
        urban = dtype == "urban"
        rows.append(
            {
                "district_id": did,
                "name": name,
                "state": state,
                "lat": lat,
                "lon": lon,
                "district_type": dtype,
                "pop0": pop_k * 1000,
                "apartment_share": float(np.clip(rng.normal(0.72 if urban else 0.32, 0.07), 0.12, 0.92)),
                "income0": float(rng.normal(25500 if urban else 23800, 2200)),
                "corridor": did in CORRIDOR,
            }
        )
    m = pd.DataFrame(rows)
    # Berlin, Hamburg and big cities are slightly richer; east German districts a bit poorer.
    east = m["state"].isin(["Brandenburg", "Mecklenburg-Vorpommern", "Sachsen", "Sachsen-Anhalt", "Thüringen"])
    m.loc[east, "income0"] -= 2500
    m.loc[m["district_id"].isin(["09184", "09188", "08115", "06412", "09162"]), "income0"] += 4500
    return m


def simulate(m: pd.DataFrame, rng: np.random.Generator):
    years = np.array(YEARS, dtype=float)
    reg_rows, demo_rows, com_rows, tr_rows, ch_rows = [], [], [], [], []
    charger_id = 0
    operators = ["EnBW", "Allego", "Ionity", "Tesla", "Stadtwerke", "E.ON Drive", "Aral pulse", "EWE Go"]

    for _, d in m.iterrows():
        pop = d.pop0 * (1 + rng.normal(0.002, 0.003)) ** (years - 2015)
        income = d.income0 * (1.025 ** (years - 2015)) * rng.normal(1, 0.005, len(years))
        cars_per_cap = 0.47 if d.district_type == "urban" else 0.62
        total = pop * cars_per_cap * (1.006 ** (years - 2015))

        # EV adoption: logistic curve, faster for richer and house-heavy districts.
        inc_eff = (d.income0 - 24000) / 10000
        cap = np.clip(0.30 + 0.10 * inc_eff + 0.05 * (1 - d.apartment_share), 0.15, 0.5)
        k = rng.normal(0.72, 0.08)
        t0 = rng.normal(2024.8 - 1.0 * inc_eff, 0.7)
        bev_share = _logistic(years, cap, k, t0)
        # Umweltbonus ended Dec 2023: 2024 growth dampened.
        bev_share[years == 2024] = bev_share[years == 2023] * rng.uniform(1.08, 1.22)
        bev = total * bev_share * rng.normal(1, 0.04, len(years))
        phev = bev * np.clip(rng.normal(0.75, 0.08), 0.5, 1.0) * np.linspace(1.2, 0.8, len(years))

        # Known one-off events for the error analysis.
        if d.district_id == "09161":  # fleet purchase by a large employer in 2021
            bev[years >= 2021] += 2800
        if d.district_id == "08115":
            bev[years >= 2022] += 2200
        if d.district_id == "05112":  # misreported 2020 (typo-like jump)
            bev[years == 2020] *= 1.35

        in_com = pop * (0.25 if d.district_type == "urban" else 0.09) * rng.normal(1, 0.08)
        out_com = pop * (0.10 if d.district_type == "urban" else 0.20) * rng.normal(1, 0.08)
        mw_km = rng.uniform(35, 90) if d.corridor else rng.uniform(0, 25)
        adt = rng.uniform(55000, 95000) if d.corridor else rng.uniform(15000, 45000)

        for i, y in enumerate(YEARS):
            demo_rows.append(
                (d.district_id, y, int(pop[i]), round(float(income[i]), 0), round(d.apartment_share + rng.normal(0, 0.004), 4))
            )
            com_rows.append((d.district_id, y, int(in_com[i]), int(out_com[i])))
            tr_rows.append((d.district_id, y, round(mw_km, 1), int(adt * (1.012**i) * rng.normal(1, 0.02))))
            reg_rows.append((d.district_id, y, int(bev[i]), int(phev[i]), int(total[i])))

        # --- supply: operators build where last year's public need exceeded supply ---
        public_share = 0.18 + 0.45 * d.apartment_share
        commuter_factor = 1 + 0.6 * (in_com[0] - out_com[0]) / pop[0]
        ac_kw = dc_kw = 0.0
        strategy = rng.uniform(0.6, 1.4)  # operator-strategy noise per district
        for i, y in enumerate(YEARS):
            ev_prev = (bev[i - 1] + 0.5 * phev[i - 1]) if i > 0 else bev[0] * 0.5
            need_kwh = ev_prev * 2500 * public_share * max(commuter_factor, 0.6)
            need_ac = need_kwh * 0.6 / 1500
            need_dc = need_kwh * 0.4 / 4000 * (1.6 if d.corridor else 1.0)
            add_ac = max(need_ac - ac_kw, 0) * rng.uniform(0.15, 0.5) * strategy + rng.uniform(0, 60)
            add_dc = max(need_dc - dc_kw, 0) * rng.uniform(0.15, 0.55) * strategy + rng.uniform(0, 80)
            n_ac = int(add_ac / 22)
            n_dc = int(add_dc / 150)
            for kind, n in (("AC", n_ac), ("DC", n_dc)):
                for _ in range(n):
                    charger_id += 1
                    if kind == "AC":
                        p = float(rng.choice([11, 22, 22, 22, 43]))
                        plug = "Typ 2"
                    else:
                        p = float(rng.choice([50, 150, 150, 300, 350]))
                        plug = "CCS"
                    day = int(rng.integers(1, 366))
                    date = pd.Timestamp(year=y, month=1, day=1) + pd.Timedelta(days=day - 1)
                    did = d.district_id
                    if did == MERGER_NEW and y <= MERGER_LAST_OLD_YEAR:
                        did = "03152" if rng.random() < MERGER_OLD["03152"] else "03156"
                    ch_rows.append(
                        (
                            f"CP{charger_id:06d}",
                            did,
                            date.date().isoformat(),
                            p,
                            plug,
                            str(rng.choice(operators)),
                            round(d.lat + rng.normal(0, 0.06), 5),
                            round(d.lon + rng.normal(0, 0.08), 5),
                        )
                    )
            ac_kw += n_ac * 22
            dc_kw += n_dc * 150

    reg = pd.DataFrame(reg_rows, columns=["district_code", "year", "bev_count", "phev_count", "total_vehicles"])
    demo = pd.DataFrame(demo_rows, columns=["district_code", "year", "population", "income_eur", "apartment_share"])
    com = pd.DataFrame(com_rows, columns=["district_code", "year", "in_commuters", "out_commuters"])
    tr = pd.DataFrame(tr_rows, columns=["district_code", "year", "motorway_km", "avg_daily_traffic"])
    ch = pd.DataFrame(
        ch_rows, columns=["charger_id", "district_code", "commissioned_date", "power_kw", "plug_type", "operator", "lat", "lon"]
    )
    return reg, demo, com, tr, ch


def split_merger(df: pd.DataFrame, count_cols: list[str], rate_cols: list[str]) -> pd.DataFrame:
    """Report the merged district as its two predecessors before the merger year."""
    old_mask = (df["district_code"] == MERGER_NEW) & (df["year"] <= MERGER_LAST_OLD_YEAR)
    parts = []
    for code, share in MERGER_OLD.items():
        p = df[old_mask].copy()
        p["district_code"] = code
        for c in count_cols:
            p[c] = (p[c] * share).round().astype(int)
        parts.append(p)
    return pd.concat([df[~old_mask], *parts], ignore_index=True)


def add_dirty_rows(ch: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    ch = ch.copy()
    dup = ch.sample(25, random_state=SEED)  # exact duplicates
    ch.loc[ch.sample(15, random_state=1).index, "power_kw"] = np.nan  # missing power
    ch.loc[ch.sample(4, random_state=2).index, "power_kw"] = 9999.0  # outliers
    future = ch.sample(3, random_state=3).copy()
    future["commissioned_date"] = "2031-05-01"  # impossible future date
    future["charger_id"] = future["charger_id"] + "F"
    return pd.concat([ch, dup, future], ignore_index=True).sample(frac=1, random_state=SEED)


def main() -> None:
    rng = np.random.default_rng(SEED)
    OUT.mkdir(parents=True, exist_ok=True)
    m = build_master(rng)
    reg, demo, com, tr, ch = simulate(m, rng)

    reg = split_merger(reg, ["bev_count", "phev_count", "total_vehicles"], [])
    demo = split_merger(demo, ["population"], [])
    com = split_merger(com, ["in_commuters", "out_commuters"], [])
    tr = split_merger(tr, [], [])
    ch = add_dirty_rows(ch, rng)

    m[["district_id", "name", "state", "lat", "lon", "district_type"]].to_csv(OUT / "districts.csv", index=False)
    for name, df in {"registrations": reg, "demographics": demo, "commuting": com, "traffic": tr, "chargers": ch}.items():
        df.sort_values([c for c in ("district_code", "year") if c in df.columns]).to_csv(OUT / f"{name}.csv", index=False)
    print(f"Sample data written to {OUT}")
    print(f"  districts: {len(m)}  chargers: {len(ch)}  registration rows: {len(reg)}")


if __name__ == "__main__":
    main()
