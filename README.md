# Monthly fund commentary assistant (prototype)

Galilee Internship Programme 2027, pre-interview assignment, **Task 3**. Kenzie Aveline.

**The problem:** every fund needs a monthly factsheet commentary. With seven funds and a lean team, writing them is slow and repetitive, and two errors matter a lot: a wrong figure, or wording a regulator would object to (promising returns, sounding like advice).

**The solution:** AI writes the first draft from the month's fund data and the portfolio manager's bullet notes. Plain code (not AI) then checks it:

- **Every figure** in the draft is matched against the fund data (or fund-minus-benchmark). Anything not in the data is highlighted red.
- **Required content:** the month's fund and benchmark returns, YTD return, and "net of fees".
- **Wording rules:** blocks "guaranteed", "risk-free", "will outperform" and similar; flags anything that reads like a buy/sell recommendation or an unsourced superlative.
- The standard disclaimer is added automatically, never written by AI.

The portfolio manager edits the draft, and can only approve once every blocking issue is fixed. Every step is logged in an audit trail.

**Sample data:** Eastspring Investments - Asian Equity Income Fund, Class A (USD), from Eastspring's public Singapore factsheet (November 2026, data as at 31 October 2026). Used for demonstration only; not affiliated with or endorsed by Eastspring. The sample portfolio-manager notes are illustrative, based on public news reports, and are not Eastspring's views.

**Any fund:** fill in `fund_data_template.xlsx` (one file per fund per month) and upload it. In production this would be filled automatically from the fund administrator's monthly report.

## Files
| File | What it does |
|---|---|
| `app.py` | The Streamlit app: inputs, draft and checks, sign-off and factsheet, audit trail |
| `ai.py` | Gemini call: time limit, backup model, saved draft if AI is unavailable |
| `checks.py` | Number check, required content, wording rules, highlighting |
| `data_io.py` | Reads the Excel template (or JSON) into one data structure |
| `compliance_rules.json` | Wording rules and disclaimer (illustrative: to be set by Compliance) |
| `fund_data_template.xlsx` | Blank template for any fund and month |
| `eastspring_asian_equity_income_oct2026.xlsx`, `pm_notes.txt` | Sample: real public data (Oct 2026) and illustrative PM notes |
| `backup_draft.json` | Draft saved in advance for the sample fund, shown only if AI is unavailable (clearly labelled) |

## Run
`pip install -r requirements.txt` then `streamlit run app.py`. Set `GEMINI_API_KEY` in Streamlit secrets or the environment.
Optional settings: `GEMINI_MODELS` (default `gemini-3.8-flash,gemini-3.7-flash`), `AI_TIMEOUT_SECONDS` (default 90).

## Known limits (prototype)
- The number check confirms a figure exists in the data, not that it is used in the right place (e.g. a 3-month figure quoted as the 1-month return). The "required content" check reduces this risk; a human still reviews.
- Wording rules are keyword-based and illustrative; a real list would come from Compliance.
- No login or database; the audit trail lasts for the session only.
