"""
app/views/overview.py
Energy Market Intelligence Platform - Executive Landing Page & Platform Overview.

Provides a confident value statement on what manual research this platform replaces,
executive portfolio summary KPIs, navigation to deep-dive modules, and honest disclosures
on production readiness vs prototype scope.
"""

import streamlit as st
import pandas as pd
import sys
import os

from app.utils.db import query, get_latest_snapshot_date, snapshot_health
from app.utils.theme import (
    inject_custom_css,
    render_kpi_card,
    render_html,
    COLOR_PRIMARY,
    COLOR_SECONDARY,
    COLOR_SUCCESS,
    COLOR_WARNING,
    COLOR_BORDER
)


def render_overview():
    inject_custom_css()
    
    # ──────────────────────────────────────────────────────────────────────────
    # DATA FRESHNESS & HEALTH BANNER
    # ──────────────────────────────────────────────────────────────────────────
    snapshot_date = get_latest_snapshot_date()
    freshness_text, freshness_badge, age = snapshot_health(snapshot_date)

    render_html(
        f"""
        <div style="display:flex; justify-content:space-between; align-items:center; background:#ffffff; border:1px solid {COLOR_BORDER}; border-radius:10px; padding:12px 18px; margin-bottom:20px;">
            <div style="font-size:14px; font-weight:600; color:#0f172a;">
                {freshness_badge} <b>Platform Status:</b> {freshness_text} &nbsp;|&nbsp; 
                <span style="color:#64748b; font-weight:400;">Snapshot age: {age}</span>
            </div>
            <div style="font-size:13px; color:#64748b;">
                🏛️ Official Registry Snapshot: <b>{snapshot_date}</b>
            </div>
        </div>
        """
    )

    # ──────────────────────────────────────────────────────────────────────────
    # HERO VALUE PROPOSITION
    # ──────────────────────────────────────────────────────────────────────────
    render_html(
        f"""
        <div style="
            background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
            border-radius: 16px;
            padding: 36px 38px;
            margin-bottom: 28px;
            box-shadow: 0 10px 25px -5px rgba(15, 23, 42, 0.15);
            color: #ffffff;
        ">
            <div style="display:inline-block; background:rgba(59, 130, 246, 0.2); border:1px solid #3b82f6; border-radius:20px; padding:4px 14px; font-size:12px; font-weight:700; letter-spacing:1px; text-transform:uppercase; color:#93c5fd; margin-bottom:12px;">
                German Onshore Wind
            </div>
            <h1 style="color:#ffffff; font-size:32px; font-weight:800; margin:0 0 14px 0; line-height:1.25;">
                Energy Market Intelligence Platform
            </h1>
            <p style="color:#cbd5e1; font-size:16px; line-height:1.6; margin:0; max-width:980px;">
                Explore wind farms, development permits, ownership and battery storage in Germany.
                The dashboard combines official BNetzA Marktstammdatenregister records
                with operator data and corporate press releases.
            </p>
        </div>
        """
    )

    # ──────────────────────────────────────────────────────────────────────────
    # EXECUTIVE KPI HIGHLIGHTS
    # ──────────────────────────────────────────────────────────────────────────
    summary_data = query("""
        SELECT 
            SUM(CASE WHEN betriebs_status = 'operating' THEN nettonennleistung_mw ELSE 0 END) / 1000.0 AS operating_gw,
            COUNT(CASE WHEN betriebs_status = 'operating' THEN 1 END) AS operating_units,
            COUNT(*) FILTER (WHERE betriebs_status = 'operating' AND operator_name_resolved) AS resolved,
            SUM(CASE WHEN betriebs_status = 'planned' THEN nettonennleistung_mw ELSE 0 END) / 1000.0 AS planned_gw,
            COUNT(CASE WHEN betriebs_status = 'planned' THEN 1 END) AS planned_units,
            SUM(CASE WHEN betriebs_status = 'operating' AND YEAR(inbetriebnahmedatum) <= (YEAR(CURRENT_DATE) - 20) THEN nettonennleistung_mw ELSE 0 END) / 1000.0 AS cliff_gw,
            COUNT(CASE WHEN betriebs_status = 'operating' AND YEAR(inbetriebnahmedatum) <= (YEAR(CURRENT_DATE) - 20) THEN 1 END) AS cliff_units
        FROM wind_plants
    """)
    
    bess_stats = query("""
        SELECT 
            SUM(CASE WHEN betriebs_status = 'operating' THEN nettonennleistung_mw ELSE 0 END) as total_mw,
            COUNT(CASE WHEN betriebs_status = 'operating' THEN 1 END) as paired_units,
            COUNT(*) FILTER (WHERE betriebs_status = 'planned') AS planned_units
        FROM storage_units
        WHERE co_located_wind = TRUE
    """)
    
    if summary_data.empty or bess_stats.empty or summary_data.isna().any().any():
        st.error("Registry data unavailable. Check the latest Tier 1 refresh.")
        return
    wind = summary_data.iloc[0]
    op_gw, pl_gw, cliff_gw = wind["operating_gw"], wind["planned_gw"], wind["cliff_gw"]
    op_units, pl_units, cliff_units = (int(wind[k]) for k in ("operating_units", "planned_units", "cliff_units"))
    resolved = int(wind["resolved"])
    resolution = f"{resolved / op_units:.1%}" if op_units else "N/A"
    bess = bess_stats.fillna(0).iloc[0]
    bess_mw, bess_units = bess["total_mw"], int(bess["paired_units"])
    planned_bess = int(bess["planned_units"])

    kpi_col1, kpi_col2, kpi_col3, kpi_col4 = st.columns(4)
    with kpi_col1:
        st.markdown(
            render_kpi_card(
                "Operating Fleet",
                f"{op_gw:,.1f} GW",
                subtext=f"{op_units:,} commercial turbines active",
                delta="Tier 1 MaStR",
                delta_type="pos",
                border_left_color=COLOR_PRIMARY
            ),
            unsafe_allow_html=True
        )
    with kpi_col2:
        st.markdown(
            render_kpi_card(
                "Permitting Pipeline",
                f"{pl_gw:,.1f} GW",
                subtext=f"{pl_units:,} approved & under construction",
                delta=f"{pl_gw / op_gw:.1%} pipeline ratio" if op_gw else "Ratio unavailable",
                delta_type="pos",
                border_left_color=COLOR_SECONDARY
            ),
            unsafe_allow_html=True
        )
    with kpi_col3:
        st.markdown(
            render_kpi_card(
                "Post-EEG Repowering Cliff",
                f"{cliff_gw:,.1f} GW",
                subtext=f"{cliff_units:,} turbines past 20-year subsidy",
                delta=f"{(cliff_gw / op_gw)*100:.1f}% of fleet" if op_gw > 0 else "Share unavailable",
                delta_type="warn",
                border_left_color=COLOR_WARNING
            ),
            unsafe_allow_html=True
        )
    with kpi_col4:
        st.markdown(
            render_kpi_card(
                "Co-Located Storage (BESS)",
                f"{bess_mw:,.1f} MW",
                subtext=f"{bess_units:,} operating storage matches",
                delta="High-growth frontier",
                delta_type="pos",
                border_left_color=COLOR_SUCCESS
            ),
            unsafe_allow_html=True
        )

    st.markdown("<br>", unsafe_allow_html=True)

    # ──────────────────────────────────────────────────────────────────────────
    # PURPOSE-DRIVEN INTELLIGENCE MODULES
    # ──────────────────────────────────────────────────────────────────────────
    st.subheader("🎯 Purpose-Driven Intelligence Modules")
    st.caption("Select any module from the navigation bar above or explore key focus areas below:")

    modules = [
        {
            "icon": "🗺️",
            "title": "Market Landscape",
            "decision": "Which German Bundesländer hold the deepest capacity reserves, and where has installation velocity accelerated most over the last 36 months?",
            "tier": "Tier 1 — Official BNetzA Registry",
            "coverage": f"{op_units:,} operating turbines"
        },
        {
            "icon": "📡",
            "title": "Development Pipeline & Permitting Radar",
            "decision": "How severe is the drop-off between statutory BImSchG permitting and actual commercial COD? Where are approval lead times expanding or contracting?",
            "tier": "Tier 1 — Official BNetzA Registry",
            "coverage": f"{pl_units:,} planned turbines · {pl_gw:,.1f} GW forward pipeline"
        },
        {
            "icon": "🏭",
            "title": "Operator Intelligence & Repowering Radar",
            "decision": "Who are the true asset-owning parent utilities behind thousands of project SPVs? Which portfolios face immediate merchant price risk as 20-year EEG tariffs expire?",
            "tier": "Tier 1 + Parent Group Heuristics",
            "coverage": f"{resolution} operator resolution · {cliff_gw:,.1f} GW cliff"
        },
        {
            "icon": "🔋",
            "title": "Storage Co-Location Screener",
            "decision": "Where is battery storage already co-deployed with wind generation, and which high-capacity wind hubs offer the strongest grid-connection capacity for hybrid BESS retrofit?",
            "tier": "Tier 1 — Combined Unit Matching",
            "coverage": f"{bess_units:,} operating and {planned_bess:,} planned storage matches"
        },
        {
            "icon": "🛡️",
            "title": "Data Trust Center",
            "decision": "What is the complete provenance trail, ingestion timestamp, and audit history for every figure? Which company-published claims have been verified by human analysts?",
            "tier": "Tier 1 & Tier 2 Audit Registry",
            "coverage": "100% pipeline run trace · Interactive claim verification workflow"
        }
    ]

    for m in modules:
        render_html(
            f"""
            <div style="background:#ffffff; border:1px solid {COLOR_BORDER}; border-radius:12px; padding:18px 22px; margin-bottom:14px; box-shadow:0 1px 3px rgba(0,0,0,0.03);">
                <div style="display:flex; justify-content:space-between; align-items:flex-start;">
                    <div style="font-size:18px; font-weight:700; color:#0f172a; margin-bottom:6px;">
                        {m['icon']} {m['title']}
                    </div>
                    <span style="font-size:12px; font-weight:600; color:#3b82f6; background:#eff6ff; border:1px solid #bfdbfe; border-radius:6px; padding:3px 8px;">
                        {m['tier']}
                    </span>
                </div>
                <div style="font-size:14px; color:#334155; line-height:1.5; margin-bottom:8px;">
                    <b>Core Decision:</b> {m['decision']}
                </div>
                <div style="font-size:12px; color:#64748b;">
                    📊 <i>Coverage: {m['coverage']}</i>
                </div>
            </div>
            """
        )

    st.markdown("<br>", unsafe_allow_html=True)

    # ──────────────────────────────────────────────────────────────────────────
    # WHAT IS REAL VS. PROTOTYPE LIMITATIONS (TRANSPARENT DISCLOSURE)
    # ──────────────────────────────────────────────────────────────────────────
    st.subheader("🔍 Institutional Methodology: What's Real vs. Prototype Scope")
    
    col_real, col_limits = st.columns(2)
    with col_real:
        render_html(
            f"""
            <div style="background:#f0fdf4; border:1px solid #bbf7d0; border-radius:12px; padding:20px; height:100%;">
                <div style="font-size:15px; font-weight:700; color:#166534; margin-bottom:10px;">
                    ✅ 100% Authoritative & Verified
                </div>
                <ul style="font-size:13px; color:#14532d; line-height:1.6; margin:0; padding-left:18px;">
                    <li><b>Official Regulatory Base:</b> {op_units + pl_units:,} wind records from the Bundesnetzagentur MaStR registry.</li>
                    <li><b>Operating Resolution:</b> {resolution} of operating turbines ({resolved:,} units) linked to named operators.</li>
                    <li><b>Statutory Subsidies:</b> EEG repowering cliff strictly mirrors § 25 EEG (20 calendar years from official commissioning date).</li>
                    <li><b>Audit Logging:</b> Every pipeline ingestion step is logged with row counts, duration, and cryptographic status in DuckDB.</li>
                </ul>
            </div>
            """
        )
        
    with col_limits:
        render_html(
            f"""
            <div style="background:#fffbeb; border:1px solid #fde68a; border-radius:12px; padding:20px; height:100%;">
                <div style="font-size:15px; font-weight:700; color:#92400e; margin-bottom:10px;">
                    ⚠️ Prototype Scope & Roadmap Limitations
                </div>
                <ul style="font-size:13px; color:#78350f; line-height:1.6; margin:0; padding-left:18px;">
                    <li><b>Parent Rollup:</b> Corporate grouping uses deterministic substring pattern matching across 28 major utility brands. Full commercial production would integrate an authoritative Bundesanzeiger ownership graph.</li>
                    <li><b>Tier 2 Press Claims:</b> Unstructured claims extraction currently processes Nordex SE filings as a demonstration. Full production will ingest all major OEM disclosures.</li>
                    <li><b>BESS Co-Location:</b> Units matched on operator MaStR ID and postal code proxy. Future releases will integrate direct grid transformer SEE IDs as available.</li>
                    <li><b>National Benchmark Engine:</b> Single-operator vs. national percentile ranking is scheduled for Phase 2 implementation.</li>
                </ul>
            </div>
            """
        )


render_overview()
