import pandas as pd
import streamlit as st


def inject_v2_theme() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

        div[data-testid="stToolbar"] { display: none !important; }
        div[data-testid="stDecoration"] { display: none !important; }
        div[data-testid="stStatusWidget"] { display: none !important; }
        div[data-testid="stBottom"] { display: none !important; }
        #MainMenu, footer { visibility: hidden; }

        html, body, .stApp {
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            background-color: #F4F7FC !important;
            color: #0F172A !important;
        }
        .block-container {
            max-width: 1480px;
            padding-top: 0.85rem !important;
            padding-bottom: 1.8rem !important;
        }

        /* Sidebar */
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #091E4E 0%, #061436 55%, #030A1C 100%) !important;
            border-right: 1px solid rgba(255, 255, 255, 0.08) !important;
        }
        section[data-testid="stSidebar"] .stMarkdown p,
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label span {
            color: #CBD5E1 !important;
            font-size: 0.86rem;
            font-weight: 500;
        }
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] {
            gap: 4px;
        }
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label {
            border-radius: 10px;
            padding: 8px 12px;
            margin: 1px 0;
            border: 1px solid transparent;
            transition: all 0.15s ease;
        }
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label:hover {
            background: rgba(255, 255, 255, 0.08);
            color: #FFFFFF !important;
        }
        section[data-testid="stSidebar"] .stExpander {
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid rgba(255, 255, 255, 0.09);
            border-radius: 10px;
            margin-top: 8px;
        }
        section[data-testid="stSidebar"] .stExpander summary {
            color: #E2E8F0 !important;
            font-weight: 600;
            font-size: 0.84rem;
        }
        section[data-testid="stSidebar"] .stButton > button {
            background: rgba(255, 255, 255, 0.08) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(255, 255, 255, 0.14) !important;
            border-radius: 9px !important;
            font-weight: 600 !important;
        }
        section[data-testid="stSidebar"] .stButton > button:hover {
            background: #2563EB !important;
            border-color: #3B82F6 !important;
        }

        .lq-sb-top {
            text-align: center;
            padding: 6px 8px 12px 8px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.1);
            margin-bottom: 10px;
        }
        .lq-sb-lion {
            width: 58px;
            height: 58px;
            margin: 0 auto 6px auto;
            border-radius: 16px;
            background: linear-gradient(135deg, #F59E0B 0%, #EA580C 50%, #2563EB 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 30px;
            box-shadow: 0 8px 20px rgba(0, 0, 0, 0.35);
        }
        .lq-sb-title {
            font-size: 1.05rem;
            font-weight: 800;
            color: #FFFFFF;
            letter-spacing: 0.02em;
        }
        .lq-sb-sub {
            font-size: 0.66rem;
            font-weight: 700;
            letter-spacing: 0.09em;
            color: #93C5FD;
            text-transform: uppercase;
            margin-top: 2px;
        }
        .lq-sb-user {
            margin-top: 14px;
            padding: 12px;
            border-radius: 14px;
            background: rgba(255, 255, 255, 0.07);
            border: 1px solid rgba(255, 255, 255, 0.12);
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .lq-sb-avatar {
            width: 38px;
            height: 38px;
            border-radius: 10px;
            background: linear-gradient(135deg, #2563EB, #7C3AED);
            color: #FFFFFF;
            font-weight: 800;
            font-size: 0.85rem;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }
        .lq-sb-uname { font-size: 0.86rem; font-weight: 700; color: #FFFFFF; }
        .lq-sb-plan { font-size: 0.72rem; font-weight: 600; color: #FBBF24; }
        .lq-sb-ver {
            text-align: center;
            font-size: 0.7rem;
            color: #64748B;
            margin-top: 10px;
        }

        /* Top Bar */
        .lq-topbar {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 12px 18px;
            box-shadow: 0 4px 16px rgba(15, 23, 42, 0.04);
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            margin-bottom: 10px;
        }
        .lq-tb-left { display: flex; align-items: center; gap: 12px; }
        .lq-tb-logo {
            width: 44px;
            height: 44px;
            border-radius: 12px;
            background: linear-gradient(135deg, #1D4ED8 0%, #F59E0B 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 24px;
        }
        .lq-tb-h1 {
            font-size: 1.35rem;
            font-weight: 800;
            color: #0F172A;
            margin: 0;
            line-height: 1.15;
        }
        .lq-tb-sub {
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            color: #2563EB;
            margin-top: 2px;
        }
        .lq-pills { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
        .lq-pill {
            padding: 5px 12px;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.03em;
        }
        .pill-run { background: #DCFCE7; color: #15803D; border: 1px solid #86EFAC; }
        .pill-stop { background: #FEF3C7; color: #B45309; border: 1px solid #FDE68A; }
        .pill-conn { background: #D1FAE5; color: #047857; border: 1px solid #6EE7B7; }
        .pill-disc { background: #FEE2E2; color: #B91C1C; border: 1px solid #FCA5A5; }
        .pill-closed { background: #FFE4E6; color: #BE123C; border: 1px solid #FDA4AF; }
        .pill-open { background: #DCFCE7; color: #15803D; border: 1px solid #86EFAC; }

        /* Discipline Strip */
        .lq-strip {
            background: linear-gradient(90deg, #E8EEFF 0%, #F1EAFE 65%, #F8FAFC 100%);
            border: 1px solid #DBEAFE;
            border-radius: 14px;
            padding: 6px 16px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 12px;
        }
        .lq-strip-badge {
            background: linear-gradient(90deg, #1D4ED8 0%, #4338CA 100%);
            color: #FFFFFF;
            font-size: 0.74rem;
            font-weight: 800;
            letter-spacing: 0.05em;
            padding: 6px 14px;
            border-radius: 999px;
        }
        .lq-strip-quote {
            font-size: 0.82rem;
            font-style: italic;
            color: #334155;
        }

        /* Mode Switch Bar */
        .lq-modes {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 14px;
            padding: 10px 16px;
            margin-bottom: 12px;
        }

        /* 3 Capital Gradient Cards */
        .lq-cap-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 12px;
        }
        .lq-cap-card {
            border-radius: 16px;
            padding: 15px 18px;
            display: flex;
            align-items: center;
            gap: 14px;
            box-shadow: 0 6px 18px rgba(15, 23, 42, 0.06);
        }
        .cap-blue {
            background: linear-gradient(125deg, #2563EB 0%, #1D4ED8 100%);
            color: #FFFFFF;
        }
        .cap-purple {
            background: linear-gradient(125deg, #F3E8FF 0%, #E9D5FF 100%);
            border: 1px solid #D8B4FE;
            color: #1E1B4B;
        }
        .cap-amber {
            background: linear-gradient(125deg, #FEF3C7 0%, #FDE68A 100%);
            border: 1px solid #FCD34D;
            color: #451A03;
        }
        .lq-cap-ico {
            width: 44px;
            height: 44px;
            border-radius: 12px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 20px;
            font-weight: 800;
            flex-shrink: 0;
        }
        .cap-blue .lq-cap-ico { background: rgba(255, 255, 255, 0.2); color: #FFFFFF; }
        .cap-purple .lq-cap-ico { background: #A855F7; color: #FFFFFF; }
        .cap-amber .lq-cap-ico { background: #F59E0B; color: #FFFFFF; }
        .lq-cap-lbl { font-size: 0.78rem; font-weight: 700; opacity: 0.92; }
        .lq-cap-num { font-size: 1.5rem; font-weight: 800; margin-top: 2px; }

        /* 6 KPI Cards */
        .lq-kpi6 {
            display: grid;
            grid-template-columns: repeat(6, minmax(0, 1fr));
            gap: 10px;
            margin-bottom: 14px;
        }
        .lq-kpi6-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 14px;
            padding: 12px 12px;
            text-align: center;
            box-shadow: 0 3px 12px rgba(15, 23, 42, 0.03);
        }
        .lq-kpi6-top {
            font-size: 0.72rem;
            font-weight: 700;
            color: #475569;
            margin-bottom: 6px;
        }
        .lq-kpi6-val {
            font-size: 1.25rem;
            font-weight: 800;
            color: #0F172A;
        }
        .c-blue { color: #2563EB !important; }
        .c-green { color: #16A34A !important; }
        .c-red { color: #DC2626 !important; }
        .c-amber { color: #D97706 !important; }
        .c-indigo { color: #4F46E5 !important; }

        /* Cards */
        .lq-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 16px 18px;
            box-shadow: 0 5px 18px rgba(15, 23, 42, 0.04);
            margin-bottom: 14px;
        }
        .lq-card-hdr {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
            margin-bottom: 12px;
        }
        .lq-card-title {
            font-size: 1rem;
            font-weight: 800;
            color: #0F172A;
            margin: 0;
        }
        .lq-live-pill {
            background: #DCFCE7;
            color: #15803D;
            border: 1px solid #86EFAC;
            border-radius: 999px;
            padding: 4px 11px;
            font-size: 0.7rem;
            font-weight: 800;
        }
        .lq-upd-txt { font-size: 0.76rem; color: #64748B; font-weight: 600; }

        /* Right Rail Spot Card */
        .lq-spot-price { font-size: 1.85rem; font-weight: 800; color: #0F172A; line-height: 1.1; }
        .lq-spot-chg { font-size: 0.85rem; font-weight: 700; color: #16A34A; margin-top: 4px; }
        .lq-hl-bar {
            display: flex;
            justify-content: space-between;
            background: #F0FDF4;
            border: 1px solid #BBF7D0;
            border-radius: 9px;
            padding: 7px 12px;
            font-size: 0.76rem;
            font-weight: 700;
            color: #166534;
            margin-top: 10px;
        }

        /* Right Rail Blue-Header Cards */
        .lq-side-box {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            overflow: hidden;
            box-shadow: 0 5px 18px rgba(15, 23, 42, 0.04);
            margin-bottom: 14px;
        }
        .lq-side-hdr {
            background: linear-gradient(90deg, #1D4ED8 0%, #2563EB 100%);
            color: #FFFFFF;
            padding: 11px 16px;
            font-size: 0.9rem;
            font-weight: 800;
        }
        .lq-side-body { padding: 12px 16px; }
        .lq-perf-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 9px 10px;
            border-radius: 10px;
            margin-bottom: 6px;
            font-size: 0.84rem;
            font-weight: 600;
        }
        .lq-perf-tot {
            background: #DCFCE7;
            color: #166534;
            font-weight: 800;
        }
        .lq-perf-badge-pos {
            background: #DCFCE7;
            color: #15803D;
            padding: 3px 9px;
            border-radius: 8px;
            font-weight: 800;
            font-size: 0.8rem;
        }
        .lq-active-pill {
            background: #DBEAFE;
            color: #1D4ED8;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.7rem;
            font-weight: 800;
        }

        /* Bottom Banner */
        .lq-footer-hero {
            position: relative;
            border-radius: 18px;
            padding: 24px 28px;
            background: linear-gradient(95deg, #1E1B4B 0%, #312E81 35%, #D97706 80%, #F59E0B 100%);
            color: #FFFFFF;
            text-align: center;
            box-shadow: 0 10px 26px rgba(15, 23, 42, 0.14);
            margin-top: 8px;
        }
        .lq-fh-title { font-size: 1.45rem; font-weight: 900; letter-spacing: 0.02em; }
        .lq-fh-sub { font-size: 0.88rem; font-weight: 600; color: #FEF3C7; margin-top: 4px; }

        @media (max-width: 1150px) {
            .lq-kpi6 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
        }
        @media (max-width: 768px) {
            .lq-cap-grid { grid-template-columns: 1fr; }
            .lq-kpi6 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_v2_strike_table(df_sum: pd.DataFrame, price_min: int, price_max: int) -> None:
    if df_sum is None or df_sum.empty:
        st.info("No strikes matched the current filter.")
        return

    def _style_type(val):
        if val == "CE":
            return "background-color: #DCFCE7; color: #15803D; font-weight: 700;"
        if val == "PE":
            return "background-color: #FEE2E2; color: #B91C1C; font-weight: 700;"
        return ""

    def _style_tag(val):
        s = str(val)
        if "ATM" in s:
            return "background-color: #FEF3C7; color: #B45309; font-weight: 700;"
        return "background-color: #E0E7FF; color: #3730A3; font-weight: 700;"

    def _style_filter(val):
        if "IN RANGE" in str(val):
            return "background-color: #DCFCE7; color: #15803D; font-weight: 700;"
        return "color: #64748B;"

    def _style_pnl(val):
        try:
            v = float(val)
            if v > 0:
                return "color: #15803D; font-weight: 700;"
            if v < 0:
                return "color: #DC2626; font-weight: 700;"
        except Exception:
            pass
        return ""

    styled = df_sum.style
    if "Option Type" in df_sum.columns:
        styled = styled.map(_style_type, subset=["Option Type"])
    if "Tag" in df_sum.columns:
        styled = styled.map(_style_tag, subset=["Tag"])
    if "Premium Filter" in df_sum.columns:
        styled = styled.map(_style_filter, subset=["Premium Filter"])
    if "Net P&L" in df_sum.columns:
        styled = styled.map(_style_pnl, subset=["Net P&L"])

    st.dataframe(styled, use_container_width=True, hide_index=True)


def render_v2_trade_log(df_trades: pd.DataFrame) -> None:
    if df_trades is None or df_trades.empty:
        st.info("No trades generated for the selected date and filters.")
        return
    st.dataframe(df_trades, use_container_width=True, hide_index=True)


def render_bottom_banner() -> None:
    st.markdown(
        """
        <div class="lq-footer-hero">
            <div class="lq-fh-title">🦁 LEO QUANTA ⚡</div>
            <div class="lq-fh-sub">Algo Trading &nbsp;|&nbsp; Discipline &nbsp;|&nbsp; Capital Protection</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
