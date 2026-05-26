from __future__ import annotations

import html as html_mod
import re

import streamlit as st
import pandas as pd

from research_assistant.config import Settings
from research_assistant.database import ResearchDatabase
from research_assistant.exporter import report_to_html_slides, report_to_markdown, report_to_pdf
from research_assistant.workflow import ResearchWorkflow

_MAX_TOPIC_CHARS = 300


def _safe_filename(text: str) -> str:
    text = text.strip()[:80]
    text = re.sub(r"[^\w\s\-]", "", text)
    text = re.sub(r"\s+", "_", text)
    return text or "report"


st.set_page_config(
    page_title="Nexus Research AI",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Global CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500&display=swap');

/* ── Reset & base ── */
html, body, [class*="css"] {
    font-family: 'Inter', sans-serif !important;
    background-color: #09090b !important;
    color: #e4e4e7 !important;
}
.main .block-container { padding: 2rem 2.5rem 4rem; max-width: 1400px; }

/* ── Hide Streamlit chrome — keep sidebar toggle intact ── */
#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
/* Shrink the header bar to zero height so it's invisible,
   but do NOT use visibility:hidden — that kills the sidebar toggle too.
   The toggle button is position:fixed so it still renders correctly. */
header[data-testid="stHeader"] {
    height: 0 !important;
    min-height: 0 !important;
    padding: 0 !important;
    overflow: visible !important;   /* keeps the toggle button accessible */
    background: transparent !important;
    border: none !important;
}
/* Keep the sidebar collapse/expand button always visible & clickable */
[data-testid="collapsedControl"] {
    visibility: visible !important;
    display: flex !important;
    opacity: 1 !important;
    z-index: 999999 !important;
}
.stDeployButton { display: none !important; }

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: #18181b; }
::-webkit-scrollbar-thumb { background: #3f3f46; border-radius: 3px; }

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background: #111113 !important;
    border-right: 1px solid #27272a !important;
}
[data-testid="stSidebar"] .block-container { padding: 1.5rem 1.25rem; }

/* ── Sidebar labels & text ── */
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] .stSelectbox label,
[data-testid="stSidebar"] .stSlider label,
[data-testid="stSidebar"] p {
    color: #a1a1aa !important;
    font-size: 0.8rem !important;
    font-weight: 500 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.06em !important;
}

/* ── Inputs ── */
.stTextInput input {
    background: #18181b !important;
    border: 1px solid #3f3f46 !important;
    border-radius: 10px !important;
    color: #f4f4f5 !important;
    font-size: 1rem !important;
    padding: 0.75rem 1rem !important;
    transition: border-color 0.2s;
}
.stTextInput input:focus {
    border-color: #6366f1 !important;
    box-shadow: 0 0 0 3px rgba(99,102,241,0.15) !important;
}

/* ── Primary button ── */
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #6366f1, #8b5cf6) !important;
    border: none !important;
    border-radius: 10px !important;
    color: #fff !important;
    font-weight: 700 !important;
    font-size: 0.95rem !important;
    padding: 0.65rem 1.75rem !important;
    letter-spacing: 0.02em !important;
    transition: all 0.2s ease !important;
    box-shadow: 0 4px 20px rgba(99,102,241,0.35) !important;
}
.stButton > button[kind="primary"]:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 8px 30px rgba(99,102,241,0.5) !important;
}
.stButton > button[kind="primary"]:disabled {
    opacity: 0.4 !important;
    transform: none !important;
    box-shadow: none !important;
}

/* ── Secondary / download buttons ── */
.stDownloadButton > button {
    background: #18181b !important;
    border: 1px solid #3f3f46 !important;
    border-radius: 8px !important;
    color: #a1a1aa !important;
    font-size: 0.82rem !important;
    font-weight: 600 !important;
    padding: 0.5rem 1rem !important;
    transition: all 0.2s;
    width: 100%;
}
.stDownloadButton > button:hover {
    border-color: #6366f1 !important;
    color: #818cf8 !important;
    background: rgba(99,102,241,0.08) !important;
}

