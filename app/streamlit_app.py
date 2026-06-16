from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def _load_env() -> None:
    import os

    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if key and value and key not in os.environ:
            os.environ[key] = value


_load_env()


from trade_finance.bundles import list_bundles
from trade_finance.pipeline import run_all, run_pipeline
from trade_finance.run_context import runs_root

st.set_page_config(
    page_title="Intelligent Trade Finance",
    page_icon="\u26d3\ufe0f",
    layout="wide",
)

INK = "#11212d"
SLATE = "#2b3a44"
PAPER = "#f6f3ec"
GOLD = "#b5894a"
SEAL = "#7c2d2d"
MOSS = "#3f6b54"

DECISION_STYLE = {
    "HONOUR": (MOSS, "Honour payment"),
    "REFUSE": (SEAL, "Refuse \u2014 Art. 16 advice"),
    "REVIEW": (GOLD, "Manual review"),
    "FREEZE": (INK, "Processing freeze"),
}

SEVERITY_ORDER = ["CRITICAL", "MAJOR", "MINOR", "INFO"]
SEVERITY_COLOR = {
    "CRITICAL": "#5a1f1f",
    "MAJOR": SEAL,
    "MINOR": GOLD,
    "INFO": SLATE,
}

st.markdown(
    f"""
    <style>
    .stApp {{ background: {PAPER}; }}
    .tf-title {{
        font-family: 'Georgia', serif;
        font-size: 2.5rem;
        letter-spacing: -0.02em;
        color: {INK};
        margin-bottom: 0;
    }}
    .tf-sub {{
        font-family: 'Georgia', serif;
        font-style: italic;
        color: {SLATE};
        margin-top: 0.1rem;
        font-size: 1.05rem;
    }}
    .tf-rule {{ border: none; border-top: 2px solid {INK}; margin: 0.6rem 0 1.4rem 0; }}
    .tf-stamp {{
        display: inline-block;
        font-family: 'Georgia', serif;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        padding: 0.5rem 1.1rem;
        border: 3px solid;
        border-radius: 6px;
        font-size: 1.15rem;
    }}
    .tf-meta {{ font-family: 'Georgia', serif; color: {SLATE}; }}
    .tf-evidence {{ font-family: 'SFMono-Regular', Consolas, monospace; font-size: 0.82rem; color: {SLATE}; }}
    section[data-testid="stSidebar"] {{ background: {INK}; }}
    section[data-testid="stSidebar"] * {{ color: {PAPER} !important; }}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def _run_all_cached():
    rows = []
    for state in run_all():
        m = state["metrics"]
        d = state["decision"]
        rows.append(
            {
                "bundle": state["bundle"].bundle_id,
                "decision": d.action.value,
                "expected": state["bundle"].expected_decision or "",
                "risk": d.risk_score,
                "documents": m.documents_processed,
                "fields": m.fields_extracted,
                "confidence": m.mean_extraction_confidence,
                "low_conf": m.low_confidence_fields,
                "ucp_checks": m.ucp_checks_run,
                "comparisons": m.cross_doc_comparisons,
                "discrepancies": m.discrepancies_total,
                "major": m.discrepancies_major,
                "minor": m.discrepancies_minor,
                "sanctions_hits": m.sanctions_hits,
                "duration": m.duration_seconds,
                "throughput": m.throughput_docs_per_sec,
            }
        )
    return pd.DataFrame(rows)


def _stamp(action: str) -> None:
    color, label = DECISION_STYLE.get(action, (SLATE, action))
    st.markdown(
        f'<span class="tf-stamp" style="color:{color};border-color:{color};">{label}</span>',
        unsafe_allow_html=True,
    )


def _read_artifact(bundle_id: str, name: str) -> str:
    path = runs_root() / bundle_id / name
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


def header() -> None:
    st.markdown('<p class="tf-title">Intelligent Trade Finance</p>', unsafe_allow_html=True)
    st.markdown(
        '<p class="tf-sub">Multi-agent documentary-credit examination &amp; settlement routing</p>',
        unsafe_allow_html=True,
    )
    st.markdown('<hr class="tf-rule"/>', unsafe_allow_html=True)


def portfolio_view(df: pd.DataFrame) -> None:
    total = len(df)
    matched = int((df["decision"] == df["expected"]).sum())
    honoured = int((df["decision"] == "HONOUR").sum())
    flagged = int(df["decision"].isin(["REFUSE", "FREEZE", "REVIEW"]).sum())

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Bundles examined", total)
    c2.metric("Scenario match", f"{matched}/{total}")
    c3.metric("Honoured", honoured)
    c4.metric("Flagged", flagged)

    left, right = st.columns([1, 1])

    with left:
        st.subheader("Decision distribution")
        counts = df["decision"].value_counts().reindex(["HONOUR", "REVIEW", "REFUSE", "FREEZE"]).fillna(0)
        fig = go.Figure(
            go.Bar(
                x=counts.values,
                y=[DECISION_STYLE[k][1] for k in counts.index],
                orientation="h",
                marker_color=[DECISION_STYLE[k][0] for k in counts.index],
            )
        )
        fig.update_layout(
            height=300,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Georgia, serif", color=INK),
            margin=dict(l=10, r=10, t=10, b=10),
            xaxis_title="bundles",
        )
        st.plotly_chart(fig, use_container_width=True)

    with right:
        st.subheader("Discrepancy severity mix")
        sev = pd.DataFrame(
            {
                "severity": ["MAJOR", "MINOR"],
                "count": [int(df["major"].sum()), int(df["minor"].sum())],
            }
        )
        fig = px.pie(
            sev,
            names="severity",
            values="count",
            hole=0.55,
            color="severity",
            color_discrete_map=SEVERITY_COLOR,
        )
        fig.update_layout(
            height=300,
            paper_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Georgia, serif", color=INK),
            margin=dict(l=10, r=10, t=10, b=10),
        )
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("Extraction accuracy vs. examination risk")
    scatter = px.scatter(
        df,
        x="confidence",
        y="risk",
        size="fields",
        color="decision",
        hover_name="bundle",
        color_discrete_map={k: v[0] for k, v in DECISION_STYLE.items()},
        labels={"confidence": "mean extraction confidence", "risk": "risk score"},
    )
    scatter.update_layout(
        height=380,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Georgia, serif", color=INK),
        margin=dict(l=10, r=10, t=10, b=10),
    )
    st.plotly_chart(scatter, use_container_width=True)

    st.subheader("Throughput by bundle")
    tp = df.sort_values("throughput", ascending=False)
    fig = go.Figure(
        go.Bar(
            x=tp["bundle"],
            y=tp["throughput"],
            marker_color=GOLD,
        )
    )
    fig.update_layout(
        height=320,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Georgia, serif", color=INK),
        margin=dict(l=10, r=10, t=10, b=40),
        yaxis_title="documents / second",
    )
    fig.update_xaxes(tickangle=-35)
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Examination ledger")
    display = df[
        [
            "bundle",
            "decision",
            "expected",
            "risk",
            "documents",
            "fields",
            "confidence",
            "discrepancies",
            "sanctions_hits",
        ]
    ].copy()
    display["confidence"] = display["confidence"].map(lambda v: f"{v:.2f}")
    st.dataframe(display, use_container_width=True, hide_index=True)


def bundle_view(bundle_id: str) -> None:
    state = run_pipeline(bundle_id)
    decision = state["decision"]
    metrics = state["metrics"]

    top = st.columns([1, 2])
    with top[0]:
        _stamp(decision.action.value)
        st.markdown(
            f'<p class="tf-meta">Risk score <b>{decision.risk_score:.0f}/100</b><br/>'
            f'Sanctions clear: <b>{"yes" if decision.sanctions_clear else "no"}</b><br/>'
            f'Manual review: <b>{"yes" if decision.requires_manual_review else "no"}</b></p>',
            unsafe_allow_html=True,
        )
    with top[1]:
        st.markdown("**Rationale**")
        for line in decision.rationale:
            st.markdown(f"- {line}")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Documents", metrics.documents_processed)
    m2.metric("Fields", metrics.fields_extracted)
    m3.metric("Mean confidence", f"{metrics.mean_extraction_confidence:.2f}")
    m4.metric("Discrepancies", metrics.discrepancies_total)

    tabs = st.tabs(
        ["Discrepancies", "Extracted fields", "UCP 600", "Cross-doc match", "Sanctions", "SWIFT draft", "Audit log"]
    )

    with tabs[0]:
        if decision.discrepancies:
            for d in decision.discrepancies:
                color = SEVERITY_COLOR.get(d.severity.value, SLATE)
                st.markdown(
                    f'<span style="color:{color};font-weight:700;">[{d.severity.value}]</span> '
                    f"**{d.category}** \u2014 {d.description}",
                    unsafe_allow_html=True,
                )
                if d.rule_ref:
                    st.caption(f"Rule: {d.rule_ref} \u00b7 raised by {d.source_agent}")
                if d.recommendation:
                    st.caption(f"Recommendation: {d.recommendation}")
                for ev in d.evidence:
                    st.markdown(
                        f'<span class="tf-evidence">evidence \u2192 {ev.doc_id}:{ev.field} (p{ev.page})</span>',
                        unsafe_allow_html=True,
                    )
                st.divider()
        else:
            st.success("No discrepancies raised. Documents comply on their face.")

    with tabs[1]:
        for doc in state["documents"]:
            with st.expander(f"{doc.doc_type.value} \u2014 {doc.doc_id}", expanded=False):
                rows = [
                    {
                        "field": name,
                        "value": f.value,
                        "confidence": f"{f.confidence:.2f}",
                        "page": f.page,
                    }
                    for name, f in doc.fields.items()
                ]
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    with tabs[2]:
        st.write(f"Ruleset: {state['ucp'].ruleset} \u00b7 checks run: {len(state['ucp'].checks_run)}")
        st.caption(", ".join(state["ucp"].checks_run))
        for f in state["ucp"].findings:
            st.markdown(f"- **[{f.severity.value}]** {f.message}  \n  _{f.rule_ref}_")
        if not state["ucp"].findings:
            st.success("All UCP 600 checks passed.")

    with tabs[3]:
        comps = state["match"].comparisons
        if comps:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "field": c.field,
                            "documents": " / ".join(c.documents),
                            "values": " | ".join(c.values),
                            "score": f"{c.score:.0f}",
                            "matched": "yes" if c.matched else "no",
                        }
                        for c in comps
                    ]
                ),
                use_container_width=True,
                hide_index=True,
            )
        for f in state["match"].findings:
            st.markdown(f"- **[{f.severity.value}]** {f.message}")

    with tabs[4]:
        sanc = state["sanctions"]
        st.write(
            f"Parties screened: {len(sanc.screened_parties)} \u00b7 "
            f"vessels: {len(sanc.screened_vessels)} \u00b7 jurisdictions: {len(sanc.screened_jurisdictions)}"
        )
        if sanc.hits:
            for h in sanc.hits:
                st.markdown(
                    f"- **{h.list_name}** \u2014 {h.subject} ({h.subject_type}), "
                    f"score {h.match_score:.0f}: {h.evidence}"
                )
        else:
            st.success("No sanctions hits across screened entities.")
        if sanc.pep_matches:
            st.warning("PEP matches: " + ", ".join(sanc.pep_matches))
        if sanc.dual_use_flags:
            st.warning("Dual-use flags: " + ", ".join(sanc.dual_use_flags))

    with tabs[5]:
        st.code(_read_artifact(bundle_id, "swift_draft.txt") or "No SWIFT draft produced.", language="text")

    with tabs[6]:
        st.markdown(_read_artifact(bundle_id, "audit_log.md") or "No audit log found.")


def main() -> None:
    header()
    with st.sidebar:
        st.markdown("## Examination desk")
        view = st.radio("View", ["Portfolio dashboard", "Single bundle"], label_visibility="collapsed")
        st.markdown("---")
        st.markdown("Deterministic demo. Set `ANTHROPIC_API_KEY` to enable Claude-assisted reasoning.")

    if view == "Portfolio dashboard":
        df = _run_all_cached()
        portfolio_view(df)
    else:
        bundle_id = st.sidebar.selectbox("Bundle", list_bundles())
        bundle_view(bundle_id)


if __name__ == "__main__":
    main()
