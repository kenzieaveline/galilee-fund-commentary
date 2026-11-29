"""Monthly fund commentary assistant: AI drafts, code checks, the portfolio manager signs off.

Prototype for the Galilee Internship 2027 assignment (Task 3). The fund and all figures are fictional.
Run locally:  streamlit run app.py
"""
import html
import json
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

import checks
from ai import draft, get_api_key

HERE = Path(__file__).parent
SAMPLE_DATA = json.loads((HERE / "fund_data.json").read_text())
SAMPLE_NOTES = (HERE / "pm_notes.txt").read_text()
RULES = checks.RULES
APPROVERS = ["Rachel Tan - Portfolio Manager", "Marcus Lee - Compliance"]

st.set_page_config(page_title="Fund commentary assistant", page_icon="📝", layout="wide")
st.markdown("""<style>
.draft {line-height:1.65; padding:14px 18px; border:1px solid rgba(128,128,128,.35); border-radius:8px;}
.draft .ok {background:rgba(46,125,79,.18); border-bottom:2px solid #2E7D4F; border-radius:3px; padding:0 2px;}
.draft .bad {background:rgba(176,58,46,.22); border-bottom:2px solid #B03A2E; border-radius:3px; padding:0 2px; font-weight:600;}
.draft .word-block {text-decoration: underline wavy #B03A2E; text-underline-offset:3px; font-weight:600;}
.draft .word-flag {text-decoration: underline wavy #C9A227; text-underline-offset:3px;}
</style>""", unsafe_allow_html=True)

ss = st.session_state
ss.setdefault("audit", [])
ss.setdefault("draft_text", "")
ss.setdefault("ai_text", "")
ss.setdefault("approved", None)


