import pandas as pd
import streamlit as st


def inject_v2_theme() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');

        /* Hide default Streamlit chrome & floating badges */
        header[data-testid="stHeader"] { background: transparent !important; }
        div[data-testid="stToolbar"] { display: none !important; }
        div[data-testid="stDecoration"] { display: none !important; }
        div[data-testid="stStatusWidget"] { display: none !important; }
        div[data-testid="stBottom"] { display: none !important; }
        #MainMenu, footer { visibility: hidden; }

        html, body, .stApp {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background-color: #0B1120 !important;
            color: #F1F5F9 !important;
        }

        .block-container {
            max-width: 1440px;
            padding-top: 1.15rem !important;
            padding-bottom: 2rem !important;
        }

        /* Sidebar */
        section[data-testid="stSidebar"] {
            background: #0F172A !important;
            border-right: 1px solid #1E293B !important;
        }
        section[data-testid="stSidebar"] .stMarkdown p,
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label span {
            color: #CBD5E1 !important;
            font-size: 0.875rem;
        }
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label {
            background: transparent;
            border: 1px solid transparent;
            border-radius: 8px;
            padding: 6px 10px;
            margin-bottom: 2px;
            transition: all 0.15s ease;
        }
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label:hover {
            background: #1E293B;
            color: #FFFFFF !important;
        }
        section[data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"] > div,
        section[data-testid="stSidebar"] .stDateInput div[data-baseweb="input"] > div {
            background-color: #1E293B !important;
            border: 1px solid #334155 !important;
            color: #F8FAFC !important;
            border-radius: 8px !important;
        }
        section[data-testid="stSidebar"] .stButton > button {
            background: #1E293B !important;
            color: #F8FAFC !important;
            border: 1px solid #334155 !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
            font-size: 0.85rem !important;
            padding: 0.45rem 0.75rem !important;
            transition: all 0.15s ease;
        }
        section[data-testid="stSidebar"] .stButton > button:hover {
            background: #2563EB !important;
            border-color: #3B82F6 !important;
            color: #FFFFFF !important;
        }

        .lq-brand-box {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 4px 2px 14px 2px;
            border-bottom: 1px solid #1E293B;
            margin-bottom: 14px;
        }
        .lq-logo-badge {
            width: 36px;
            height: 36px;
            border-radius: 9px;
            background: linear-gradient(135deg, #2563EB 0%, #4F46E5 100%);
            color: #FFFFFF;
            font-weight: 800;
            font-size: 0.9rem;
            display: flex;
            align-items: center;
            justify-content: center;
            box-shadow: 0 4px 12px rgba(37, 99, 235, 0.35);
        }
        .lq-brand-name {
            font-weight: 700;
            font-size: 0.95rem;
            color: #F8FAFC;
            line-height: 1.2;
        }
        .lq-brand-sub {
            font-size: 0.68rem;
            font-weight: 600;
            letter-spacing: 0.08em;
            color: #64748B;
            text-transform: uppercase;
        }
        .lq-sec-lbl {
            font-size: 0.7rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            color: #64748B;
            text-transform: uppercase;
            margin: 14px 0 6px 0;
        }
        .lq-user-chip {
            margin-top: 12px;
            padding: 10px 12px;
            border-radius: 8px;
            background: #1E293B;
            border: 1px solid #334155;
            font-size: 0.78rem;
            font-weight: 600;
            color: #E2E8F0;
            letter-spacing: 0.03em;
        }

        /* Top Connection Toast */
        .lq-conn-banner {
            background: rgba(16, 185, 129, 0.1);
            border: 1px solid rgba(16, 185, 129, 0.28);
            color: #34D399;
            padding: 10px 16px;
            border-radius: 10px;
            font-size: 0.85rem;
            font-weight: 500;
            margin-bottom: 14px;
        }

        /* Page Header & Status Badges */
        .lq-page-head {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            padding-bottom: 14px;
            border-bottom: 1px solid #1E293B;
            margin-bottom: 16px;
        }
        .lq-page-title {
            font-size: 1.5rem;
            font-weight: 700;
            color: #F8FAFC;
            margin: 0;
            line-height: 1.25;
        }
        .lq-page-sub {
            font-size: 0.82rem;
            color: #94A3B8;
            margin-top: 3px;
        }
        .lq-badges {
            display: flex;
            align-items: center;
            gap: 8px;
            flex-wrap: wrap;
        }
        .lq-badge {
            padding: 5px 11px;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 600;
            border: 1px solid transparent;
        }
        .b-neutral { background: #1E293B; color: #CBD5E1; border-color: #334155; }
        .b-ok { background: rgba(16, 185, 129, 0.14); color: #34D399; border-color: rgba(16, 185, 129, 0.3); }
        .b-warn { background: rgba(244, 63, 94, 0.14); color: #FB7185; border-color: rgba(244, 63, 94, 0.3); }

        /* Mode Selector Strip */
        .lq-mode-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 16px;
        }
        .lq-mode-label {
            font-size: 0.85rem;
            font-weight: 600;
            color: #E2E8F0;
        }
        .lq-mode-hint {
            font-size: 0.8rem;
            color: #64748B;
        }

        /* Metric Cards */
        .lq-grid-3 {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 12px;
        }
        .lq-grid-6 {
            display: grid;
            grid-template-columns: repeat(6, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 16px;
        }
        .lq-metric-card {
            background: #111827;
            border: 1px solid #1E293B;
            border-radius: 12px;
            padding: 15px 18px;
            transition: border-color 0.15s ease;
        }
        .lq-metric-card:hover {
            border-color: #334155;
        }
        .lq-m-lbl {
            font-size: 0.7rem;
            font-weight: 600;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            color: #94A3B8;
        }
        .lq-m-val {
            font-family: 'JetBrains Mono', monospace;
            font-size: 1.45rem;
            font-weight: 700;
            color: #F8FAFC;
            margin-top: 6px;
        }
        .lq-m-val-sm {
            font-family: 'JetBrains Mono', monospace;
            font-size: 1.2rem;
            font-weight: 700;
            color: #F8FAFC;
            margin-top: 6px;
        }
        .pos { color: #34D399 !important; }
        .neg { color: #FB7185 !important; }

        /* Lower Panels */
        .lq-panel {
            background: #111827;
            border: 1px solid #1E293B;
            border-radius: 12px;
            padding: 18px 20px;
            margin-bottom: 14px;
        }
        .lq-panel-head {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 10px;
        }
        .lq-panel-title {
            font-size: 0.95rem;
            font-weight: 700;
            color: #F8FAFC;
            margin: 0;
        }
        .lq-panel-tag {
            font-size: 0.75rem;
            color: #64748B;
        }
        .lq-panel-note {
            font-size: 0.85rem;
            color: #94A3B8;
            margin: 4px 0 0 0;
        }
        .lq-kv-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 10px 0;
            border-bottom: 1px solid #1E293B;
            font-size: 0.86rem;
        }
        .lq-kv-row:last-child {
            border-bottom: none;
            padding-bottom: 2px;
        }
        .lq-kv-k { color: #94A3B8; }
        .lq-kv-v {
            font-family: 'JetBrains Mono', monospace;
            font-weight: 600;
            color: #F8FAFC;
        }

        @media (max-width: 1200px) {
            .lq-grid-6 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
        }
        @media (max-width: 768px) {
            .lq-grid-3, .lq-grid-6 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_v2_strike_table(df_sum: pd.DataFrame, price_min: int, price_max: int) -> None:
    if df_sum is None or df_sum.empty:
        return
    st.dataframe(df_sum, use_container_width=True, hide_index=True)


def render_v2_trade_log(df_trades: pd.DataFrame) -> None:
    if df_trades is None or df_trades.empty:
        return
    st.dataframe(df_trades, use_container_width=True, hide_index=True)
