"""District briefs built only from computed numbers (P5.5), with a check for invented facts,
and a one-click PDF district report (P5.1)."""

from __future__ import annotations

import re

from fpdf import FPDF

DISCLAIMER = (
    "Learning and portfolio project. Scores are statistical estimates; they measure charging availability, "
    "not utilization, do not assess grid capacity, and are not investment, planning or legal advice."
)


def _n(x: float) -> str:
    return f"{x:,.0f}"


def district_brief(r, n_districts: int) -> str:
    """Plain-language brief. Every number comes from the scored row `r`."""
    return (
        f"{r['name']} ({r['state']}) ranks {int(r['rank'])} of {n_districts} for {int(r['year'])} "
        f"(80% rank range {int(r['rank_q10'])} to {int(r['rank_q90'])}; in the top 20 in {r['rank_stability']:.0%} of forecast draws). "
        f"EV stock is expected to grow from {_n(r['ev_now'])} to {_n(r['ev'])}. "
        f"About {r['public_share']:.0%} of charging energy is estimated to need public chargers. "
        f"Required capacity is {_n(r['req_ac_kw'])} kW AC and {_n(r['req_dc_kw'])} kW DC, against "
        f"{_n(r['ac_kw'])} kW AC and {_n(r['dc_kw'])} kW DC today. "
        f"Main drivers: {str(r['top_drivers']).lower()}."
    )


def allowed_numbers(r, n_districts: int) -> set[str]:
    vals = [r["rank"], n_districts, r["year"], r["rank_q10"], r["rank_q90"], 20, 80]
    out = {str(int(v)) for v in vals} | {"80%"}
    out |= {_n(r[k]) for k in ("ev_now", "ev", "req_ac_kw", "req_dc_kw", "ac_kw", "dc_kw")}
    out |= {f"{r[k]:.0%}" for k in ("rank_stability", "public_share")}
    return out


def fact_check(text: str, r, n_districts: int) -> list[str]:
    """Return any number in the text that is not one of the computed values (an invented fact)."""
    found = re.findall(r"\d[\d,]*%?", text)
    ok = allowed_numbers(r, n_districts)
    return [f for f in found if f not in ok]


def _latin1(s: str) -> str:
    return s.encode("latin-1", "replace").decode("latin-1")


def district_pdf(r, n_districts: int, forecast_rows) -> bytes:
    """One-page PDF report for a district (scored row + its forecast rows)."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 12, _latin1(f"ChargeGap Germany - {r['name']}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, _latin1(f"{r['state']} | district {r['district_id']} | score year {int(r['year'])}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Summary", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 5, _latin1(district_brief(r, n_districts)))
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Key numbers", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    rows = [
        ("Gap score", f"{r['gap_score']:.2f}"),
        ("AC gap score", f"{r['gap_ac']:.2f}"),
        ("DC gap score", f"{r['gap_dc']:.2f}"),
        ("Missing AC capacity", f"{max(r['gap_ac_kw'], 0):,.0f} kW"),
        ("Missing DC capacity", f"{max(r['gap_dc_kw'], 0):,.0f} kW"),
        ("Apartment share", f"{r['apartment_share']:.0%}"),
        ("Population", f"{r['population']:,.0f}"),
    ]
    for k, v in rows:
        pdf.cell(70, 6, k, border=1)
        pdf.cell(60, 6, v, border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "EV stock forecast", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    for h in ("Year", "10%", "Median", "90%"):
        pdf.cell(32, 6, h, border=1)
    pdf.ln()
    for f in forecast_rows.itertuples():
        for v in (str(f.year), f"{f.q10:,.0f}", f"{f.q50:,.0f}", f"{f.q90:,.0f}"):
            pdf.cell(32, 6, v, border=1)
        pdf.ln()
    pdf.ln(4)
    pdf.set_font("Helvetica", "I", 8)
    pdf.multi_cell(0, 4, DISCLAIMER)
    return bytes(pdf.output())
