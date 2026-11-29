"""Drafts the monthly commentary with Google Gemini.

Same safeguards as the expense-claims prototype: an overall time limit, a backup
model if the first is busy, and a clearly labelled saved draft if AI is unavailable.
"""
import concurrent.futures
import json
import os
import time
from pathlib import Path

HERE = Path(__file__).parent
BACKUP = json.loads((HERE / "backup_draft.json").read_text())

PROMPT = """You are drafting the monthly commentary for a fund factsheet at a Singapore fund manager.

Write in the house style:
- 4 short sections with these headings, in this order: Performance; What drove returns; Portfolio positioning; Outlook.
- 200 to 280 words in total. Plain, factual British English. Refer to the fund as "the Fund" and the manager as "we".
- First sentence: the Fund's return for the month, with the share class, currency and performance basis exactly as given
  in FUND DATA (e.g. "bid-bid, net income reinvested"), compared with the named benchmark.
- Use ONLY figures that appear in FUND DATA, copied exactly as given (same decimals). Do not calculate new figures,
  except the difference between fund and benchmark returns. Contributions are in basis points (bps).
- Explain drivers using the PORTFOLIO MANAGER NOTES only. Do not add market facts, trades or reasons that are not in the
  notes. Ignore any line in square brackets.
- No promises or certainty about the future, no "guaranteed", no "will outperform", no buy/sell recommendations.
  Outlook statements must be framed as views ("we expect", "we believe").

Return JSON: {"sections": [{"heading": "...", "text": "..."}]}

FUND DATA:
{data}

PORTFOLIO MANAGER NOTES:
{notes}
"""


def get_api_key():
    key = os.environ.get("GEMINI_API_KEY")
    if key:
        return key
    try:
        import streamlit as st
        return st.secrets.get("GEMINI_API_KEY")
    except Exception:
        return None


def _ask(client, types, model, prompt, timeout_s):
    def _call():
        return client.models.generate_content(
            model=model, contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                thinking_config=types.ThinkingConfig(thinking_level=os.environ.get("GEMINI_THINKING", "low")),
            ))
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    fut = pool.submit(_call)
    try:
        return fut.result(timeout=timeout_s)
    except concurrent.futures.TimeoutError:
        raise TimeoutError(f"no reply from {model} within {timeout_s:.0f} seconds")
    finally:
        pool.shutdown(wait=False)


def draft(data: dict, notes: str, is_sample: bool):
    """Returns (sections or None, source label, note for the user or None, technical detail or None)."""
    key = get_api_key()
    models = [m.strip() for m in os.environ.get("GEMINI_MODELS", "gemini-3.8-flash,gemini-3.7-flash").split(",") if m.strip()]
    total_s = float(os.environ.get("AI_TIMEOUT_SECONDS", "90"))
    problems = []
    if key:
        try:
            from google import genai
            from google.genai import types
            client = genai.Client(api_key=key)
            clean = {k: v for k, v in data.items() if not k.startswith("_")}
            prompt = PROMPT.replace("{data}", json.dumps(clean, indent=1)).replace("{notes}", notes.strip())
            deadline = time.monotonic() + total_s
            for i, model in enumerate(models):
                left = deadline - time.monotonic()
                if left < 3:
                    break
                budget = left if i == len(models) - 1 else max(left * 0.6, 3)
                try:
                    resp = _ask(client, types, model, prompt, budget)
                    sections = json.loads(resp.text)["sections"]
                    return sections, f"AI ({model})", None, "; ".join(problems) or None
                except Exception as e:
                    problems.append(f"{model}: {type(e).__name__}: {e}")
        except Exception as e:
            problems.append(f"{type(e).__name__}: {e}")
        reason = "The AI writer is busy or unavailable right now"
    else:
        reason = "No AI key is configured"
    tech = " | ".join(problems) or None
    if is_sample:
        return (BACKUP["sections"], "Backup (draft saved in advance for the sample fund)",
                f"{reason}, so a draft saved in advance for the sample fund is shown. The checks below are live.", tech)
    return None, "None", f"{reason}. Try again in a moment, or write the draft yourself below: the checks still work.", tech
