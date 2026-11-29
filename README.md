# Monthly fund commentary assistant (prototype)

Galilee Internship Programme 2027, pre-interview assignment, **Task 3**. Kenzie Aveline.

**The problem:** every fund needs a monthly factsheet commentary. With seven funds and a lean team, writing them is slow and repetitive, and two errors matter a lot: a wrong figure, or wording a regulator would object to (promising returns, sounding like advice).

**The solution:** AI writes the first draft from the month's fund data and the portfolio manager's bullet notes. Plain code (not AI) then checks it:

- **Every figure** in the draft is matched against the fund data (or fund-minus-benchmark). Anything not in the data is highlighted red.
- **Required content:** the month's fund and benchmark returns, YTD return, and "net of fees".
- **Wording rules:** blocks "guaranteed", "risk-free", "will outperform" and similar; flags anything that reads like a buy/sell recommendation or an unsourced superlative.
- The standard disclaimer is added automatically, never written by AI.

The portfolio manager edits the draft, and can only approve once every blocking issue is fixed. Every step is logged in an audit trail.

**All fund data is fictional** (`fund_data.json`). The holdings are real companies, used for realism only.

## Files
| File | What it does |
|---|---|
| `app.py` | The Streamlit app: inputs, draft and checks, sign-off and factsheet, audit trail |
| `ai.py` | Gemini call: time limit, backup model, saved draft if AI is unavailable |
| `checks.py` | Number check, required content, wording rules, highlighting |
| `compliance_rules.json` | Wording rules and disclaimer (illustrative: to be set by Compliance) |
| `fund_data.json`, `pm_notes.txt` | Fictional sample fund for November 2026 |
| `backup_draft.json` | Draft saved in advance for the sample fund, shown only if AI is unavailable (clearly labelled) |

## Run
`pip install -r requirements.txt` then `streamlit run app.py`. Set `GEMINI_API_KEY` in Streamlit secrets or the environment.
Optional settings: `GEMINI_MODELS` (default `gemini-3.8-flash,gemini-3.7-flash`), `AI_TIMEOUT_SECONDS` (default 40).

## Known limits (prototype)
- The number check confirms a figure exists in the data, not that it is used in the right place (e.g. a 3-month figure quoted as the 1-month return). The "required content" check reduces this risk; a human still reviews.
- Wording rules are keyword-based and illustrative; a real list would come from Compliance.
- No login or database; the audit trail lasts for the session only.
