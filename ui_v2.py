import pandas as pd
import plotly.graph_objects as go
import streamlit as st


def inject_v2_theme() -> None:
    st.markdown(
        """
        <style>
        :root {
            --lq-navy: #071B49;
            --lq-royal: #175CFF;
            --lq-sky: #EAF3FF;
            --lq-white: #FFFFFF;
            --lq-bg: #F4F7FC;
            --lq-green: #0CA66A;
            --lq-red: #E53945;
            --lq-orange: #F59E0B;
            --lq-purple: #7545E8;
            --lq-text: #0B1936;
            --lq-muted: #5A6B8C;
            --lq-border: #DCE5F2;
        }

        .stApp {
            background-color: var(--lq-bg) !important;
            color: var(--lq-text) !important;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        }

        .block-container {
            max-width: 1440px;
            padding-top: 1.15rem;
            padding-bottom: 2.2rem;
        }

        /* Sidebar Deep Navy Terminal */
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #071B49 0%, #0A2563 55%, #051333 100%) !important;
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
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid transparent;
            border-radius: 10px;
            padding: 7px 11px;
            transition: all 0.15s ease;
        }
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label:hover {
            background: rgba(23, 92, 255, 0.28);
            border-color: rgba(234, 243, 255, 0.28);
        }
        section[data-testid="stSidebar"] .stButton > button {
            background: linear-gradient(135deg, rgba(23, 92, 255, 0.28), rgba(23, 92, 255, 0.14)) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(255, 255, 255, 0.22) !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
        }
        section[data-testid="stSidebar"] .stButton > button:hover {
            background: #175CFF !important;
            border-color: #EAF3FF !important;
        }

        .lq-sb-brand {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 14px;
            border-radius: 14px;
            background: linear-gradient(135deg, rgba(23, 92, 255, 0.35), rgba(117, 69, 232, 0.22));
            border: 1px solid rgba(255, 255, 255, 0.16);
            margin-bottom: 14px;
        }
        .lq-sb-logo {
            width: 44px;
            height: 44px;
            border-radius: 12px;
            background: linear-gradient(135deg, #175CFF 0%, #7545E8 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 23px;
            box-shadow: 0 6px 16px rgba(23, 92, 255, 0.38);
            flex-shrink: 0;
        }
        .lq-sb-name {
            font-size: 16px;
            font-weight: 800;
            letter-spacing: 0.03em;
            color: #FFFFFF;
            line-height: 1.15;
        }
        .lq-sb-tag {
            font-size: 10px;
            font-weight: 700;
            letter-spacing: 0.08em;
            color: #9EC0FF;
            margin-top: 3px;
        }
        .lq-sb-footer {
            margin-top: 16px;
            padding: 12px 14px;
            border-radius: 12px;
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(255, 255, 255, 0.14);
        }
        .lq-sb-user {
            font-size: 13.5px;
            font-weight: 700;
            color: #FFFFFF;
        }
        .lq-sb-meta {
            font-size: 11px;
            color: #B8C7E6;
            margin-top: 2px;
        }

        /* Top Header */
        .lq-top-header {
            background: #FFFFFF;
            border: 1px solid var(--lq-border);
            border-radius: 16px;
            padding: 16px 22px;
            box-shadow: 0 8px 24px rgba(7, 27, 73, 0.05);
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            margin-bottom: 12px;
        }
        .lq-main-title {
            font-size: 24px;
            font-weight: 800;
            color: var(--lq-navy);
            margin: 0;
            line-height: 1.2;
        }
        .lq-sub-title {
            font-size: 11.5px;
            font-weight: 700;
            letter-spacing: 0.07em;
            color: var(--lq-royal);
            margin: 3px 0 0 0;
        }
        .lq-badge-row {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            align-items: center;
        }
        .lq-badge {
            padding: 6px 12px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.04em;
            border: 1px solid transparent;
        }
        .lq-b-green { background: #E6F8F0; color: #0CA66A; border-color: #A7E7CB; }
        .lq-b-red { background: #FDECEC; color: #E53945; border-color: #F8B8BD; }
        .lq-b-orange { background: #FEF4E3; color: #D97706; border-color: #FCD68A; }
        .lq-b-blue { background: #EAF3FF; color: #175CFF; border-color: #B8D4FF; }
        .lq-b-navy { background: #071B49; color: #FFFFFF; border-color: #071B49; }

        /* Discipline Banner */
        .lq-banner {
            background: linear-gradient(100deg, #071B49 0%, #175CFF 72%, #2B6EFF 100%);
            border-radius: 14px;
            padding: 13px 20px;
            color: #FFFFFF;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 14px;
            box-shadow: 0 10px 22px rgba(23, 92, 255, 0.16);
        }
        .lq-banner-title {
            font-size: 12.5px;
            font-weight: 800;
            letter-spacing: 0.08em;
            color: #EAF3FF;
        }
        .lq-banner-quote {
            font-size: 12.5px;
            font-style: italic;
            color: #FFFFFF;
            opacity: 0.95;
        }

        /* Mode Control Panel */
        .lq-mode-panel {
            background: #FFFFFF;
            border: 1px solid var(--lq-border);
            border-radius: 14px;
            padding: 12px 18px;
            box-shadow: 0 6px 18px rgba(7, 27, 73, 0.04);
            margin-bottom: 14px;
        }
        .lq-mode-label {
            font-size: 11px;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--lq-muted);
            margin-bottom: 6px;
        }

        /* 3 Capital Summary Cards */
        .lq-cap-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 14px;
            margin-bottom: 14px;
        }
        .lq-cap-card {
            border-radius: 16px;
            padding: 18px 20px;
            color: #FFFFFF;
            box-shadow: 0 10px 24px rgba(7, 27, 73, 0.1);
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            min-height: 112px;
        }
        .lq-cap-blue {
            background: linear-gradient(135deg, #071B49 0%, #175CFF 100%);
        }
        .lq-cap-purple {
            background: linear-gradient(135deg, #4C1D95 0%, #7545E8 100%);
        }
        .lq-cap-orange {
            background: linear-gradient(135deg, #B45309 0%, #F59E0B 100%);
        }
        .lq-cap-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 11.5px;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            opacity: 0.92;
        }
        .lq-cap-val {
            font-size: 25px;
            font-weight: 800;
            margin-top: 8px;
            letter-spacing: -0.01em;
        }

        /* 6 Performance KPI Cards */
        .lq-perf-grid {
            display: grid;
            grid-template-columns: repeat(6, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 16px;
        }
        .lq-perf-card {
            background: #FFFFFF;
            border: 1px solid var(--lq-border);
            border-radius: 14px;
            padding: 14px 15px;
            box-shadow: 0 6px 16px rgba(7, 27, 73, 0.04);
        }
        .lq-p-blue { border-top: 4px solid #175CFF; }
        .lq-p-green { border-top: 4px solid #0CA66A; }
        .lq-p-red { border-top: 4px solid #E53945; }
        .lq-p-orange { border-top: 4px solid #F59E0B; }
        .lq-p-purple { border-top: 4px solid #7545E8; }

        .lq-perf-title {
            font-size: 10.5px;
            font-weight: 700;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            color: var(--lq-muted);
            margin-bottom: 6px;
        }
        .lq-perf-val {
            font-size: 20px;
            font-weight: 800;
        }
        .lq-c-blue { color: #175CFF; }
        .lq-c-green { color: #0CA66A; }
        .lq-c-red { color: #E53945; }
        .lq-c-orange { color: #D97706; }
        .lq-c-purple { color: #7545E8; }

        /* Surface Cards & Section Headers */
        .lq-card {
            background: #FFFFFF;
            border: 1px solid var(--lq-border);
            border-radius: 16px;
            padding: 18px 20px;
            box-shadow: 0 8px 22px rgba(7, 27, 73, 0.04);
            margin-bottom: 14px;
        }
        .lq-sec-head {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
            margin: 16px 0 10px 0;
        }
        .lq-sec-title {
            font-size: 15.5px;
            font-weight: 800;
            color: var(--lq-navy);
            margin: 0;
        }
        .lq-kv-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 7px 0;
            border-bottom: 1px solid #EEF2F9;
            font-size: 13px;
        }
        .lq-kv-row:last-child { border-bottom: none; }
        .lq-kv-k { color: var(--lq-muted); font-weight: 600; }
        .lq-kv-v { color: var(--lq-navy); font-weight: 700; }

        @media (max-width: 1150px) {
            .lq-perf-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
        }
        @media (max-width: 768px) {
            .lq-cap-grid { grid-template-columns: 1fr; }
            .lq-perf-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_market_overview_card(index_name: str, spot_info: dict) -> None:
    st.markdown(
        f"""
        <div class="lq-sec-head" style="margin-top:0;">
            <p class="lq-sec-title">📈 {index_name} Market Overview</p>
            <span class="lq-badge lq-b-blue">LIVE DHAN INTRADAY</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    ltp = spot_info.get("ltp")
    if ltp is None:
        st.info(f"Live intraday market candles for {index_name} are not available for the selected date.")
        return

    chg = spot_info.get("chg", 0.0) or 0.0
    pct = spot_info.get("pct", 0.0) or 0.0
    high = spot_info.get("high")
    low = spot_info.get("low")
    prev_close = spot_info.get("prev_close")
    df = spot_info.get("df")

    is_up = chg >= 0
    chg_color = "#0CA66A" if is_up else "#E53945"
    chg_sign = "+" if chg > 0 else ""

    m1, m2, m3, m4 = st.columns(4)
    m1.metric(f"{index_name} LTP", f"{ltp:,.2f}", f"{chg_sign}{chg:,.2f} ({chg_sign}{pct:.2f}%)")
    m2.metric("Day High", f"{high:,.2f}" if high is not None else "—")
    m3.metric("Day Low", f"{low:,.2f}" if low is not None else "—")
    m4.metric("Prev Close", f"{prev_close:,.2f}" if prev_close is not None else "—")

    if df is not None and not df.empty and "close" in df.columns:
        x_vals = df["timestamp"] if "timestamp" in df.columns else df.index
        y_vals = df["close"].astype(float)
        line_color = "#0CA66A" if float(y_vals.iloc[-1]) >= float(y_vals.iloc[0]) else "#E53945"
        fill_rgba = "rgba(12, 166, 106, 0.12)" if line_color == "#0CA66A" else "rgba(229, 57, 69, 0.12)"

        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=y_vals,
                mode="lines",
                name=index_name,
                line=dict(color=line_color, width=2.4),
                fill="tozeroy",
                fillcolor=fill_rgba,
                hovertemplate="Time: %{x}<br>Price: %{y:,.2f}<extra></extra>",
            )
        )
        fig.update_layout(
            height=245,
            margin=dict(l=8, r=12, t=10, b=8),
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#F9FBFF",
            hovermode="x unified",
            xaxis=dict(
                title="Time (IST)",
                showgrid=True,
                gridcolor="#EDF2FA",
                tickfont=dict(size=10.5, color="#5A6B8C"),
            ),
            yaxis=dict(
                title="Index Level",
                showgrid=True,
                gridcolor="#EDF2FA",
                tickformat=",.0f",
                tickfont=dict(size=10.5, color="#5A6B8C"),
            ),
            showlegend=False,
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def render_v2_strike_table(df_sum: pd.DataFrame, price_min: int, price_max: int) -> None:
    if df_sum is None or df_sum.empty:
        st.info("No strikes matched the current filter.")
        return

    def _style_type(val):
        if val == "CE":
            return "color: #175CFF; font-weight: 700; background-color: #EAF3FF;"
        if val == "PE":
            return "color: #7545E8; font-weight: 700; background-color: #F3EEFF;"
        return ""

    def _style_range(val):
        s = str(val)
        if "IN RANGE" in s or "✅" in s:
            return "color: #0CA66A; font-weight: 700;"
        return "color: #5A6B8C;"

    def _style_pnl(val):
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
        styled = styled.map(_style_type, subset=["Option Type"])
    if "Premium Filter" in df_sum.columns:
        styled = styled.map(_style_range, subset=["Premium Filter"])
    if "Net P&L" in df_sum.columns:
        styled = styled.map(_style_pnl, subset=["Net P&L"])

    st.dataframe(styled, use_container_width=True, hide_index=True)


def render_v2_trade_log(df_trades: pd.DataFrame) -> None:
    if df_trades is None or df_trades.empty:
        st.info("No trades generated for the selected date and filters.")
        return

    def _style_pnl(val):
        try:
            v = float(val)
            if v > 0:
                return "color: #0CA66A; font-weight: 700;"
            if v < 0:
                return "color: #E53945; font-weight: 700;"
        except Exception:
            pass
        return ""

    def _style_status(val):
        s = str(val)
        if "TARGET" in s:
            return "color: #0CA66A; font-weight: 700;"
        if "SL" in s:
            return "color: #E53945; font-weight: 700;"
        return "color: #175CFF; font-weight: 600;"

    styled = df_trades.style
    if "Profit/Loss" in df_trades.columns:
        styled = styled.map(_style_pnl, subset=["Profit/Loss"])
    if "Order Status" in df_trades.columns:
        styled = styled.map(_style_status, subset=["Order Status"])

    st.dataframe(styled, use_container_width=True, hide_index=True)