def log(actor, action, detail=""):
    ss.audit.append(dict(time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"), actor=actor, action=action, detail=detail))


def sections_to_text(sections):
    return "\n\n".join(f"{s['heading']}\n{s['text'].strip()}" for s in sections)


def text_to_sections(text):
    out = []
    for block in [b.strip() for b in text.split("\n\n") if b.strip()]:
        lines = block.split("\n", 1)
        out.append(dict(heading=lines[0].strip(), text=lines[1].strip() if len(lines) > 1 else ""))
    return out


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.title("📝 Fund commentary")
    st.caption("Prototype for Galilee Investment Management. **Fictional fund and figures.**")
    st.markdown("**How it works**\n1. Fund data + PM notes in\n2. AI writes the first draft\n3. Code checks every figure and the wording\n4. PM edits and signs off\n5. Factsheet text out, with audit trail")
    if get_api_key():
        st.success("AI drafting: ON")
    else:
        st.info("AI drafting: no key set. The sample fund uses a draft saved in advance; checks still run live.")
    if st.button("Start over"):
        for k in list(ss.keys()):
            del ss[k]
        st.rerun()

st.title("Monthly fund commentary")
st.caption("AI writes the first draft. Code checks every number against the fund data and flags risky wording. The portfolio manager signs off.")

tab1, tab2, tab3, tab4 = st.tabs(["1. Inputs", "2. Draft & checks", "3. Sign-off & factsheet", "Audit trail"])

# ---------------------------------------------------------------- 1. inputs
with tab1:
    c1, c2 = st.columns([3, 2])
    with c1:
        st.subheader("Fund data for the month")
        up = st.file_uploader("Use the sample fund, or upload another month's data (same JSON format)", type=["json"])
        if up:
            try:
                ss.data, ss.is_sample = json.loads(up.getvalue()), False
            except Exception as e:
                st.error(f"Could not read that file: {e}")
        if "data" not in ss:
            ss.data, ss.is_sample = SAMPLE_DATA, True
        d = ss.data
        st.markdown(f"**{d['fund_name']}** ({d.get('share_class', '')}) · {d['month']} · returns {d.get('basis', '')}, {d.get('currency', '')}"
                    + ("  \n:orange[Sample fund: fictional]" if ss.is_sample else ""))
        p = d["performance"]
        perf = pd.DataFrame({"Fund %": [p["fund_1m"], p["fund_3m"], p["fund_ytd"]],
                             "Benchmark %": [p["benchmark_1m"], p["benchmark_3m"], p["benchmark_ytd"]]},
                            index=["1 month", "3 months", "Year to date"])
        perf["Difference (pp)"] = (perf["Fund %"] - perf["Benchmark %"]).round(1)
        st.dataframe(perf, width="stretch")
        st.caption(f"Benchmark: {d['benchmark_name']}")
        a, b = st.columns(2)
        a.markdown("**Top holdings**")
        a.dataframe(pd.DataFrame(d["top_holdings"]).rename(columns={"name": "Holding", "weight_pct": "Weight %"}), hide_index=True, width="stretch")
        b.markdown("**Contributors / detractors**")
        b.dataframe(pd.DataFrame(d["contributors_bps"] + d["detractors_bps"]).rename(columns={"name": "Holding", "bps": "bps"}), hide_index=True, width="stretch")
    with c2:
        st.subheader("Portfolio manager's notes")
        notes = st.text_area("A few bullet points: what happened and what we did", SAMPLE_NOTES, height=260, key="notes")
        if st.button("✍️ Draft commentary with AI", type="primary"):
            with st.spinner("Drafting (usually 10-20 seconds)..."):
                sections, source, note, tech = draft(ss.data, notes, ss.is_sample)
            ss.source, ss.note, ss.tech, ss.approved = source, note, tech, None
            if sections:
                ss.draft_text = ss.ai_text = sections_to_text(sections)
                log("AI" if source.startswith("AI") else "System", "Draft created", source)
            else:
                ss.draft_text = ss.ai_text = ""
            st.success("Draft ready: open tab **2. Draft & checks**.")

# ---------------------------------------------------------------- 2. draft & checks
with tab2:
    if not ss.get("source"):
        st.info("Create a draft in tab 1 first.")
    else:
        st.caption(f"Draft source: **{ss.source}**")
        if ss.get("note"):
            st.info(ss.note, icon="ℹ️")
            if ss.get("tech"):
                with st.expander("Technical details"):
                    st.code(ss.tech, language=None)

        def insert_mistakes():
            t = ss.draft_text
            t = t.replace("-1.8%", "-1.6%", 1) if "-1.8%" in t else t.replace("1.8%", "1.6%", 1)
            ss.draft_text = t.rstrip() + " We are confident the Fund will continue to outperform."
            log("Tester", "Inserted 2 test mistakes", "wrong return figure; promise about future performance")

        left, right = st.columns([3, 2])
        res = checks.run_all(ss.draft_text, ss.data)
        with left:
            st.subheader("Draft (checked)")
            parts = []
            for block in [b for b in ss.draft_text.split("\n\n") if b.strip()]:
                head, _, body = block.strip().partition("\n")
                parts.append(f"<b>{html.escape(head)}</b><br>" + checks.highlight_html(body, checks.run_all(body, ss.data)))
            st.markdown('<div class="draft">' + "<br><br>".join(parts) + "</div>", unsafe_allow_html=True)
            st.caption("Green = figure matches the fund data · Red = figure not in the data · Wavy red = wording that must change · Wavy gold = wording to review. Hover for details.")
            st.text_area("Edit the draft here (checks re-run when you click outside the box)", key="draft_text", height=300)
            st.button("🧪 Test the checker: insert 2 mistakes", on_click=insert_mistakes,
                      help="Changes one return figure and adds a promise about future performance, to show the checks catching them.")
        with right:
            st.subheader("Checks")
            nums = res["numbers"]
            bad = [n for n in nums if not n["ok"]]
            if bad:
                st.error(f"**Figures: {len(nums) - len(bad)} of {len(nums)} match the fund data.** Not found: "
                         + ", ".join(f"`{n['text']}`" for n in bad))
            else:
                st.success(f"**Figures: all {len(nums)} match the fund data.**")
            with st.expander("See what each figure matched"):
                st.dataframe(pd.DataFrame([{"Figure": n["text"], "Matches": n["label"] or "❌ not in data"} for n in nums]),
                             hide_index=True, width="stretch")
            st.markdown("**Required content**")
            for r in res["required"]:
                st.markdown(("✅ " if r["ok"] else "❌ ") + r["label"])
            st.markdown("**Wording**")
            shown = [w for w in res["wording"] if w["severity"] != "info"]
            for w in shown:
                (st.error if w["severity"] == "block" else st.warning)(f"“{w['text']}”: {w['message']}")
            if not shown:
                st.success("No risky wording found.")
            if any(w["severity"] == "info" for w in res["wording"]):
                st.caption("Contains forward-looking views: covered by the standard disclaimer, which is added automatically.")

# ---------------------------------------------------------------- 3. sign-off
with tab3:
    if not ss.get("source") or not ss.draft_text:
        st.info("Create a draft in tab 1 first.")
    else:
        res = checks.run_all(ss.draft_text, ss.data)
        st.subheader("Sign-off")
        approver = st.selectbox("Approver", APPROVERS)
        comment = st.text_input("Comment (required if there are wording flags to review)")
        if st.button("✅ Approve for publication", type="primary"):
            if res["n_blocking"]:
                st.error(f"Cannot approve yet: {res['n_blocking']} issue(s) must be fixed first (see tab 2).")
            elif res["n_flags"] and not comment.strip():
                st.error("There are wording flags to review: add a comment explaining why the wording is acceptable.")
            else:
                edits = "edited by PM" if ss.draft_text.strip() != ss.ai_text.strip() else "no edits to the draft"
                ss.approved = dict(by=approver, at=datetime.now().strftime("%Y-%m-%d %H:%M"), comment=comment)
                log(approver.split(" - ")[0], "Approved for publication", f"{edits}; all {len(res['numbers'])} figures matched; {comment}")
        if ss.approved:
            d = ss.data
            p = d["performance"]
            secs = text_to_sections(ss.draft_text)
            st.success(f"Approved by {ss.approved['by']} at {ss.approved['at']}.")
            st.divider()
            st.markdown(f"### {d['fund_name']}: {d['month']} factsheet commentary")
            k = st.columns(4)
            k[0].metric("Fund, 1 month", f"{p['fund_1m']:+.1f}%", f"{p['fund_1m'] - p['benchmark_1m']:+.1f} pp vs benchmark")
            k[1].metric("Fund, YTD", f"{p['fund_ytd']:+.1f}%", f"{p['fund_ytd'] - p['benchmark_ytd']:+.1f} pp vs benchmark")
            k[2].metric("NAV per unit", f"S${d['fund_facts']['nav_per_unit']:.4f}")
            k[3].metric("Fund size", f"S${d['fund_facts']['aum_sgd_m']:.1f}m")
            for s_ in secs:
                st.markdown(f"**{s_['heading']}**  \n{s_['text']}")
            st.caption(RULES["disclaimer"])
            md = f"# {d['fund_name']}: {d['month']}\n\n" + "\n\n".join(f"**{s_['heading']}**\n\n{s_['text']}" for s_ in secs) \
                 + f"\n\n---\n*{RULES['disclaimer']}*\n\nApproved by {ss.approved['by']}, {ss.approved['at']}.\n"
            st.download_button("⬇️ Download commentary (Markdown)", md, file_name=f"commentary_{d['as_of']}.md")

# ---------------------------------------------------------------- audit
with tab4:
    st.subheader("Audit trail")
    st.caption("Who drafted, what was changed, who approved and when.")
    if ss.audit:
        st.dataframe(pd.DataFrame(ss.audit[::-1]), hide_index=True, width="stretch")
    else:
        st.info("Nothing yet.")