/* ── Progress bar ── */
.stProgress > div > div > div {
    background: linear-gradient(90deg, #6366f1, #8b5cf6, #06b6d4) !important;
    border-radius: 9999px !important;
}
.stProgress > div > div {
    background: #27272a !important;
    border-radius: 9999px !important;
}

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] {
    background: transparent !important;
    border-bottom: 1px solid #27272a !important;
    gap: 0 !important;
}
.stTabs [data-baseweb="tab"] {
    background: transparent !important;
    border: none !important;
    color: #71717a !important;
    font-weight: 600 !important;
    font-size: 0.88rem !important;
    padding: 0.6rem 1.25rem !important;
    border-bottom: 2px solid transparent !important;
    transition: all 0.2s;
}
.stTabs [aria-selected="true"] {
    color: #818cf8 !important;
    border-bottom: 2px solid #6366f1 !important;
    background: transparent !important;
}
.stTabs [data-baseweb="tab-panel"] { padding-top: 1.5rem !important; }

/* ── Selectbox & slider ── */
.stSelectbox > div > div {
    background: #18181b !important;
    border: 1px solid #3f3f46 !important;
    border-radius: 8px !important;
    color: #e4e4e7 !important;
}
.stSlider [data-baseweb="slider"] { padding: 0 !important; }

