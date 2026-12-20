import pandas as pd
import plotly.graph_objects as go
import streamlit as st


def inject_v2_theme() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #F4F7FC !important;
            color: #071B49 !important;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        }
        .block-container {
            max-width: 1460px;
            padding-top: 0.95rem;
            padding-bottom: 1.8rem;
        }

        /* Deep Navy Sidebar */
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #071B49 0%, #0A2563 58%, #051230 100%) !important;
            border-right: 1px solid rgba(255, 255, 255, 0.12);
        }
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] .stMarkdown p,
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label span {
            color: #FFFFFF !important;
        }
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] {
            gap: 3px;
        }
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label {
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid transparent;
            border-radius: 9px;
            padding: 6px 10px;
            font-size: 13px;
        }
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label:hover {
            background: rgba(23, 92, 255, 0.35);
            border-color: rgba(234, 243, 255, 0.35);
        }
        section[data-testid="stSidebar"] .stButton > button {
            background: linear-gradient(135deg, #175CFF 0%, #7545E8 100%) !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 9px !important;
            font-weight: 700 !important;
        }

        .lq-sb-brand {
            display: flex;
            align-items: center;
            gap: 11px;
            padding: 13px;
            border-radius: 13px;
            background: linear-gradient(135deg, rgba(23, 92, 255, 0.42), rgba(117, 69, 232, 0.32));
            border: 1px solid rgba(255, 255, 255, 0.18);
            margin-bottom: 12px;
        }
        .lq-sb-lion {
            width: 42px;
            height: 42px;
            border-radius: 11px;
            background: linear-gradient(135deg, #175CFF, #7545E8);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 22px;
            flex-shrink: 0;
        }
        .lq-sb-title {
            font-size: 15.5px;
            font-weight: 800;
            color: #FFFFFF;
            line-height: 1.15;
        }
        .lq-sb-sub {
            font-size: 9.5px;
            font-weight: 700;
            letter-spacing: 0.08em;
            color: #EAF3FF;
            margin-top: 2px;
        }
        .lq-sb-profile {
            margin-top: 14px;
            padding: 12px;
            border-radius: 12px;
            background: rgba(255, 255, 255, 0.07);
            border: 1px solid rgba(255, 255, 255, 0.14);
        }
        .lq-sb-u { font-size: 13px; font-weight: 700; color: #FFFFFF; }
        .lq-sb-m { font-size: 11px; color: #C7D7F5; margin-top: 2px; }

        /* Top Header */
        .lq-header {
            background: #FFFFFF;
            border: 1px solid #DCE5F2;
            border-radius: 15px;
            padding: 14px 20px;
            box-shadow: 0 8px 22px rgba(7, 27, 73, 0.06);
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            margin-bottom: 10px;
        }
        .lq-h-left { display: flex; align-items: center; gap: 12px; }
        .lq-h-icon {
            width: 42px;
            height: 42px;
            border-radius: 11px;
            background: linear-gradient(135deg, #175CFF 0%, #7545E8 100%);
            color: #FFFFFF;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 21px;
            font-weight: 800;
        }
        .lq-h-title {
            font-size: 22px;
            font-weight: 900;
            background: linear-gradient(90deg, #071B49 0%, #175CFF 55%, #7545E8 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin: 0;
            line-height: 1.15;
        }
        .lq-h-sub {
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 0.07em;
            color: #175CFF;
            margin: 2px 0 0 0;
        }
        .lq-pills { display: flex; align-items: center; flex-wrap: wrap; gap: 7px; }
        .lq-pill {
            padding: 5px 11px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: 800;
            border: 1px solid transparent;
        }
        .p-green { background: #E6F8F0; color: #0CA66A; border-color: #A8E6CB; }
        .p-red { background: #FDECEC; color: #E53945; border-color: #F7B7BD; }
        .p-orange { background: #FEF4E3; color: #D97706; border-color: #FCD588; }
        .p-blue { background: #EAF3FF; color: #175CFF; border-color: #B8D4FF; }
        .p-purple { background: #F3EEFF; color: #7545E8; border-color: #D7C6FF; }

        /* Discipline Banner */
        .lq-disc-banner {
            background: linear-gradient(95deg, #071B49 0%, #175CFF 55%, #7545E8 100%);
            border-radius: 13px;
            padding: 11px 18px;
            color: #FFFFFF;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
            margin-bottom: 12px;
            box-shadow: 0 8px 20px rgba(23, 92, 255, 0.16);
        }
        .lq-disc-bold { font-size: 12px; font-weight: 800; letter-spacing: 0.08em; color: #EAF3FF; }
        .lq-disc-sub { font-size: 12px; font-style: italic; color: #FFFFFF; }

        /* Mode Box */
        .lq-mode-box {
            background: #FFFFFF;
            border: 1px solid #DCE5F2;
            border-radius: 13px;
            padding: 10px 16px;
            box-shadow: 0 4px 14px rgba(7, 27, 73, 0.04);
            margin-bottom: 12px;
        }

        /* 3 Capital Cards */
        .lq-cap-row {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 12px;
        }
        .lq-cap-box {
            border-radius: 14px;
            padding: 15px 18px;
            color: #FFFFFF;
            box-shadow: 0 8px 20px rgba(7, 27, 73, 0.12);
        }
        .lq-cap-1 { background: linear-gradient(135deg, #071B49 0%, #175CFF 100%); }
        .lq-cap-2 { background: linear-gradient(135deg, #4318A8 0%, #7545E8 100%); }
        .lq-cap-3 { background: linear-gradient(135deg, #C2410C 0%, #F59E0B 100%); }
        .lq-cap-lbl { font-size: 11px; font-weight: 800; letter-spacing: 0.06em; text-transform: uppercase; opacity: 0.94; }
        .lq-cap-num { font-size: 23px; font-weight: 900; margin-top: 6px; }

        /* 6 KPI Cards */
        .lq-kpi-row {
            display: grid;
            grid-template-columns: repeat(6, minmax(0, 1fr));
            gap: 10px;
            margin-bottom: 14px;
        }
        .lq-kpi-box {
            background: #FFFFFF;
            border: 1px solid #DCE5F2;
            border-radius: 12px;
            padding: 12px 14px;
            box-shadow: 0 4px 14px rgba(7, 27, 73, 0.04);
        }
        .k-blue { border-top: 4px solid #175CFF; }
        .k-green { border-top: 4px solid #0CA66A; }
        .k-red { border-top: 4px solid #E53945; }
        .k-orange { border-top: 4px solid #F59E0B; }
        .k-purple { border-top: 4px solid #7545E8; }

        .lq-kpi-lbl { font-size: 10px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em; color: #5A6B8C; margin-bottom: 4px; }
        .lq-kpi-num { font-size: 19px; font-weight: 900; }
        .c-blue { color: #175CFF; }
        .c-green { color: #0CA66A; }
        .c-red { color: #E53945; }
        .c-orange { color: #D97706; }
        .c-purple { color: #7545E8; }

        /* Colourful Section Headline Ribbons */
        .lq-headline-bar {
            border-radius: 11px;
            padding: 9px 14px;
            margin-bottom: 10px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
        }
        .hl-royal {
            background: linear-gradient(90deg, #EAF3FF 0%, #F4F8FF 100%);
            border-left: 5px solid #175CFF;
        }
        .hl-royal .lq-hl-text { color: #175CFF; }

        .hl-emerald {
            background: linear-gradient(90deg, #E6F8F0 0%, #F3FCF8 100%);
            border-left: 5px solid #0CA66A;
        }
        .hl-emerald .lq-hl-text { color: #0CA66A; }

        .hl-purple {
            background: linear-gradient(90deg, #F3EEFF 0%, #FAF7FF 100%);
            border-left: 5px solid #7545E8;
        }
        .hl-purple .lq-hl-text { color: #7545E8; }

        .hl-amber {
            background: linear-gradient(90deg, #FEF4E3 0%, #FFFBF3 100%);
            border-left: 5px solid #F59E0B;
        }
        .hl-amber .lq-hl-text { color: #D97706; }

        .hl-navy {
            background: linear-gradient(90deg, #071B49 0%, #175CFF 100%);
            border-left: 5px solid #7545E8;
        }
        .hl-navy .lq-hl-text { color: #FFFFFF; }

        .lq-hl-text {
            font-size: 14px;
            font-weight: 800;
            letter-spacing: 0.02em;
            margin: 0;
        }

        /* Surface Cards */
        .lq-panel {
            background: #FFFFFF;
            border: 1px solid #DCE5F2;
            border-radius: 14px;
            padding: 15px 18px;
            box-shadow: 0 6px 18px rgba(7, 27, 73, 0.04);
            margin-bottom: 12px;
        }
        .lq-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 6px 0;
            border-bottom: 1px solid #EDF2FA;
            font-size: 12.5px;
        }
        .lq-row:last-child { border-bottom: none; }
        .lq-rk { color: #5A6B8C; font-weight: 600; }
        .lq-rv { color: #071B49; font-weight: 700; }

        .lq-bottom-banner {
            margin-top: 14px;
            border-radius: 15px;
            padding: 18px 24px;
            background: linear-gradient(110deg, #071B49 0%, #175CFF 55%, #7545E8 100%);
            color: #FFFFFF;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            box-shadow: 0 10px 24px rgba(7, 27, 73, 0.14);
        }
        .lq-bot-brand { font-size: 17px; font-weight: 800; letter-spacing: 0.04em; }
        .lq-bot-pillars { font-size: 12px; font-weight: 700; letter-spacing: 0.06em; color: #EAF3FF; }

        @media (max-width: 1150px) {
            .lq-kpi-row { grid-template-columns: repeat(3, minmax(0, 1fr)); }
        }
        @media (max-width: 768px) {
            .lq-cap-row { grid-template-columns: 1fr; }
            .lq-kpi-row { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_headline(title: str, tone: str = "royal", right_html: str = "") -> None:
    tone_map = {
        "royal": "hl-royal",
        "emerald": "hl-emerald",
        "purple": "hl-purple",
        "amber": "hl-amber",
        "navy": "hl-navy",
    }
    cls = tone_map.get(tone, "hl-royal")
    st.markdown(
        f"""
        <div class="lq-headline-bar {cls}">
            <p class="lq-hl-text">{title}</p>
            <div>{right_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_nifty_market_card(spot_info: dict) -> None:
    st.markdown('<div class="lq-panel">', unsafe_allow_html=True)
    render_headline("📈 NIFTY 50 Market Overview", "royal", '<span class="lq-pill p-blue">LIVE NSE</span>')

    ltp = spot_info.get("ltp")
    if ltp is None:
        st.info("Live NIFTY 50 data is unavailable for the selected date.")
        st.markdown("</div>", unsafe_allow_html=True)
        return

    chg = spot_info.get("chg", 0.0) or 0.0
    pct = spot_info.get("pct", 0.0) or 0.0
    high = spot_info.get("high")
    low = spot_info.get("low")
    df = spot_info.get("df")
    sign = "+" if chg > 0 else ""

    m1, m2, m3 = st.columns(3)
    m1.metric("NIFTY 50", f"{ltp:,.2f}", f"{sign}{chg:,.2f} ({sign}{pct:.2f}%)")
    m2.metric("Intraday High", f"{high:,.2f}" if high is not None else "—")
    m3.metric("Intraday Low", f"{low:,.2f}" if low is not None else "—")

    if df is not None and not df.empty and "close" in df.columns:
        x_vals = df["timestamp"] if "timestamp" in df.columns else df.index
        y_vals = df["close"].astype(float)
        is_pos = float(y_vals.iloc[-1]) >= float(y_vals.iloc[0])
        line_col = "#0CA66A" if is_pos else "#E53945"
        fill_col = "rgba(12, 166, 106, 0.12)" if is_pos else "rgba(229, 57, 69, 0.12)"

        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=y_vals,
                mode="lines",
                line=dict(color=line_col, width=2.2),
                fill="tozeroy",
                fillcolor=fill_col,
                hovertemplate="Time: %{x}<br>NIFTY: %{y:,.2f}<extra></extra>",
            )
        )
        fig.update_layout(
            height=175,
            margin=dict(l=4, r=8, t=6, b=4),
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#F8FAFF",
            hovermode="x unified",
            xaxis=dict(showgrid=True, gridcolor="#EDF2FA", tickfont=dict(size=10)),
            yaxis=dict(showgrid=True, gridcolor="#EDF2FA", tickformat=",.0f", tickfont=dict(size=10)),
            showlegend=False,
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    st.markdown("</div>", unsafe_allow_html=True)


def render_v2_strike_table(df_sum: pd.DataFrame, price_min: int, price_max: int) -> None:
    if df_sum is None or df_sum.empty:
        st.info("No strikes matched the current filter.")
        return

    def _opt_type_style(val):
        if val == "CE":
            return "color: #175CFF; font-weight: 700; background-color: #EAF3FF;"
        if val == "PE":
            return "color: #7545E8; font-weight: 700; background-color: #F3EEFF;"
        return ""

    def _range_style(val):
        if "IN RANGE" in str(val):
            return "color: #0CA66A; font-weight: 700;"
        return "color: #5A6B8C;"

    def _pnl_style(val):
        try:
            v = float(val)
            if v > 0:
                return "color: #0CA66A; font-weight: 700;"
            if v < 0:
                return "color: #E53945; font-weight: 700;"
        except Exception:
            pass
        return ""

    styled = df_sum.style
    if "Option Type" in df_sum.columns:
        styled = styled.map(_opt_type_style, subset=["Option Type"])
    if "Premium Filter" in df_sum.columns:
        styled = styled.map(_range_style, subset=["Premium Filter"])
    if "Net P&L" in df_sum.columns:
        styled = styled.map(_pnl_style, subset=["Net P&L"])

    st.dataframe(styled, use_container_width=True, hide_index=True)


def render_v2_trade_log(df_trades: pd.DataFrame) -> None:
    if df_trades is None or df_trades.empty:
        st.info("No trades generated for the selected date and filters.")
        return

    def _pnl_style(val):
        try:
            v = float(val)
            if v > 0:
                return "color: #0CA66A; font-weight: 700;"
            if v < 0:
                return "color: #E53945; font-weight: 700;"
        except Exception:
            pass
        return ""

    def _status_style(val):
        s = str(val)
        if "TARGET" in s:
            return "color: #0CA66A; font-weight: 700;"
        if "SL" in s:
            return "color: #E53945; font-weight: 700;"
        return "color: #175CFF; font-weight: 600;"

    styled = df_trades.style
    if "Profit/Loss" in df_trades.columns:
        styled = styled.map(_pnl_style, subset=["Profit/Loss"])
    if "Order Status" in df_trades.columns:
        styled = styled.map(_status_style, subset=["Order Status"])

    st.dataframe(styled, use_container_width=True, hide_index=True)


def render_bottom_banner() -> None:
    st.markdown(
        """
        <div class="lq-bottom-banner">
            <div class="lq-bot-brand">🦁 LEO QUANTA • ⛰️ SUNRISE TERMINAL</div>
            <div class="lq-bot-pillars">Algo Trading &nbsp;|&nbsp; Discipline &nbsp;|&nbsp; Capital Protection</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
