"""Deterministic checks on a draft commentary. No AI here: plain rules, so results are predictable.

1. Number check: every figure in the draft must match a figure in the fund data
   (or a simple derivation such as fund minus benchmark).
2. Required facts: key figures (e.g. the month's return) must appear.
3. Wording check: compliance rules (guarantees, certainty, advice, superlatives).
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
RULES = json.loads((HERE / "compliance_rules.json").read_text())

# a number, optionally with currency before and a unit after
NUM_RE = re.compile(
    r"(?P<cur>S\$|US\$|USD|SGD|\$)?\s?(?P<sign>[-+−])?(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"\s?(?P<unit>%|percentage points?|per ?cent\b|pp\b|bps\b|bp\b|basis points?|m\b|million|bn\b|billion)?",
    re.IGNORECASE)


def _flatten(obj, prefix=""):
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.startswith("_"):
                continue
            out.update(_flatten(v, f"{prefix}{k}."))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            label = v.get("name") or v.get("sector") if isinstance(v, dict) else None
            out.update(_flatten(v, f"{prefix}{label or i}."))
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        out[prefix.rstrip(".")] = float(obj)
    return out


PERIODS = {"1m": "1 month", "3m": "3 months", "ytd": "year to date", "1y": "1 year", "3y_pa": "3 years p.a.",
           "5y_pa": "5 years p.a.", "since_inception_pa": "since inception p.a."}
FACTS = {"nav_per_unit": "NAV per unit", "aum_m": "Fund size (millions)", "number_of_holdings": "Number of holdings",
         "cash_pct": "Cash weight", "dividend_yield_pct": "Dividend yield"}
GROUPS = {"top_holdings": "weight", "sector_weights": "sector weight", "country_weights": "country weight",
          "contributors_bps": "contribution", "detractors_bps": "contribution"}


def label(key):
    if key.startswith("excess return"):
        return key[0].upper() + key[1:]
    parts = key.replace(" (as %)", "").split(".")
    if parts[0] == "performance":
        who, _, per = parts[1].partition("_")
        return f"{'Fund' if who == 'fund' else 'Benchmark'} return, {PERIODS.get(per, per)}"
    if parts[0] == "fund_facts":
        return FACTS.get(parts[1], parts[1])
    return f"{parts[1]}: {GROUPS.get(parts[0], parts[0])}" if len(parts) > 2 else key


def known_values(data):
    """All figures the draft may use: (value, kind, description)."""
    flat = _flatten(data)
    vals = []
    for k, v in flat.items():
        if k.endswith("bps"):
            vals.append((v, "bps", k))
            vals.append((v / 100, "pct", k + " (as %)"))
        elif "nav" in k:
            vals.append((v, "plain", k))
        elif "aum" in k:
            vals.append((v, "money_m", k))
        elif "number_of" in k:
            vals.append((v, "plain", k))
        else:
            vals.append((v, "pct", k))
    perf = data.get("performance", {})
    for p in PERIODS:
        f, b = perf.get(f"fund_{p}"), perf.get(f"benchmark_{p}")
        if f is not None and b is not None:
            vals.append((round(f - b, 4), "pct", f"excess return {p} (fund minus benchmark)"))
    return vals


def _kind(unit, cur):
    u = (unit or "").lower()
    if u in ("%",) or u.startswith("percentage") or u.startswith("per") or u == "pp":
        return "pct"
    if u.startswith("bp") or u.startswith("basis"):
        return "bps"
    if cur or u in ("m", "million", "bn", "billion"):
        return "money_m"
    return "plain"


def _decimals(s):
    return len(s.split(".")[1]) if "." in s else 0


def check_numbers(text, data):
    """Returns list of dicts: start, end, text, ok, matched (description) for each figure checked."""
    vals = known_values(data)
    results = []
    for m in NUM_RE.finditer(text):
        raw, num_s, unit, cur = m.group(0).strip(), m.group("num"), m.group("unit"), m.group("cur")
        n = float(num_s.replace(",", ""))
        kind = _kind(unit, cur)
        # skip things that are not performance figures: years, dates, small counts in words
        if kind == "plain":
            if 1900 <= n <= 2100 and "." not in num_s:
                continue
            if "." not in num_s and n <= 31:
                continue
        # skip numbers that are part of a name/date token like "Q3" or "2026-11-30"
        s0 = m.start() + (len(m.group(0)) - len(m.group(0).lstrip()))
        before = text[max(0, s0 - 1):s0]
        if before.isalpha():
            continue
        if kind == "money_m" and unit and unit.lower() in ("bn", "billion"):
            n *= 1000
        tol = 0.5 * 10 ** (-_decimals(num_s))
        cands = [desc for v, k, desc in vals
                 if (k == kind or (kind == "money_m" and k == "plain")) and abs(abs(v) - n) <= tol + 1e-9]
        match = cands[0] if cands else None
        if len(cands) > 1:  # several figures share this value: prefer one whose name appears just before it
            context = text[max(0, s0 - 80):s0].lower()
            for c in cands:
                parts = c.split(".")
                name = parts[1].lower() if len(parts) > 2 else None
                if name and name.split()[0] in context:
                    match = c
                    break
        results.append(dict(start=s0, end=m.end(), text=raw, ok=match is not None, matched=match,
                            label=label(match) if match else None))
    return results


def check_required(text, data):
    out = []
    nums = {r["text"]: r for r in check_numbers(text, data)}
    matched = {r["matched"] for r in nums.values() if r["ok"]}
    flat = _flatten(data)
    for req in RULES["required_facts"]:
        present = any(m and (m == req["field"] or m.startswith(req["field"] + " ")) for m in matched)
        out.append(dict(label=req["label"], ok=present, detail=f"{flat.get(req['field'])}%"))
    for req in RULES["required_phrases"]:
        out.append(dict(label=req["label"], ok=bool(re.search(req["pattern"], text, re.I)), detail=req["pattern"]))
    return out


def check_wording(text):
    out = []
    for r in RULES["rules"]:
        for m in re.finditer(r["pattern"], text, re.IGNORECASE):
            out.append(dict(start=m.start(), end=m.end(), text=m.group(0), severity=r["severity"], message=r["message"]))
    return out


def run_all(text, data):
    nums = check_numbers(text, data)
    req = check_required(text, data)
    words = check_wording(text)
    blocking = [n for n in nums if not n["ok"]] + [w for w in words if w["severity"] == "block"] + [r for r in req if not r["ok"]]
    flags = [w for w in words if w["severity"] == "flag"]
    return dict(numbers=nums, required=req, wording=words, n_blocking=len(blocking), n_flags=len(flags))


def highlight_html(text, results):
    """Colour each checked figure (green ok / red unmatched) and underline risky wording."""
    import html
    marks = []
    for n in results["numbers"]:
        cls = "ok" if n["ok"] else "bad"
        tip = f"Matches: {n['label']}" if n["ok"] else "Not found in the fund data"
        marks.append((n["start"], n["end"], cls, tip))
    for w in results["wording"]:
        if w["severity"] != "info":
            marks.append((w["start"], w["end"], "word-" + w["severity"], w["message"]))
    marks.sort()
    out, pos = [], 0
    for s, e, cls, tip in marks:
        if s < pos:
            continue  # overlapping mark, keep the first
        out.append(html.escape(text[pos:s]))
        out.append(f'<span class="{cls}" title="{html.escape(tip)}">{html.escape(text[s:e])}</span>')
        pos = e
    out.append(html.escape(text[pos:]))
    return "".join(out).replace("\n", "<br>")