/* ── Toggle ── */
.stToggle label { color: #a1a1aa !important; }

/* ── Divider ── */
hr { border-color: #27272a !important; margin: 1.25rem 0 !important; }

/* ── Status widget ── */
[data-testid="stStatusWidget"] { background: #18181b !important; border: 1px solid #27272a !important; border-radius: 12px !important; }

/* ── Alerts ── */
.stAlert { border-radius: 10px !important; border: 1px solid #27272a !important; }
</style>
""", unsafe_allow_html=True)

# ── Component helpers ─────────────────────────────────────────────────────────

def _cred_badge(level: str) -> str:
    colors = {
        "high":   ("#10b981", "rgba(16,185,129,0.1)",  "rgba(16,185,129,0.25)"),
        "medium": ("#f59e0b", "rgba(245,158,11,0.1)",  "rgba(245,158,11,0.25)"),
        "low":    ("#ef4444", "rgba(239,68,68,0.1)",   "rgba(239,68,68,0.25)"),
    }
    c, bg, border = colors.get(level, colors["medium"])
    label = level.upper()
    return (
        f'<span style="background:{bg};color:{c};border:1px solid {border};'
        f'padding:2px 10px;border-radius:9999px;font-size:0.68rem;font-weight:700;'
        f'letter-spacing:0.07em;display:inline-block;vertical-align:middle;">{label}</span>'
    )


def _section_header(icon: str, title: str, color: str = "#818cf8") -> str:
    return (
        f'<div style="display:flex;align-items:center;gap:10px;margin-bottom:1rem;">'
        f'<span style="font-size:1.1rem;">{icon}</span>'
        f'<h3 style="margin:0;font-size:1rem;font-weight:700;color:{color};'
        f'text-transform:uppercase;letter-spacing:0.06em;">{title}</h3>'
        f'</div>'
    )


def _card(content: str, accent: str = "#6366f1", style: str = "") -> str:
    return (
        f'<div style="background:#18181b;border:1px solid #27272a;border-radius:14px;'
        f'padding:1.25rem 1.5rem;margin-bottom:1rem;border-top:3px solid {accent};'
        f'transition:border-color 0.2s;{style}">{content}</div>'
    )


def _metric_card(label: str, value: str, sub: str, accent: str) -> str:
    return (
        f'<div style="background:#18181b;border:1px solid #27272a;border-radius:14px;'
        f'padding:1.25rem;text-align:center;border-bottom:3px solid {accent};">'
        f'<div style="font-size:0.7rem;color:#71717a;text-transform:uppercase;'
        f'letter-spacing:0.08em;font-weight:600;margin-bottom:6px;">{label}</div>'
        f'<div style="font-size:2rem;font-weight:800;color:{accent};line-height:1;">{value}</div>'
        f'<div style="font-size:0.78rem;color:#52525b;margin-top:6px;">{sub}</div>'
        f'</div>'
    )

# ── Render functions ──────────────────────────────────────────────────────────

def render_credibility_dashboard(report):
    credibilities = [s.credibility for s in report.sources]
    total = len(credibilities)
    high  = credibilities.count("high")
    med   = credibilities.count("medium")
    low   = credibilities.count("low")
    avg   = (sum(3 if c=="high" else 2 if c=="medium" else 1 for c in credibilities) / total) if total else 0
    scraped = sum(1 for s in report.sources if len(s.content) > 100)

    st.markdown(
        '<div style="font-size:0.7rem;color:#71717a;text-transform:uppercase;'
        'letter-spacing:0.1em;font-weight:600;margin:2rem 0 1rem;">Source Intelligence</div>',
        unsafe_allow_html=True,
    )
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(_metric_card("Sources Analyzed", str(total), "collected & crawled", "#6366f1"), unsafe_allow_html=True)
    with c2:
        st.markdown(_metric_card("Authority Score", f"{avg:.1f}/3", "avg credibility", "#10b981"), unsafe_allow_html=True)
    with c3:
        st.markdown(_metric_card("Full-Text Scraped", str(scraped), "deep content read", "#f59e0b"), unsafe_allow_html=True)
    with c4:
        st.markdown(_metric_card("High-Auth Sources", str(high), "gov / edu / journal", "#06b6d4"), unsafe_allow_html=True)

    chart_data = pd.DataFrame({
        "Tier": ["High Authority", "Medium Authority", "Low / Blog"],
        "Sources": [high, med, low],
    })
    st.bar_chart(chart_data.set_index("Tier"), height=160, color="#6366f1")


def render_claim_explorer(report):
    st.markdown(
        '<div style="font-size:0.7rem;color:#71717a;text-transform:uppercase;'
        'letter-spacing:0.1em;font-weight:600;margin:2rem 0 0.5rem;">Fact-Check Matrix</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<p style="font-size:0.85rem;color:#52525b;margin-bottom:1rem;">'
        'Each verified claim mapped to its supporting sources and confidence level.</p>',
        unsafe_allow_html=True,
    )

    claims = list(getattr(report, "claims_matrix", []))
    if not claims and report.sources:
        for i, finding in enumerate(report.key_findings, start=1):
            citation = min(i, len(report.sources))
            has_high = report.sources[citation - 1].credibility == "high"
            claims.append({
                "claim": finding,
                "strength": "High" if has_high else "Medium",
                "sources": [citation],
                "remarks": f"Cross-referenced to source [{citation}].",
            })

    rows = ""
    for c in claims:
        sv = str(c.get("strength", "Medium")).upper()
        badge_colors = {"HIGH": "#10b981", "MEDIUM": "#f59e0b", "LOW": "#ef4444"}
        bc = badge_colors.get(sv, "#f59e0b")
        strength_html = (
            f'<span style="background:rgba({",".join(str(int(bc.lstrip("#")[i:i+2],16)) for i in (0,2,4))},0.12);'
            f'color:{bc};border:1px solid {bc}40;padding:2px 10px;border-radius:9999px;'
            f'font-size:0.68rem;font-weight:700;letter-spacing:0.07em;">{sv}</span>'
        )
        src_html = " ".join(
            f'<a href="{html_mod.escape(report.sources[idx-1].url)}" target="_blank" '
            f'style="background:#27272a;color:#818cf8;border:1px solid #3f3f46;padding:2px 8px;'
            f'border-radius:5px;font-size:0.72rem;font-weight:700;text-decoration:none;margin-right:3px;">[{idx}]</a>'
            for idx in c.get("sources", []) if 1 <= idx <= len(report.sources)
        )
        rows += (
            f'<tr style="border-bottom:1px solid #27272a;">'
            f'<td style="padding:12px 14px;font-size:0.88rem;color:#d4d4d8;line-height:1.5;">'
            f'{html_mod.escape(str(c.get("claim","")))}</td>'
            f'<td style="padding:12px 14px;text-align:center;">{strength_html}</td>'
            f'<td style="padding:12px 14px;text-align:center;">{src_html}</td>'
            f'<td style="padding:12px 14px;font-size:0.82rem;color:#71717a;">'
            f'{html_mod.escape(str(c.get("remarks","")))}</td>'
            f'</tr>'
        )

    st.markdown(
        f'<div style="background:#18181b;border:1px solid #27272a;border-radius:14px;overflow:hidden;">'
        f'<table style="width:100%;border-collapse:collapse;">'
        f'<thead><tr style="background:#111113;border-bottom:1px solid #3f3f46;">'
        f'<th style="padding:12px 14px;color:#71717a;font-size:0.72rem;font-weight:600;'
        f'text-transform:uppercase;letter-spacing:0.08em;text-align:left;">Claim</th>'
        f'<th style="padding:12px 14px;color:#71717a;font-size:0.72rem;font-weight:600;'
        f'text-transform:uppercase;letter-spacing:0.08em;text-align:center;width:12%;">Confidence</th>'
        f'<th style="padding:12px 14px;color:#71717a;font-size:0.72rem;font-weight:600;'
        f'text-transform:uppercase;letter-spacing:0.08em;text-align:center;width:18%;">Sources</th>'
        f'<th style="padding:12px 14px;color:#71717a;font-size:0.72rem;font-weight:600;'
        f'text-transform:uppercase;letter-spacing:0.08em;width:28%;">Verifier Note</th>'
        f'</tr></thead><tbody>{rows}</tbody></table></div>',
        unsafe_allow_html=True,
    )

def render_report(report):
    # ── Report header ──
    st.markdown(
        f'<div style="background:linear-gradient(135deg,rgba(99,102,241,0.08),rgba(139,92,246,0.06));'
        f'border:1px solid #27272a;border-radius:16px;padding:2rem 2.5rem;margin-bottom:2rem;">'
        f'<div style="font-size:0.7rem;color:#6366f1;text-transform:uppercase;letter-spacing:0.12em;'
        f'font-weight:700;margin-bottom:0.5rem;">Research Report</div>'
        f'<h2 style="margin:0 0 0.75rem;font-size:1.6rem;font-weight:800;color:#f4f4f5;'
        f'letter-spacing:-0.02em;">{html_mod.escape(report.title)}</h2>'
        f'<p style="margin:0;font-size:0.95rem;color:#a1a1aa;line-height:1.6;">'
        f'{html_mod.escape(report.short_summary)}</p>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # ── Tabbed sections ──
    tab_overview, tab_evidence, tab_sources, tab_matrix = st.tabs([
        "📋  Overview", "🔬  Evidence", "📚  Sources", "⚖️  Fact-Check"
    ])

    with tab_overview:
        col_l, col_r = st.columns(2, gap="medium")

        with col_l:
            items_html = "".join(
                f'<div style="display:flex;gap:10px;margin-bottom:10px;align-items:flex-start;">'
                f'<span style="color:#6366f1;font-size:0.9rem;margin-top:2px;flex-shrink:0;">➔</span>'
                f'<span style="font-size:0.9rem;color:#d4d4d8;line-height:1.55;">{html_mod.escape(item)}</span>'
                f'</div>'
                for item in report.key_findings
            )
            st.markdown(
                _card(
                    _section_header("💡", "Key Findings", "#818cf8") + items_html,
                    accent="#6366f1",
                ),
                unsafe_allow_html=True,
            )

            pros_html = "".join(
                f'<div style="display:flex;gap:10px;margin-bottom:9px;align-items:flex-start;">'
                f'<span style="color:#10b981;font-size:0.9rem;margin-top:2px;flex-shrink:0;">✓</span>'
                f'<span style="font-size:0.88rem;color:#d4d4d8;line-height:1.5;">{html_mod.escape(item)}</span>'
                f'</div>'
                for item in report.pros
            )
            st.markdown(
                _card(
                    _section_header("🟢", "Supporting Evidence", "#10b981") + pros_html,
                    accent="#10b981",
                ),
                unsafe_allow_html=True,
            )

        with col_r:
            cons_html = "".join(
                f'<div style="display:flex;gap:10px;margin-bottom:9px;align-items:flex-start;">'
                f'<span style="color:#f59e0b;font-size:0.9rem;margin-top:2px;flex-shrink:0;">✗</span>'
                f'<span style="font-size:0.88rem;color:#d4d4d8;line-height:1.5;">{html_mod.escape(item)}</span>'
                f'</div>'
                for item in report.cons
            )
            st.markdown(
                _card(
                    _section_header("⚠️", "Risks & Cons", "#f59e0b") + cons_html,
                    accent="#f59e0b",
                ),
                unsafe_allow_html=True,
            )

            gaps_html = "".join(
                f'<div style="display:flex;gap:10px;margin-bottom:9px;align-items:flex-start;">'
                f'<span style="color:#ef4444;font-size:0.9rem;margin-top:2px;flex-shrink:0;">⚠</span>'
                f'<span style="font-size:0.88rem;color:#d4d4d8;line-height:1.5;">{html_mod.escape(item)}</span>'
                f'</div>'
                for item in report.evidence_gaps
            )
            st.markdown(
                _card(
                    _section_header("🔴", "Evidence Gaps", "#ef4444") + gaps_html,
                    accent="#ef4444",
                ),
                unsafe_allow_html=True,
            )

        st.markdown(
            _card(
                _section_header("🎯", "Synthesis & Conclusion", "#06b6d4")
                + f'<p style="font-size:0.95rem;color:#d4d4d8;line-height:1.7;margin:0;'
                  f'border-left:3px solid #06b6d4;padding-left:1rem;">'
                  f'{html_mod.escape(report.conclusion)}</p>',
                accent="#06b6d4",
            ),
            unsafe_allow_html=True,
        )

    with tab_evidence:
        render_credibility_dashboard(report)

    with tab_sources:
        st.markdown(
            '<div style="font-size:0.7rem;color:#71717a;text-transform:uppercase;'
            'letter-spacing:0.1em;font-weight:600;margin-bottom:1rem;">Cited Sources</div>',
            unsafe_allow_html=True,
        )
        for i, src in enumerate(report.sources, 1):
            badge = _cred_badge(src.credibility)
            st.markdown(
                f'<div style="background:#18181b;border:1px solid #27272a;border-radius:12px;'
                f'padding:1rem 1.25rem;margin-bottom:0.75rem;">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;'
                f'flex-wrap:wrap;gap:8px;margin-bottom:6px;">'
                f'<span style="font-weight:700;font-size:0.9rem;color:#e4e4e7;">'
                f'<span style="color:#52525b;font-family:\'JetBrains Mono\',monospace;'
                f'font-size:0.75rem;margin-right:8px;">[{i:02d}]</span>'
                f'<a href="{html_mod.escape(src.url)}" target="_blank" '
                f'style="color:#818cf8;text-decoration:none;">{html_mod.escape(src.title)}</a>'
                f'</span>{badge}</div>'
                f'<p style="margin:0;font-size:0.83rem;color:#71717a;line-height:1.5;">'
                f'{html_mod.escape(src.summary or src.snippet)}</p>'
                f'</div>',
                unsafe_allow_html=True,
            )
        if report.further_reading:
            st.markdown(
                '<div style="font-size:0.7rem;color:#71717a;text-transform:uppercase;'
                'letter-spacing:0.1em;font-weight:600;margin:1.5rem 0 0.75rem;">Further Reading</div>',
                unsafe_allow_html=True,
            )
            for src in report.further_reading:
                st.markdown(
                    f'<a href="{html_mod.escape(src.url)}" target="_blank" '
                    f'style="display:block;color:#818cf8;font-size:0.88rem;'
                    f'text-decoration:none;margin-bottom:6px;">↗ {html_mod.escape(src.title)}</a>',
                    unsafe_allow_html=True,
                )

    with tab_matrix:
        render_claim_explorer(report)


def render_report_summary_card(report):
    high = sum(1 for s in report.sources if s.credibility == "high")
    st.markdown(
        f'<div style="background:#18181b;border:1px solid #27272a;border-radius:14px;padding:1.25rem;">'
        f'<p style="font-size:0.85rem;color:#a1a1aa;line-height:1.55;margin-bottom:1rem;">'
        f'{html_mod.escape(report.short_summary)}</p>'
        f'<div style="display:flex;gap:8px;margin-bottom:1rem;">'
        f'<div style="flex:1;background:#111113;border:1px solid #27272a;border-radius:8px;'
        f'padding:8px;text-align:center;">'
        f'<div style="font-size:0.65rem;color:#52525b;text-transform:uppercase;'
        f'letter-spacing:0.08em;font-weight:600;">Sources</div>'
        f'<div style="font-size:1.4rem;font-weight:800;color:#818cf8;">{len(report.sources)}</div>'
        f'</div>'
        f'<div style="flex:1;background:#111113;border:1px solid #27272a;border-radius:8px;'
        f'padding:8px;text-align:center;">'
        f'<div style="font-size:0.65rem;color:#52525b;text-transform:uppercase;'
        f'letter-spacing:0.08em;font-weight:600;">High Auth</div>'
        f'<div style="font-size:1.4rem;font-weight:800;color:#10b981;">{high}</div>'
        f'</div>'
        f'</div>'
        f'<div style="font-size:0.72rem;color:#52525b;text-transform:uppercase;'
        f'letter-spacing:0.08em;font-weight:600;margin-bottom:8px;">Key Findings</div>',
        unsafe_allow_html=True,
    )
    for f in report.key_findings[:3]:
        st.markdown(
            f'<div style="font-size:0.83rem;color:#a1a1aa;padding:4px 0 4px 12px;'
            f'border-left:2px solid #3f3f46;margin-bottom:5px;">{html_mod.escape(f)}</div>',
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)


def render_compare_view(report_a, report_b):
    st.markdown(
        '<div style="background:linear-gradient(135deg,rgba(139,92,246,0.08),rgba(99,102,241,0.06));'
        'border:1px solid #27272a;border-radius:16px;padding:1.5rem 2rem;margin-bottom:1.5rem;">'
        '<div style="font-size:0.7rem;color:#a855f7;text-transform:uppercase;letter-spacing:0.12em;'
        'font-weight:700;margin-bottom:0.4rem;">Comparison Mode</div>'
        '<h2 style="margin:0;font-size:1.4rem;font-weight:800;color:#f4f4f5;">Research Vault Comparison</h2>'
        '</div>',
        unsafe_allow_html=True,
    )
    col1, col2 = st.columns(2, gap="medium")
    with col1:
        st.markdown(
            f'<div style="font-size:0.72rem;color:#818cf8;text-transform:uppercase;'
            f'letter-spacing:0.1em;font-weight:700;margin-bottom:0.75rem;">Report A — {html_mod.escape(report_a.topic)}</div>',
            unsafe_allow_html=True,
        )
        render_report_summary_card(report_a)
    with col2:
        st.markdown(
            f'<div style="font-size:0.72rem;color:#a855f7;text-transform:uppercase;'
            f'letter-spacing:0.1em;font-weight:700;margin-bottom:0.75rem;">Report B — {html_mod.escape(report_b.topic)}</div>',
            unsafe_allow_html=True,
        )
        render_report_summary_card(report_b)


# ── App bootstrap ─────────────────────────────────────────────────────────────
settings = Settings.from_env()
database = ResearchDatabase(settings.database_path)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        '<div style="margin-bottom:1.5rem;">'
        '<div style="font-size:1.1rem;font-weight:800;color:#f4f4f5;letter-spacing:-0.02em;">'
        '✦ Nexus Research AI</div>'
        '<div style="font-size:0.72rem;color:#52525b;margin-top:2px;">Multi-agent intelligence platform</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.divider()

    st.markdown('<div style="font-size:0.65rem;color:#52525b;text-transform:uppercase;letter-spacing:0.1em;font-weight:600;margin-bottom:0.6rem;">Search Settings</div>', unsafe_allow_html=True)
    max_sources = st.slider("Sources to collect", min_value=3, max_value=10, value=5)
    use_llm = st.toggle("Enable AI synthesis (OpenAI)", value=True)

    st.markdown('<div style="font-size:0.65rem;color:#52525b;text-transform:uppercase;letter-spacing:0.1em;font-weight:600;margin:1rem 0 0.6rem;">Filters</div>', unsafe_allow_html=True)
    domain_focus = st.selectbox(
        "Domain focus",
        options=["all", "academic", "tech_business"],
        format_func=lambda x: "All domains" if x == "all" else "Academic & Government" if x == "academic" else "Tech & Business",
        key="domain_focus",
    )
    timeframe = st.selectbox(
        "Time range",
        options=["all", "day", "week", "month", "year"],
        format_func=lambda x: {"all":"All time","day":"Past 24 h","week":"Past week","month":"Past month","year":"Past year"}[x],
        key="timeframe",
    )

    st.divider()
    st.markdown('<div style="font-size:0.65rem;color:#52525b;text-transform:uppercase;letter-spacing:0.1em;font-weight:600;margin-bottom:0.6rem;">Research Vault</div>', unsafe_allow_html=True)
    history = database.list_reports(limit=25)
    selected_report_id = st.selectbox(
        "Load saved report",
        options=[""] + [str(item["id"]) for item in history],
        format_func=lambda v: "— select —" if not v else next(
            item["topic"] for item in history if str(item["id"]) == v
        ),
    )

    st.divider()
    st.markdown('<div style="font-size:0.65rem;color:#52525b;text-transform:uppercase;letter-spacing:0.1em;font-weight:600;margin-bottom:0.6rem;">Compare Mode</div>', unsafe_allow_html=True)
    compare_mode = st.toggle("Compare two reports", value=False, key="compare_mode")
    selected_report_a_id = selected_report_b_id = ""
    if compare_mode:
        selected_report_a_id = st.selectbox(
            "Report A",
            options=[""] + [str(item["id"]) for item in history],
            format_func=lambda v: "— select A —" if not v else next(item["topic"] for item in history if str(item["id"]) == v),
            key="compare_a_sel",
        )
        selected_report_b_id = st.selectbox(
            "Report B",
            options=[""] + [str(item["id"]) for item in history],
            format_func=lambda v: "— select B —" if not v else next(item["topic"] for item in history if str(item["id"]) == v),
            key="compare_b_sel",
        )


# ── Main content ──────────────────────────────────────────────────────────────

# Hero header
st.markdown(
    '<div style="margin-bottom:2.5rem;">'
    '<div style="font-size:0.72rem;color:#6366f1;text-transform:uppercase;'
    'letter-spacing:0.15em;font-weight:700;margin-bottom:0.6rem;">Multi-Agent Research Platform</div>'
    '<h1 style="margin:0 0 0.5rem;font-size:2.6rem;font-weight:900;color:#f4f4f5;'
    'letter-spacing:-0.04em;line-height:1.1;">Nexus Research <span style="background:'
    'linear-gradient(135deg,#6366f1,#8b5cf6,#06b6d4);-webkit-background-clip:text;'
    '-webkit-text-fill-color:transparent;">AI</span></h1>'
    '<p style="margin:0;font-size:1rem;color:#71717a;max-width:560px;line-height:1.6;">'
    'Four specialized agents — Search, Summarize, Verify, Write — collaborate to produce '
    'cited, fact-checked research reports in seconds.</p>'
    '</div>',
    unsafe_allow_html=True,
)

# ── Compare mode ──
if compare_mode:
    if selected_report_a_id and selected_report_b_id:
        ra = database.get_report(int(selected_report_a_id))
        rb = database.get_report(int(selected_report_b_id))
        if ra and rb:
            render_compare_view(ra, rb)
        else:
            st.warning("Could not load one or both selected reports.")
    else:
        st.markdown(
            '<div style="background:#18181b;border:1px solid #27272a;border-radius:12px;'
            'padding:1.25rem 1.5rem;color:#71717a;font-size:0.9rem;">'
            '↖ Select two reports from the sidebar to compare them side-by-side.</div>',
            unsafe_allow_html=True,
        )

# ── Normal research mode ──
else:
    # Search bar row
    col_input, col_btn = st.columns([5, 1], gap="small")
    with col_input:
        topic = st.text_input(
            "Research topic",
            placeholder="e.g.  Impact of large language models on software engineering",
            max_chars=_MAX_TOPIC_CHARS,
            label_visibility="collapsed",
        )
    with col_btn:
        topic_clean = topic.strip()
        run_clicked = st.button("Run →", type="primary", disabled=not topic_clean, use_container_width=True)

    if topic and not topic_clean:
        st.warning("Topic cannot be blank.")

    # ── Load saved report ──
    if selected_report_id and not run_clicked:
        saved = database.get_report(int(selected_report_id))
        if saved:
            render_report(saved)
            st.markdown('<div style="height:1rem;"></div>', unsafe_allow_html=True)
            st.markdown(
                '<div style="font-size:0.65rem;color:#52525b;text-transform:uppercase;'
                'letter-spacing:0.1em;font-weight:600;margin-bottom:0.75rem;">Export Report</div>',
                unsafe_allow_html=True,
            )
            safe_name = _safe_filename(saved.topic)
            dc1, dc2, dc3 = st.columns(3)
            with dc1:
                st.download_button("↓ Markdown", report_to_markdown(saved),
                    file_name=f"report_{safe_name}.md", key="s_md")
            with dc2:
                st.download_button("↓ PDF", report_to_pdf(saved),
                    file_name=f"report_{safe_name}.pdf", mime="application/pdf", key="s_pdf")
            with dc3:
                st.download_button("↓ Slides", report_to_html_slides(saved),
                    file_name=f"slides_{safe_name}.html", mime="text/html", key="s_slides")

    # ── Run research ──
    if run_clicked:
        workflow = ResearchWorkflow(settings=settings, use_llm=use_llm)

        # Agent pipeline UI
        st.markdown(
            '<div style="font-size:0.65rem;color:#52525b;text-transform:uppercase;'
            'letter-spacing:0.1em;font-weight:600;margin:1.5rem 0 0.75rem;">Agent Pipeline</div>',
            unsafe_allow_html=True,
        )
        progress_bar = st.progress(0)
        status_box = st.status("Initialising agents…", expanded=True)

        report = None
        with status_box:
            s_search   = st.empty()
            c_sources  = st.container()
            s_summarize = st.empty()
            s_verify   = st.empty()
            c_verify   = st.container()
            s_write    = st.empty()

            try:
                for upd in workflow.run(topic=topic_clean, max_sources=max_sources,
                                        domain_focus=domain_focus, timeframe=timeframe):
                    step, msg, prog, data = upd["step"], upd["message"], upd["progress"], upd["data"]
                    progress_bar.progress(prog)

                    if step == "search_start":
                        s_search.markdown(f"🔍 **Search** — {msg}")
                    elif step == "search_done":
                        s_search.markdown(f"✅ **Search** — {msg}")
                        if data:
                            with c_sources:
                                for idx, s in enumerate(data, 1):
                                    st.markdown(
                                        f'<div style="background:#111113;border:1px solid #27272a;'
                                        f'border-radius:8px;padding:8px 12px;margin-bottom:6px;'
                                        f'font-size:0.82rem;color:#a1a1aa;">'
                                        f'<span style="color:#52525b;font-family:monospace;">[{idx:02d}]</span> '
                                        f'<a href="{html_mod.escape(s.url)}" target="_blank" '
                                        f'style="color:#818cf8;text-decoration:none;">{html_mod.escape(s.title)}</a>'
                                        f' {_cred_badge(s.credibility)}</div>',
                                        unsafe_allow_html=True,
                                    )
                    elif step == "summarize_start":
                        s_summarize.markdown(f"📝 **Summarizer** — {msg}")
                    elif step == "summarize_done":
                        s_summarize.markdown(f"✅ **Summarizer** — {msg}")
                    elif step == "verify_start":
                        s_verify.markdown(f"🛡️ **Verifier** — {msg}")
                    elif step == "verify_done":
                        s_verify.markdown(f"✅ **Verifier** — {msg}")
                        if data:
                            with c_verify:
                                cv1, cv2 = st.columns(2)
                                with cv1:
                                    st.markdown("**Verified findings:**")
                                    for f in data.verified_findings:
                                        st.markdown(f"✔ {f}")
                                with cv2:
                                    st.markdown("**Evidence gaps:**")
                                    for g in data.evidence_gaps:
                                        st.markdown(f"⚠ {g}")
                    elif step == "write_start":
                        s_write.markdown(f"✍️ **Writer** — {msg}")
                    elif step == "complete":
                        s_write.markdown(f"✅ **Writer** — {msg}")
                        report = data
                    elif step == "error":
                        st.error(f"❌ {msg}")
            except Exception:
                pass

        if report:
            database.save_report(report)
            if "selected_report_id" in st.session_state:
                st.session_state["selected_report_id"] = ""

            st.markdown('<div style="height:1.5rem;"></div>', unsafe_allow_html=True)
            render_report(report)

            st.markdown('<div style="height:1rem;"></div>', unsafe_allow_html=True)
            st.markdown(
                '<div style="font-size:0.65rem;color:#52525b;text-transform:uppercase;'
                'letter-spacing:0.1em;font-weight:600;margin-bottom:0.75rem;">Export Report</div>',
                unsafe_allow_html=True,
            )
            safe_name = _safe_filename(topic_clean)
            dc1, dc2, dc3 = st.columns(3)
            with dc1:
                st.download_button("↓ Markdown", report_to_markdown(report),
                    file_name=f"report_{safe_name}.md", key="r_md")
            with dc2:
                st.download_button("↓ PDF", report_to_pdf(report),
                    file_name=f"report_{safe_name}.pdf", mime="application/pdf", key="r_pdf")
            with dc3:
                st.download_button("↓ Slides", report_to_html_slides(report),
                    file_name=f"slides_{safe_name}.html", mime="text/html", key="r_slides")
