import pandas as pd
import streamlit as st


def inject_v2_theme(theme_mode: str = "Day Mode") -> None:
    is_dark = str(theme_mode).lower().startswith("night")

    bg_app = "#0B1120" if is_dark else "#F8FAFC"
    bg_card = "#111827" if is_dark else "#FFFFFF"
    bg_subtle = "#1E293B" if is_dark else "#F1F5F9"
    text_primary = "#F8FAFC" if is_dark else "#0F172A"
    text_secondary = "#94A3B8" if is_dark else "#475569"
    border_color = "#1F2937" if is_dark else "#E2E8F0"

    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {bg_app};
            color: {text_primary};
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
        }}
        .block-container {{
            max-width: 1440px;
            padding-top: 1.25rem;
            padding-bottom: 2rem;
        }}

        /* Clean Deep Navy Sidebar */
        section[data-testid="stSidebar"] {{
            background-color: #0F172A !important;
            border-right: 1px solid #1E293B;
        }}
        section[data-testid="stSidebar"] * {{
            color: #E2E8F0 !important;
        }}
        section[data-testid="stSidebar"] .stRadio > div {{
            gap: 2px;
        }}
        section[data-testid="stSidebar"] .stRadio > div > label {{
            padding: 7px 12px;
            border-radius: 8px;
            font-size: 13.5px !important;
            font-weight: 500 !important;
            transition: background-color 0.15s ease;
        }}
        section[data-testid="stSidebar"] .stRadio > div > label:hover {{
            background-color: rgba(37, 99, 235, 0.22);
        }}
        section[data-testid="stSidebar"] div[data-baseweb="select"] > div,
        section[data-testid="stSidebar"] input {{
            background-color: #1E293B !important;
            color: #F8FAFC !important;
            border: 1px solid #334155 !important;
            border-radius: 8px !important;
        }}
        section[data-testid="stSidebar"] .stButton > button {{
            background-color: #1E293B !important;
            color: #F8FAFC !important;
            border: 1px solid #334155 !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
        }}
        section[data-testid="stSidebar"] .stButton > button:hover {{
            background-color: #2563EB !important;
            border-color: #2563EB !important;
        }}

        /* Top Bar */
        .lq-topbar {{
            background-color: {bg_card};
            border: 1px solid {border_color};
            border-radius: 12px;
            padding: 14px 20px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 12px;
            margin-bottom: 12px;
        }}
        .lq-brand-row {{
            display: flex;
            align-items: center;
            gap: 12px;
        }}
        .lq-mark {{
            width: 38px;
            height: 38px;
            border-radius: 9px;
            background-color: #2563EB;
            color: #FFFFFF;
            font-weight: 800;
            font-size: 16px;
            display: flex;
            align-items: center;
            justify-content: center;
        }}
        .lq-h1 {{
            margin: 0;
            font-size: 19px;
            font-weight: 700;
            color: {text_primary};
            letter-spacing: -0.01em;
        }}
        .lq-h1-sub {{
            margin: 1px 0 0 0;
            font-size: 12px;
            color: {text_secondary};
        }}
        .lq-status-group {{
            display: flex;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
        }}
        .lq-chip {{
            font-size: 11.5px;
            font-weight: 600;
            padding: 4px 10px;
            border-radius: 6px;
            border: 1px solid transparent;
        }}
        .lq-chip-ok {{
            background-color: rgba(22, 163, 74, 0.12);
            color: #15803D;
            border-color: rgba(22, 163, 74, 0.28);
        }}
        .lq-chip-warn {{
            background-color: rgba(217, 119, 6, 0.12);
            color: #B45309;
            border-color: rgba(217, 119, 6, 0.28);
        }}
        .lq-chip-bad {{
            background-color: rgba(220, 38, 38, 0.12);
            color: #B91C1C;
            border-color: rgba(220, 38, 38, 0.28);
        }}
        .lq-chip-info {{
            background-color: rgba(37, 99, 235, 0.12);
            color: #1D4ED8;
            border-color: rgba(37, 99, 235, 0.28);
        }}

        /* Subtle Rule Strip */
        .lq-rule-strip {{
            background-color: {bg_subtle};
            border: 1px solid {border_color};
            border-radius: 10px;
            padding: 9px 16px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 8px;
            font-size: 12.5px;
            margin-bottom: 14px;
        }}
        .lq-rule-keys {{
            font-weight: 700;
            color: #2563EB;
            letter-spacing: 0.04em;
        }}
        .lq-rule-note {{
            color: {text_secondary};
        }}

        /* Metric Grid */
        .lq-grid-3 {{
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 12px;
        }}
        .lq-grid-6 {{
            display: grid;
            grid-template-columns: repeat(6, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 16px;
        }}
        .lq-metric {{
            background-color: {bg_card};
            border: 1px solid {border_color};
            border-radius: 12px;
            padding: 14px 16px;
        }}
        .lq-metric-title {{
            font-size: 11.5px;
            font-weight: 600;
            color: {text_secondary};
            margin-bottom: 6px;
        }}
        .lq-metric-num {{
            font-size: 20px;
            font-weight: 700;
            color: {text_primary};
            letter-spacing: -0.01em;
        }}
        .lq-pos {{ color: #16A34A !important; }}
        .lq-neg {{ color: #DC2626 !important; }}
        .lq-blue {{ color: #2563EB !important; }}
        .lq-amber {{ color: #D97706 !important; }}

        /* Panel Box */
        .lq-panel {{
            background-color: {bg_card};
            border: 1px solid {border_color};
            border-radius: 12px;
            padding: 16px 18px;
            margin-bottom: 14px;
        }}
        .lq-panel-head {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 12px;
        }}
        .lq-panel-title {{
            font-size: 14.5px;
            font-weight: 700;
            color: {text_primary};
            margin: 0;
        }}
        .lq-kv-row {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 7px 0;
            border-bottom: 1px solid {border_color};
            font-size: 13px;
        }}
        .lq-kv-row:last-child {{
            border-bottom: none;
        }}
        .lq-kv-label {{
            color: {text_secondary};
        }}
        .lq-kv-val {{
            font-weight: 700;
            color: {text_primary};
        }}

        /* Sidebar Brand & Profile */
        .lq-sb-top {{
            padding: 6px 4px 14px 4px;
            border-bottom: 1px solid #1E293B;
            margin-bottom: 10px;
        }}
        .lq-sb-name {{
            font-size: 16px;
            font-weight: 800;
            color: #FFFFFF !important;
            letter-spacing: 0.02em;
        }}
        .lq-sb-tag {{
            font-size: 11px;
            color: #94A3B8 !important;
            margin-top: 2px;
        }}
        .lq-sb-userbox {{
            margin-top: 14px;
            padding: 12px;
            border-radius: 10px;
            background-color: #1E293B;
            border: 1px solid #334155;
        }}
        .lq-sb-user-title {{
            font-size: 13px;
            font-weight: 700;
            color: #FFFFFF !important;
        }}
        .lq-sb-user-sub {{
            font-size: 11.5px;
            color: #94A3B8 !important;
            margin-top: 2px;
        }}

        @media (max-width: 1100px) {{
            .lq-grid-6 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
        }}
        @media (max-width: 768px) {{
            .lq-grid-3 {{ grid-template-columns: 1fr; }}
            .lq-grid-6 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_v2_strike_table(df_sum: pd.DataFrame, price_min: int, price_max: int) -> None:
    if df_sum is None or df_sum.empty:
        st.info("No option strikes match the selected criteria.")
        return

    out = df_sum.copy()
    rename_cols = {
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
    out = out.rename(columns={k: v for k, v in rename_cols.items() if k in out.columns})

    if "Premium Filter" in out.columns:
        out["Premium Filter"] = out["Premium Filter"].apply(
            lambda x: "IN RANGE" if ("✅" in str(x) or "IN RANGE" in str(x)) else "OUT OF RANGE"
        )

    def _style_opt(val):
        s = str(val).upper()
        if s == "CE":
            return "color: #15803D; font-weight: 700;"
        if s == "PE":
            return "color: #B91C1C; font-weight: 700;"
        return ""

    def _style_pnl(val):
        try:
            v = float(val)
            if v > 0:
                return "color: #15803D; font-weight: 700;"
            if v < 0:
                return "color: #B91C1C; font-weight: 700;"
        except Exception:
            pass
        return ""

    styler = out.style
    if "Option Type" in out.columns:
        styler = styler.map(_style_opt, subset=["Option Type"])
    if "Net P&L" in out.columns:
        styler = styler.map(_style_pnl, subset=["Net P&L"])

    st.dataframe(styler, use_container_width=True, hide_index=True)


def render_v2_trade_log(df_trades: pd.DataFrame) -> None:
    if df_trades is None or df_trades.empty:
        st.info("No trades executed or logged for this session.")
        return

    def _style_status(val):
        s = str(val)
        if "TARGET HIT" in s:
            return "color: #15803D; font-weight: 700;"
        if "SL HIT" in s:
            return "color: #B91C1C; font-weight: 700;"
        return "color: #1D4ED8; font-weight: 600;"

    styler = df_trades.style
    if "Status" in df_trades.columns:
        styler = styler.map(_style_status, subset=["Status"])

    st.dataframe(styler, use_container_width=True, hide_index=True)
