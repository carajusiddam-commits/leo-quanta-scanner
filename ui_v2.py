import pandas as pd
import streamlit as st


def inject_v2_theme(theme_mode: str = "Day Mode") -> None:
    is_dark = str(theme_mode).lower().startswith("night")
    bg_main = "#0b1220" if is_dark else "#f4f6fb"
    card_bg = "#111b2e" if is_dark else "#ffffff"
    text_main = "#e2e8f0" if is_dark else "#0f172a"
    text_muted = "#94a3b8" if is_dark else "#64748b"
    border_col = "#1e293b" if is_dark else "#e2e8f0"

    st.markdown(
        f"""
        <style>
        /* Main App Background */
        .stApp {{
            background-color: {bg_main};
            color: {text_main};
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}

        /* Deep Navy Institutional Sidebar */
        section[data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #071937 0%, #0b244e 60%, #071630 100%) !important;
            border-right: 1px solid rgba(212, 175, 55, 0.25);
        }}
        section[data-testid="stSidebar"] * {{
            color: #e2e8f0 !important;
        }}
        section[data-testid="stSidebar"] .stRadio label,
        section[data-testid="stSidebar"] .stSelectbox label,
        section[data-testid="stSidebar"] .stNumberInput label,
        section[data-testid="stSidebar"] .stDateInput label,
        section[data-testid="stSidebar"] .stSlider label {{
            color: #cbd5e1 !important;
            font-size: 13px !important;
        }}
        section[data-testid="stSidebar"] div[data-baseweb="select"] > div,
        section[data-testid="stSidebar"] input {{
            background-color: rgba(255, 255, 255, 0.08) !important;
            color: #ffffff !important;
            border-color: rgba(255, 255, 255, 0.18) !important;
            border-radius: 8px !important;
        }}
        section[data-testid="stSidebar"] .stButton > button {{
            background: rgba(255, 255, 255, 0.09) !important;
            border: 1px solid rgba(255, 255, 255, 0.2) !important;
            color: #ffffff !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
            transition: all 0.2s ease;
        }}
        section[data-testid="stSidebar"] .stButton > button:hover {{
            background: linear-gradient(135deg, #1d4ed8 0%, #2563eb 100%) !important;
            border-color: #e6c15c !important;
        }}

        /* Sidebar Brand & Profile */
        .v3-sb-brand {{
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(212, 175, 55, 0.35);
            border-radius: 14px;
            padding: 14px 14px;
            margin-bottom: 14px;
            display: flex;
            align-items: center;
            gap: 12px;
        }}
        .v3-sb-lion {{
            font-size: 28px;
            width: 44px;
            height: 44px;
            border-radius: 12px;
            background: linear-gradient(135deg, #d4af37 0%, #f3d27a 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }}
        .v3-sb-title {{
            font-size: 16px;
            font-weight: 800;
            color: #ffffff !important;
            letter-spacing: 0.03em;
            line-height: 1.15;
        }}
        .v3-sb-sub {{
            font-size: 10.5px;
            color: #f3d27a !important;
            font-weight: 600;
            letter-spacing: 0.06em;
        }}
        .v3-sb-profile {{
            margin-top: 18px;
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(255, 255, 255, 0.14);
            border-radius: 14px;
            padding: 12px 14px;
        }}
        .v3-sb-prof-name {{
            font-size: 13.5px;
            font-weight: 700;
            color: #ffffff !important;
        }}
        .v3-sb-prof-plan {{
            font-size: 11px;
            color: #f3d27a !important;
            margin-top: 2px;
        }}

        /* Top Header Card */
        .v3-header {{
            background: {card_bg};
            border: 1px solid {border_col};
            border-radius: 18px;
            padding: 20px 24px;
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.05);
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 14px;
            margin-bottom: 14px;
        }}
        .v3-title {{
            font-size: 26px;
            font-weight: 800;
            color: {text_main};
            margin: 0;
            letter-spacing: -0.02em;
        }}
        .v3-subtitle {{
            font-size: 12px;
            font-weight: 700;
            color: #1d4ed8;
            letter-spacing: 0.08em;
            margin: 3px 0 0 0;
        }}
        .v3-pills {{
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            align-items: center;
        }}
        .v3-pill {{
            padding: 6px 12px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 0.05em;
            border: 1px solid transparent;
        }}
        .v3-pill.green {{ background: #dcfce7; color: #166534; border-color: #86efac; }}
        .v3-pill.red {{ background: #fee2e2; color: #991b1b; border-color: #fca5a5; }}
        .v3-pill.orange {{ background: #ffedd5; color: #9a3412; border-color: #fdba74; }}
        .v3-pill.blue {{ background: #dbeafe; color: #1e40af; border-color: #93c5fd; }}
        .v3-pill.navy {{ background: #0a2558; color: #f3d27a; border-color: #d4af37; }}

        /* Discipline Banner */
        .v3-banner {{
            background: linear-gradient(90deg, #071937 0%, #123c82 65%, #1d4ed8 100%);
            border-radius: 14px;
            padding: 13px 20px;
            color: #ffffff;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 16px;
            border-left: 5px solid #e6c15c;
            box-shadow: 0 8px 20px rgba(7, 25, 55, 0.14);
        }}
        .v3-motto {{
            font-size: 12.5px;
            font-weight: 800;
            letter-spacing: 0.08em;
            color: #f3d27a;
        }}
        .v3-quote {{
            font-size: 12.5px;
            font-style: italic;
            color: #e2e8f0;
        }}

        /* KPI Grids */
        .v3-kpi-grid-3 {{
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 14px;
            margin-bottom: 14px;
        }}
        .v3-kpi-grid-6 {{
            display: grid;
            grid-template-columns: repeat(6, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 18px;
        }}
        .v3-kpi-card {{
            background: {card_bg};
            border: 1px solid {border_col};
            border-radius: 16px;
            padding: 15px 16px;
            box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);
            position: relative;
            overflow: hidden;
            transition: transform 0.18s ease, box-shadow 0.18s ease;
        }}
        .v3-kpi-card:hover {{
            transform: translateY(-2px);
            box-shadow: 0 12px 24px rgba(15, 23, 42, 0.08);
        }}
        .v3-kpi-card.accent-blue {{ border-top: 4px solid #2563eb; }}
        .v3-kpi-card.accent-green {{ border-top: 4px solid #16a34a; }}
        .v3-kpi-card.accent-red {{ border-top: 4px solid #dc2626; }}
        .v3-kpi-card.accent-orange {{ border-top: 4px solid #ea580c; }}
        .v3-kpi-card.accent-purple {{ border-top: 4px solid #7c3aed; }}
        .v3-kpi-top {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 6px;
        }}
        .v3-kpi-label {{
            font-size: 11.5px;
            font-weight: 700;
            color: {text_muted};
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }}
        .v3-kpi-icon {{
            font-size: 17px;
        }}
        .v3-kpi-val {{
            font-size: 22px;
            font-weight: 800;
            letter-spacing: -0.02em;
        }}
        .c-blue {{ color: #1d4ed8; }}
        .c-green {{ color: #15803d; }}
        .c-red {{ color: #b91c1c; }}
        .c-orange {{ color: #c2410c; }}
        .c-purple {{ color: #6d28d9; }}

        /* Section Headers */
        .v3-section {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin: 18px 0 10px 0;
            padding-bottom: 6px;
            border-bottom: 1px solid {border_col};
        }}
        .v3-section-title {{
            font-size: 16px;
            font-weight: 800;
            color: {text_main};
        }}
        .v3-badge {{
            background: #dcfce7;
            color: #166534;
            border: 1px solid #86efac;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 10.5px;
            font-weight: 800;
            letter-spacing: 0.05em;
        }}
        .v3-badge-blue {{
            background: #dbeafe;
            color: #1e40af;
            border: 1px solid #93c5fd;
        }}

        /* Market & Strategy Cards */
        .v3-card {{
            background: {card_bg};
            border: 1px solid {border_col};
            border-radius: 16px;
            padding: 18px 20px;
            box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);
            margin-bottom: 14px;
        }}
        .v3-strategy-only {{
            background: linear-gradient(135deg, #ecfdf5 0%, #ffffff 100%);
            border: 1px solid #86efac;
            border-left: 5px solid #16a34a;
            border-radius: 14px;
            padding: 16px 18px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .v3-strat-name {{
            font-size: 16px;
            font-weight: 800;
            color: #064e3b;
            letter-spacing: 0.03em;
        }}
        .v3-strat-dot {{
            display: inline-block;
            width: 9px;
            height: 9px;
            border-radius: 50%;
            background: #16a34a;
            margin-right: 8px;
        }}

        /* Mountain Sunrise Lion Footer */
        .v3-footer {{
            margin-top: 28px;
            border-radius: 20px;
            padding: 36px 24px;
            text-align: center;
            color: #ffffff;
            background:
                linear-gradient(180deg, rgba(7, 25, 55, 0.72) 0%, rgba(18, 60, 130, 0.58) 55%, rgba(234, 88, 12, 0.42) 100%),
                radial-gradient(circle at 50% 100%, #f59e0b 0%, #0a2558 65%);
            border: 1px solid rgba(212, 175, 55, 0.4);
            box-shadow: 0 12px 30px rgba(7, 25, 55, 0.18);
            position: relative;
            overflow: hidden;
        }}
        .v3-footer-lion {{
            font-size: 38px;
            margin-bottom: 6px;
        }}
        .v3-footer-title {{
            font-size: 22px;
            font-weight: 900;
            letter-spacing: 0.08em;
            color: #ffffff;
        }}
        .v3-footer-sub {{
            font-size: 12px;
            font-weight: 700;
            letter-spacing: 0.14em;
            color: #f3d27a;
            margin-top: 6px;
        }}

        @media (max-width: 1100px) {{
            .v3-kpi-grid-6 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
        }}
        @media (max-width: 768px) {{
            .v3-kpi-grid-3 {{ grid-template-columns: 1fr; }}
            .v3-kpi-grid-6 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
            .v3-header {{ padding: 16px; }}
            .v3-title {{ font-size: 21px; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_v2_strike_table(df_sum: pd.DataFrame, price_min: int, price_max: int) -> None:
    if df_sum is None or df_sum.empty:
        st.info("No strikes matched the current filter.")
        return

    display_df = df_sum.copy()
    rename_map = {
        "Strike": "Strike",
        "Type": "Option Type",
        "Tag": "Tag",
        "9:15 Price (₹)": "9:15 Price",
        f"In ₹{price_min}-{price_max}?": "Premium Filter",
        "Entries": "Total Entries",
        "Target Hit": "Target",
        "SL Hit": "Stop Loss",
        "Net P&L (₹)": "Net P&L",
    }
    display_df = display_df.rename(columns={k: v for k, v in rename_map.items() if k in display_df.columns})

    def _color_pnl(val):
        try:
            v = float(val)
            if v > 0:
                return "color: #15803d; font-weight: 700;"
            if v < 0:
                return "color: #b91c1c; font-weight: 700;"
        except Exception:
            pass
        return ""

    styled = display_df.style
    if "Net P&L" in display_df.columns:
        styled = styled.map(_color_pnl, subset=["Net P&L"])
    st.dataframe(styled, use_container_width=True, hide_index=True)


def render_v2_trade_log(df_trades: pd.DataFrame) -> None:
    if df_trades is None or df_trades.empty:
        st.info("No trades generated for the selected date and filters.")
        return

    def _color_status(val):
        s = str(val)
        if "TARGET HIT" in s:
            return "color: #15803d; font-weight: 700;"
        if "SL HIT" in s:
            return "color: #b91c1c; font-weight: 700;"
        return "color: #1d4ed8; font-weight: 600;"

    styled = df_trades.style
    if "Status" in df_trades.columns:
        styled = styled.map(_color_status, subset=["Status"])
    st.dataframe(styled, use_container_width=True, hide_index=True)
