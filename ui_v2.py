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
        .stApp {{
            background-color: {bg_main};
            color: {text_main};
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}
        section[data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #071937 0%, #0b244e 60%, #071630 100%) !important;
            border-right: 1px solid rgba(212, 175, 55, 0.25);
        }}
        section[data-testid="stSidebar"] * {{
            color: #e2e8f0 !important;
        }}
        section[data-testid="stSidebar"] div[data-baseweb="select"] > div,
        section[data-testid="stSidebar"] input {{
            background-color: #102a56 !important;
            color: #ffffff !important;
            border-color: rgba(255, 255, 255, 0.22) !important;
            border-radius: 8px !important;
        }}
        ul[data-baseweb="menu"] li {{
            color: #0f172a !important;
            background-color: #ffffff !important;
        }}
        .v2-brand {{
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(212, 175, 55, 0.35);
            border-radius: 14px;
            padding: 14px;
            margin-bottom: 14px;
        }}
        .v2-brand-title {{
            font-size: 18px;
            font-weight: 800;
            color: #ffffff !important;
        }}
        .v2-brand-sub {{
            font-size: 11.5px;
            color: #f3d27a !important;
            font-weight: 600;
            margin-top: 2px;
        }}
        .v2-header {{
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
        .v2-title {{
            font-size: 26px;
            font-weight: 800;
            color: {text_main};
            margin: 0;
        }}
        .v2-subtitle {{
            font-size: 12px;
            font-weight: 700;
            color: #1d4ed8;
            letter-spacing: 0.08em;
            margin: 3px 0 0 0;
        }}
        .v2-pills {{
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            align-items: center;
        }}
        .v2-pill {{
            padding: 6px 12px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 0.05em;
            border: 1px solid transparent;
        }}
        .v2-pill.green {{ background: #dcfce7; color: #166534; border-color: #86efac; }}
        .v2-pill.red {{ background: #fee2e2; color: #991b1b; border-color: #fca5a5; }}
        .v2-pill.orange {{ background: #ffedd5; color: #9a3412; border-color: #fdba74; }}
        .v2-pill.blue {{ background: #dbeafe; color: #1e40af; border-color: #93c5fd; }}
        .v2-philosophy {{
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
        }}
        .v2-motto {{
            font-size: 12.5px;
            font-weight: 800;
            letter-spacing: 0.08em;
            color: #f3d27a;
        }}
        .v2-quote {{
            font-size: 12.5px;
            font-style: italic;
            color: #e2e8f0;
        }}
        .v2-kpi-grid-3 {{
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 14px;
            margin-bottom: 14px;
        }}
        .v2-kpi-grid-6 {{
            display: grid;
            grid-template-columns: repeat(6, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 18px;
        }}
        .v2-kpi-card {{
            background: {card_bg};
            border: 1px solid {border_col};
            border-radius: 16px;
            padding: 15px 16px;
            box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);
        }}
        .v2-kpi-card.accent-blue {{ border-top: 4px solid #2563eb; }}
        .v2-kpi-card.accent-green {{ border-top: 4px solid #16a34a; }}
        .v2-kpi-card.accent-red {{ border-top: 4px solid #dc2626; }}
        .v2-kpi-card.accent-orange {{ border-top: 4px solid #ea580c; }}
        .v2-kpi-card.accent-purple {{ border-top: 4px solid #7c3aed; }}
        .v2-kpi-top {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 6px;
        }}
        .v2-kpi-label {{
            font-size: 11.5px;
            font-weight: 700;
            color: {text_muted};
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }}
        .v2-kpi-icon {{ font-size: 17px; }}
        .v2-kpi-val {{ font-size: 22px; font-weight: 800; }}
        .c-blue {{ color: #1d4ed8; }}
        .c-green {{ color: #15803d; }}
        .c-red {{ color: #b91c1c; }}
        .c-orange {{ color: #c2410c; }}
        .c-purple {{ color: #6d28d9; }}
        .v2-section {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin: 18px 0 10px 0;
            padding-bottom: 6px;
            border-bottom: 1px solid {border_col};
        }}
        .v2-section-title {{
            font-size: 16px;
            font-weight: 800;
            color: {text_main};
        }}
        .v2-section-badge {{
            background: #dbeafe;
            color: #1e40af;
            border: 1px solid #93c5fd;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 10.5px;
            font-weight: 800;
            letter-spacing: 0.05em;
        }}
        @media (max-width: 1100px) {{
            .v2-kpi-grid-6 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
        }}
        @media (max-width: 768px) {{
            .v2-kpi-grid-3 {{ grid-template-columns: 1fr; }}
            .v2-kpi-grid-6 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_v2_strike_table(df_sum: pd.DataFrame, price_min: int, price_max: int) -> None:
    if df_sum is None or df_sum.empty:
        st.info("No strikes matched the current filter.")
        return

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

    styled = df_sum.style
    if "Net P&L (₹)" in df_sum.columns:
        styled = styled.map(_color_pnl, subset=["Net P&L (₹)"])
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
