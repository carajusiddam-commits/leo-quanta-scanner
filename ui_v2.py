import pandas as pd
import streamlit as st


def inject_v2_theme(theme_mode: str = "Day Mode") -> None:
    is_dark = str(theme_mode).lower().startswith("night")
    bg_main = "#0b1220" if is_dark else "#f3f7fc"
    card_bg = "#111b2e" if is_dark else "#ffffff"
    text_main = "#e2e8f0" if is_dark else "#0f172a"
    text_muted = "#94a3b8" if is_dark else "#64748b"
    border_col = "#1e293b" if is_dark else "#dbeafe"

    st.markdown(
        f"""
        <style>
        .stApp {{
            background: linear-gradient(180deg, {bg_main} 0%, {"#09101d" if is_dark else "#eef4fb"} 100%);
            color: {text_main};
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}
        .block-container {{
            padding-top: 1.25rem;
            padding-bottom: 1.5rem;
        }}

        /* Fixed Deep Navy-Blue Left Sidebar */
        section[data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #06152f 0%, #0a224a 55%, #06152f 100%) !important;
            border-right: 1px solid rgba(59, 130, 246, 0.25);
        }}
        section[data-testid="stSidebar"] * {{
            color: #e2e8f0 !important;
        }}
        section[data-testid="stSidebar"] .stRadio > div > label {{
            padding: 6px 10px;
            border-radius: 8px;
            margin-bottom: 2px;
            font-size: 13px !important;
            font-weight: 600 !important;
        }}
        section[data-testid="stSidebar"] .stRadio > div > label:hover {{
            background: rgba(59, 130, 246, 0.22);
        }}
        section[data-testid="stSidebar"] div[data-baseweb="select"] > div,
        section[data-testid="stSidebar"] input {{
            background-color: rgba(255, 255, 255, 0.08) !important;
            color: #ffffff !important;
            border-color: rgba(147, 197, 253, 0.28) !important;
            border-radius: 8px !important;
        }}
        section[data-testid="stSidebar"] .stButton > button {{
            background: rgba(255, 255, 255, 0.08) !important;
            border: 1px solid rgba(147, 197, 253, 0.28) !important;
            color: #ffffff !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
        }}
        section[data-testid="stSidebar"] .stButton > button:hover {{
            background: linear-gradient(135deg, #1d4ed8 0%, #6d28d9 100%) !important;
        }}

        /* Sidebar Brand & Bottom Profile */
        .lq-sb-brand {{
            background: linear-gradient(135deg, rgba(37, 99, 235, 0.28), rgba(124, 58, 237, 0.22));
            border: 1px solid rgba(147, 197, 253, 0.35);
            border-radius: 14px;
            padding: 12px 14px;
            margin-bottom: 10px;
            display: flex;
            align-items: center;
            gap: 11px;
        }}
        .lq-sb-logo {{
            width: 42px;
            height: 42px;
            border-radius: 11px;
            background: linear-gradient(135deg, #2563eb 0%, #7c3aed 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 23px;
            flex-shrink: 0;
            box-shadow: 0 6px 14px rgba(37, 99, 235, 0.35);
        }}
        .lq-sb-title {{
            font-size: 15px;
            font-weight: 800;
            color: #ffffff !important;
            letter-spacing: 0.03em;
        }}
        .lq-sb-sub {{
            font-size: 10px;
            font-weight: 700;
            color: #93c5fd !important;
            letter-spacing: 0.07em;
        }}
        .lq-sb-footer-card {{
            margin-top: 14px;
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(147, 197, 253, 0.24);
            border-radius: 12px;
            padding: 11px 13px;
        }}
        .lq-sb-user {{
            font-size: 13px;
            font-weight: 800;
            color: #ffffff !important;
        }}
        .lq-sb-meta {{
            font-size: 11px;
            color: #93c5fd !important;
            margin-top: 2px;
        }}

        /* Top Header Card */
        .lq-top-header {{
            background: {card_bg};
            border: 1px solid {border_col};
            border-radius: 16px;
            padding: 16px 22px;
            box-shadow: 0 6px 20px rgba(15, 23, 42, 0.05);
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            margin-bottom: 12px;
        }}
        .lq-head-left {{
            display: flex;
            align-items: center;
            gap: 12px;
        }}
        .lq-head-logo {{
            width: 44px;
            height: 44px;
            border-radius: 12px;
            background: linear-gradient(135deg, #1d4ed8 0%, #7c3aed 100%);
            color: #ffffff;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 22px;
            font-weight: 800;
        }}
        .lq-head-title {{
            font-size: 22px;
            font-weight: 900;
            color: {text_main};
            margin: 0;
            line-height: 1.15;
        }}
        .lq-head-sub {{
            font-size: 11.5px;
            font-weight: 700;
            color: #2563eb;
            letter-spacing: 0.07em;
            margin-top: 2px;
        }}
        .lq-pills {{
            display: flex;
            flex-wrap: wrap;
            gap: 7px;
            align-items: center;
        }}
        .lq-pill {{
            padding: 5px 11px;
            border-radius: 999px;
            font-size: 10.5px;
            font-weight: 800;
            letter-spacing: 0.05em;
        }}
        .lq-pill.green {{ background: #dcfce7; color: #15803d; border: 1px solid #86efac; }}
        .lq-pill.red {{ background: #fee2e2; color: #b91c1c; border: 1px solid #fca5a5; }}
        .lq-pill.orange {{ background: #ffedd5; color: #c2410c; border: 1px solid #fdba74; }}
        .lq-pill.blue {{ background: #dbeafe; color: #1d4ed8; border: 1px solid #93c5fd; }}
        .lq-pill.purple {{ background: #ede9fe; color: #6d28d9; border: 1px solid #c4b5fd; }}

        /* Trading Discipline Banner */
        .lq-discipline {{
            background: linear-gradient(95deg, #1d4ed8 0%, #4f46e5 52%, #7c3aed 100%);
            border-radius: 14px;
            padding: 12px 20px;
            color: #ffffff;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 14px;
            box-shadow: 0 8px 20px rgba(79, 70, 229, 0.2);
        }}
        .lq-disc-main {{
            font-size: 12.5px;
            font-weight: 800;
            letter-spacing: 0.08em;
            color: #ffffff;
        }}
        .lq-disc-sub {{
            font-size: 12px;
            color: #e0e7ff;
        }}

        /* Capital & KPI Cards */
        .lq-cap-grid {{
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 14px;
            margin-bottom: 12px;
        }}
        .lq-kpi-grid {{
            display: grid;
            grid-template-columns: repeat(6, minmax(0, 1fr));
            gap: 11px;
            margin-bottom: 16px;
        }}
        .lq-card {{
            background: {card_bg};
            border: 1px solid {border_col};
            border-radius: 15px;
            padding: 14px 16px;
            box-shadow: 0 5px 16px rgba(15, 23, 42, 0.04);
        }}
        .lq-card.b-blue {{ border-top: 4px solid #2563eb; }}
        .lq-card.b-purple {{ border-top: 4px solid #7c3aed; }}
        .lq-card.b-orange {{ border-top: 4px solid #ea580c; }}
        .lq-card.b-green {{ border-top: 4px solid #16a34a; }}
        .lq-card.b-red {{ border-top: 4px solid #dc2626; }}

        .lq-card-label {{
            font-size: 11px;
            font-weight: 700;
            color: {text_muted};
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }}
        .lq-card-val {{
            font-size: 20px;
            font-weight: 900;
            margin-top: 4px;
        }}
        .lq-kpi-val {{
            font-size: 18px;
            font-weight: 800;
            margin-top: 4px;
        }}
        .t-blue {{ color: #1d4ed8; }}
        .t-purple {{ color: #6d28d9; }}
        .t-orange {{ color: #c2410c; }}
        .t-green {{ color: #15803d; }}
        .t-red {{ color: #b91c1c; }}

        /* Section Bar */
        .lq-sec-bar {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
            margin: 12px 0 8px 0;
        }}
        .lq-sec-title {{
            font-size: 15px;
            font-weight: 800;
            color: {text_main};
        }}

        /* Bottom Sunrise + Lion Silhouette Banner */
        .lq-sunrise-footer {{
            margin-top: 24px;
            border-radius: 18px;
            padding: 34px 24px;
            text-align: center;
            color: #ffffff;
            background:
                radial-gradient(circle at 50% 95%, rgba(251, 191, 36, 0.85) 0%, rgba(234, 88, 12, 0.65) 32%, rgba(15, 23, 42, 0.92) 75%),
                linear-gradient(180deg, #06152f 0%, #1d4ed8 60%, #f97316 100%);
            border: 1px solid rgba(147, 197, 253, 0.35);
            box-shadow: 0 12px 28px rgba(6, 21, 47, 0.18);
        }}
        .lq-sunrise-lion {{
            font-size: 36px;
            line-height: 1;
            margin-bottom: 6px;
        }}
        .lq-sunrise-brand {{
            font-size: 21px;
            font-weight: 900;
            letter-spacing: 0.07em;
            color: #ffffff;
        }}
        .lq-sunrise-tag {{
            font-size: 11.5px;
            font-weight: 700;
            letter-spacing: 0.12em;
            color: #fde68a;
            margin-top: 5px;
        }}

        @media (max-width: 1100px) {{
            .lq-kpi-grid {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
        }}
        @media (max-width: 768px) {{
            .lq-cap-grid {{ grid-template-columns: 1fr; }}
            .lq-kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_v2_strike_table(df_sum: pd.DataFrame, price_min: int, price_max: int) -> None:
    if df_sum is None or df_sum.empty:
        st.info("No strikes matched the current filter.")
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

    def _style_opt_type(val):
        s = str(val).upper()
        if s == "CE":
            return "color: #15803d; font-weight: 800; background-color: #dcfce7;"
        if s == "PE":
            return "color: #b91c1c; font-weight: 800; background-color: #fee2e2;"
        return ""

    def _style_filter(val):
        if str(val) == "IN RANGE":
            return "color: #15803d; font-weight: 800;"
        return "color: #64748b;"

    def _style_pnl(val):
        try:
            v = float(val)
            if v > 0:
                return "color: #15803d; font-weight: 800;"
            if v < 0:
                return "color: #b91c1c; font-weight: 800;"
        except Exception:
            pass
        return ""

    styler = out.style
    if "Option Type" in out.columns:
        styler = styler.map(_style_opt_type, subset=["Option Type"])
    if "Premium Filter" in out.columns:
        styler = styler.map(_style_filter, subset=["Premium Filter"])
    if "Net P&L" in out.columns:
        styler = styler.map(_style_pnl, subset=["Net P&L"])

    st.dataframe(styler, use_container_width=True, hide_index=True)


def render_v2_trade_log(df_trades: pd.DataFrame) -> None:
    if df_trades is None or df_trades.empty:
        st.info("No trades logged yet.")
        return

    def _style_status(val):
        s = str(val)
        if "TARGET HIT" in s:
            return "color: #15803d; font-weight: 800;"
        if "SL HIT" in s:
            return "color: #b91c1c; font-weight: 800;"
        return "color: #1d4ed8; font-weight: 700;"

    styler = df_trades.style
    if "Status" in df_trades.columns:
        styler = styler.map(_style_status, subset=["Status"])
    st.dataframe(styler, use_container_width=True, hide_index=True)
