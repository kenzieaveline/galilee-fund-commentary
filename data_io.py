"""Read a month's fund data from the Excel template (or JSON) into one dictionary.

Template sheets (see fund_data_template.xlsx):
  Fund         Field | Value          (fund_name, share_class, month, as_of, currency, basis, benchmark_name,
                                       nav_per_unit, aum_m, number_of_holdings, cash_pct, dividend_yield_pct, source)
  Performance  Period | Fund % | Benchmark %   (Period codes: 1m, 3m, ytd, 1y, 3y_pa, 5y_pa, since_inception_pa)
  Top holdings Name | Weight %
  Sectors      Sector | Weight %
  Countries    Country | Weight %
  Contributors Name | bps              (optional: positive and negative contributions)
In production this file would be filled automatically from the fund administrator's monthly report.
"""
import io
import json

import pandas as pd

NUMERIC_FACTS = ["nav_per_unit", "aum_m", "number_of_holdings", "cash_pct", "dividend_yield_pct"]


def _clean(v):
    if isinstance(v, float) and v.is_integer() and abs(v) > 1000:
        return int(v)
    return v


def read_excel(file_bytes: bytes) -> dict:
    xl = pd.read_excel(io.BytesIO(file_bytes), sheet_name=None)
    norm = {k.strip().lower(): v for k, v in xl.items()}

    fund = norm["fund"].dropna(how="all")
    info = {str(r.iloc[0]).strip(): r.iloc[1] for _, r in fund.iterrows() if pd.notna(r.iloc[0])}
    data = {k: str(info[k]) for k in ["fund_name", "share_class", "month", "as_of", "currency", "basis",
                                       "benchmark_name", "source"] if k in info and pd.notna(info[k])}
    data["fund_facts"] = {k: float(info[k]) for k in NUMERIC_FACTS if k in info and pd.notna(info[k])}

    perf = {}
    for _, r in norm["performance"].dropna(how="all").iterrows():
        code = str(r.iloc[0]).strip().lower()
        if pd.notna(r.iloc[1]):
            perf[f"fund_{code}"] = float(r.iloc[1])
        if len(r) > 2 and pd.notna(r.iloc[2]):
            perf[f"benchmark_{code}"] = float(r.iloc[2])
    data["performance"] = perf

    def table(sheet, key):
        if sheet not in norm:
            return []
        df = norm[sheet].dropna(how="all")
        return [{"name": str(r.iloc[0]).strip(), key: float(r.iloc[1])} for _, r in df.iterrows()
                if pd.notna(r.iloc[0]) and pd.notna(r.iloc[1])]

    data["top_holdings"] = table("top holdings", "weight_pct")
    data["sector_weights"] = table("sectors", "weight_pct")
    data["country_weights"] = table("countries", "weight_pct")
    contrib = table("contributors", "bps")
    data["contributors_bps"] = [c for c in contrib if c["bps"] >= 0]
    data["detractors_bps"] = [c for c in contrib if c["bps"] < 0]
    return data


def read_any(name: str, file_bytes: bytes) -> dict:
    if name.lower().endswith(".json"):
        return json.loads(file_bytes)
    return read_excel(file_bytes)
