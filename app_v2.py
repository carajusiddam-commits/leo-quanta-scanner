from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
import pandas as pd
import streamlit as st

from auth_manager import require_login_and_token
from dhan_client import (
    get_dhan_client,
    load_dhan_scrip_master,
    get_option_chain_instruments,
    cached_prev_day_ohlc,
    fetch_fund_limits,
    cached_atm_strike,
    fetch_single_strike,
    execute_entries_auto,
)
from strategy import init_strike_state, process_strike_incremental
from ui_components import inject_theme, render_strike_table_html, render_trade_log_html

st.set_page_config(
    page_title="LEO QUANTA — Live DhanHQ Auto-Trading Bot",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_theme()

# =============================================================================
# LOGIN / REGISTRATION & 24-HOUR TOKEN VERIFICATION GATE
# =============================================================================
auth_user, dhan_client_id, dhan_access_token = require_login_and_token()


def is_nse_market_open() -> bool:
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    if now_ist.weekday() >= 5:
        return False
    mins = now_ist.hour * 60 + now_ist.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)


def get_market_badge() -> tuple[str, str]:
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    if now_ist.weekday() < 5:
        mins = now_ist.hour * 60 + now_ist.minute
        if (9 * 60 + 15) <= mins <= (15 * 60 + 30):
            return "NSE LIVE", "green"
        if (9 * 60) <= mins < (9 * 60 + 15):
            return "PRE-OPEN", "yellow"
    return "MARKET CLOSED", "red"


if "paper_trade_on" not in st.session_state:
    st.session_state["paper_trade_on"] = True
if "real_trade_on" not in st.session_state:
    st.session_state["real_trade_on"] = False
if "strike_state_cache" not in st.session_state:
    st.session_state["strike_state_cache"] = {}
if "active_state_key" not in st.session_state:
    st.session_state["active_state_key"] = ""


def on_paper_toggle():
    if st.session_state["paper_trade_on"]:
        st.session_state["real_trade_on"] = False


def on_real_toggle():
    if st.session_state["real_trade_on"]:
        st.session_state["paper_trade_on"] = False


# =============================================================================
# SIDEBAR CONTROLS
# =============================================================================
with st.sidebar:
    st.markdown(
        '<div class="sidebar-brand"><div class="sidebar-brand-title">LEO QUANTA ⚡</div>'
        '<div class="sidebar-brand-sub">Modular Auto-Trading Bot</div></div>',
        unsafe_allow_html=True,
    )
    with st.expander("👤 Account & Session", expanded=True):
        st.success(f"Logged in as **{auth_user}**")
        st.caption(f"Dhan ID: `{dhan_client_id}`")
        if st.button("Logout", use_container_width=True):
            st.session_state["auth_user"] = None
            st.session_state["token_verified"] = False
            st.rerun()
    with st.expander("⚙️ Scanner & ATM Settings", expanded=True):
        index_choice = st.selectbox("Index", ["NIFTY", "SENSEX"])
        lot_size = 65 if index_choice == "NIFTY" else 20
        strike_step = 50 if index_choice == "NIFTY" else 100
        scan_date = st.date_input("Scan Date", value=datetime.today().date())
        atm_mode = st.radio(
            "ATM Strike Selection",
            ["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"],
            index=0,
        )
        manual_atm = st.number_input("Manual ATM Strike", value=25700 if index_choice == "NIFTY" else 84500, step=strike_step)
    with st.expander("🎯 9:15 AM Strike Price Filter", expanded=True):
        price_min = st.number_input("Min 9:15 Price (₹)", value=100, step=10)
        price_max = st.number_input("Max 9:15 Price (₹)", value=200, step=10)
        filter_only_range = st.checkbox(f"Show ONLY ₹{price_min}–₹{price_max} Strikes", value=True)
        num_otm_itm = st.slider("Strikes Each Side (ATM ± N)", 1, 10, 5)
    with st.expander("📐 LEO Quanta Rules", expanded=False):
        risk_per_trade = st.number_input("Risk Per Trade (₹)", value=2500, step=500)
        target_amount = st.number_input("Target Profit (₹)", value=10000, step=500)
        max_sweep_depth = st.number_input("Max Sweep Depth (pts)", value=15.0, step=1.0)
        min_buffer = st.number_input("Min Buffer Above Pivot (pts)", value=5.0, step=0.5)
        auto_hide_weak = st.checkbox("Auto-hide weak entries (<1% move)", value=True)
        enable_same_min_cap = st.checkbox("Only 1 entry per minute (no duplicate minute entries)", value=True)
        max_entries_per_min = st.number_input("Max Entries Per Minute", min_value=1, max_value=20, value=1, step=1)
    with st.expander("⚡ Safety", expanded=True):
        auto_sl_live = st.checkbox("Auto-place SL order on Real Trade", value=True)

# Reset incremental strategy cache only when date/index/rules change
state_key = f"{scan_date}|{index_choice}|{risk_per_trade}|{target_amount}|{max_sweep_depth}|{min_buffer}|{auto_hide_weak}"
if st.session_state["active_state_key"] != state_key:
    st.session_state["strike_state_cache"] = {}
    st.session_state["active_state_key"] = state_key

# =============================================================================
# HEADER & DUAL MUTUALLY EXCLUSIVE TOGGLES
# =============================================================================
creds_ok = bool(dhan_client_id and dhan_access_token)
active_mode = "REAL" if st.session_state["real_trade_on"] else ("PAPER" if st.session_state["paper_trade_on"] else "OFF")
mode_label = "REAL TRADE ON" if active_mode == "REAL" else ("PAPER TRADE ON" if active_mode == "PAPER" else "BOT PAUSED")
mkt_label, mkt_color = get_market_badge()
mode_color = "green" if active_mode == "REAL" else ("blue" if active_mode == "PAPER" else "yellow")

st.markdown(
    f"""
    <div class="lq-header">
        <div>
            <p class="lq-title">LEO QUANTA ⚡</p>
            <p class="lq-subtitle">LIVE DHANHQ / NSE AUTO-TRADING BOT</p>
        </div>
        <div>
            <span class="lq-pill {mode_color}">{mode_label}</span>
            <span class="lq-pill {'green' if creds_ok else 'yellow'}">{'DHAN CONNECTED' if creds_ok else 'ENTER CREDENTIALS'}</span>
            <span class="lq-pill {mkt_color}">{mkt_label}</span>
            <span class="lq-pill blue">{index_choice}</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

m_left, m_right = st.columns(2)
with m_left:
    p_cls = "mode-card paper-active" if st.session_state["paper_trade_on"] else "mode-card"
    st.markdown(f'<div class="{p_cls}"><b>📝 PAPER TRADE</b> — Turning ON auto-turns Real OFF</div>', unsafe_allow_html=True)
    st.toggle("ON PAPER TRADE", key="paper_trade_on", on_change=on_paper_toggle)
with m_right:
    r_cls = "mode-card real-active" if st.session_state["real_trade_on"] else "mode-card"
    st.markdown(f'<div class="{r_cls}"><b>💸 REAL TRADE (DhanHQ NSE)</b> — Turning ON auto-turns Paper OFF</div>', unsafe_allow_html=True)
    st.toggle("ON REAL TRADE", key="real_trade_on", on_change=on_real_toggle)

# =============================================================================
# SILENT BACKGROUND FRAGMENT (10s REFRESH ONLY DURING LIVE NSE MARKET HOURS)
# =============================================================================
market_is_live = is_nse_market_open()
bg_interval = "10s" if (creds_ok and market_is_live) else None


@st.fragment(run_every=bg_interval)
def live_market_panel():
    # Shared Dhan client (created once, reused everywhere)
    dhan = get_dhan_client(dhan_client_id, dhan_access_token)

    avail_bal, utilized_amt, sod_limit = fetch_fund_limits(dhan)
    st.markdown(
        f"""
        <div class="cap-grid">
            <div class="cap-card"><div class="cap-label">Available Capital (Dhan)</div><div class="cap-value">₹{avail_bal:,.2f}</div></div>
            <div class="cap-card"><div class="cap-label">Margin Utilized</div><div class="cap-value" style="color:#FBBF24;">₹{utilized_amt:,.2f}</div></div>
            <div class="cap-card"><div class="cap-label">Start-of-Day Limit</div><div class="cap-value" style="color:#38BDF8;">₹{sod_limit:,.2f}</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if scan_date.weekday() >= 5:
        st.warning(f"NSE is CLOSED on **{scan_date.strftime('%d %b %Y (%A)')}**. Select a trading day (Monday–Friday) to view real market data.")
        return

    date_str = scan_date.strftime("%Y-%m-%d")
    next_day = (scan_date + timedelta(days=1)).strftime("%Y-%m-%d")
    scrip_df = load_dhan_scrip_master()
    opt_df, _, exch_seg = get_option_chain_instruments(scrip_df, index_choice, scan_date)
    atm_strike = cached_atm_strike(dhan_client_id, dhan_access_token, index_choice, atm_mode, date_str, strike_step, int(manual_atm))

    strikes = [atm_strike + i * strike_step for i in range(-num_otm_itm, num_otm_itm + 1)]
    tasks = []
    for s in strikes:
        for opt_type in ["CE", "PE"]:
            m = opt_df[(opt_df["STRIKE"] == float(s)) & (opt_df["SEM_OPTION_TYPE"] == opt_type)]
            if not m.empty:
                sec_id = str(m.iloc[0]["SEM_SMST_SECURITY_ID"])
                tasks.append((dhan_client_id, dhan_access_token, sec_id, exch_seg, f"{index_choice} {s} {opt_type}", s, opt_type, date_str, next_day))

    all_trades, strike_summary = [], []
    with ThreadPoolExecutor(max_workers=2) as ex:
        futures = [ex.submit(fetch_single_strike, t) for t in tasks]
        for fut in as_completed(futures):
            res = fut.result()
            if res is None:
                continue
            sec_id, label, s, opt_type, df_intraday = res
            open_915 = float(df_intraday.iloc[0]["open"])
            in_range = price_min <= open_915 <= price_max
            if filter_only_range and not in_range:
                continue

            if label not in st.session_state["strike_state_cache"]:
                prev_ohlc = cached_prev_day_ohlc(dhan_client_id, dhan_access_token, sec_id, exch_seg, date_str)
                p_high, p_low, p_close = (
                    prev_ohlc if prev_ohlc
                    else (float(df_intraday.iloc[0]["high"]), float(df_intraday.iloc[0]["low"]), open_915)
                )
                st.session_state["strike_state_cache"][label] = init_strike_state(p_high, p_low, p_close)

            # Incremental processing: ONLY candles newer than last_ts are evaluated
            trades, updated_state = process_strike_incremental(
                df=df_intraday,
                strike_label=label,
                state=st.session_state["strike_state_cache"][label],
                lot_size=lot_size,
                risk_per_trade=risk_per_trade,
                target_amount=target_amount,
                max_sweep_depth=max_sweep_depth,
                min_buffer_above_pivot=min_buffer,
                auto_hide_weak=auto_hide_weak,
            )
            st.session_state["strike_state_cache"][label] = updated_state

            t_hits = sum(1 for tr in trades if tr["Status"] == "TARGET HIT")
            sl_hits = sum(1 for tr in trades if tr["Status"] == "SL HIT")
            strike_pnl = sum(tr["P&L (₹)"] for tr in trades)
            moneyness = (s - atm_strike) if opt_type == "CE" else (atm_strike - s)
            tag = "ATM" if s == atm_strike else (f"ITM {abs(s-atm_strike)//strike_step}" if moneyness < 0 else f"OTM {abs(s-atm_strike)//strike_step}")
            strike_summary.append({
                "Strike": label, "Type": opt_type, "Tag": tag, "9:15 Price (₹)": round(open_915, 2),
                f"In ₹{price_min}-{price_max}?": "✅ YES" if in_range else "—",
                "Entries": len(trades), "Target Hit": t_hits, "SL Hit": sl_hits, "Net P&L (₹)": strike_pnl,
            })
            for tr in trades:
                tr.update({"Type": opt_type, "Tag": tag, "Security ID": sec_id, "Exchange Segment": exch_seg})
                all_trades.append(tr)

    if not strike_summary:
        st.info("No real NSE intraday data returned for the selected date/range.")
        return

    df_sum = pd.DataFrame(strike_summary).sort_values("Strike").reset_index(drop=True)
    df_trades = pd.DataFrame(all_trades)
    if not df_trades.empty:
        df_trades = df_trades.sort_values(by=["Entry Time", "Strike"]).reset_index(drop=True)
        if enable_same_min_cap:
            df_trades = df_trades.groupby("Entry Time", sort=False).head(int(max_entries_per_min)).reset_index(drop=True)
        if active_mode in ("PAPER", "REAL"):
            execute_entries_auto(df_trades, active_mode, dhan, date_str, auto_sl_live, market_is_live)

    t_cnt = int((df_trades["Status"] == "TARGET HIT").sum()) if not df_trades.empty else 0
    s_cnt = int((df_trades["Status"] == "SL HIT").sum()) if not df_trades.empty else 0
    o_cnt = int((df_trades["Status"] == "OPEN AT EOD").sum()) if not df_trades.empty else 0
    net_pnl = float(df_trades["P&L (₹)"].sum()) if not df_trades.empty else 0.0
    wr = (t_cnt / (t_cnt + s_cnt) * 100.0) if (t_cnt + s_cnt) > 0 else 0.0
    pnl_val_cls = "val-green" if net_pnl >= 0 else "val-red"
    pnl_sign = "+" if net_pnl > 0 else ""

    st.markdown(
        f"""
        <div class="kpi-grid">
            <div class="kpi-card"><div class="kpi-label">Total Entries</div><div class="kpi-value val-blue">{len(df_trades)}</div></div>
            <div class="kpi-card"><div class="kpi-label">Target Hits</div><div class="kpi-value val-green">{t_cnt}</div></div>
            <div class="kpi-card"><div class="kpi-label">Stop Loss Hits</div><div class="kpi-value val-red">{s_cnt}</div></div>
            <div class="kpi-card"><div class="kpi-label">Active / Open</div><div class="kpi-value val-yellow">{o_cnt}</div></div>
            <div class="kpi-card"><div class="kpi-label">Net P&amp;L</div><div class="kpi-value {pnl_val_cls}">{pnl_sign}₹{net_pnl:,.0f}</div></div>
            <div class="kpi-card"><div class="kpi-label">Win Rate</div><div class="kpi-value val-purple">{wr:.1f}%</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if active_mode == "PAPER":
        st.markdown('<div class="lq-section-header"><span class="lq-section-title">📝 Paper Order Book</span><span class="lq-section-badge badge-blue">PAPER MODE ONLY</span></div>', unsafe_allow_html=True)
        p_orders = st.session_state.get("paper_orders", [])
        if p_orders:
            p_df = pd.DataFrame(p_orders)
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Paper Orders", len(p_df))
            m2.metric("Target Hits", int((p_df["Status"] == "TARGET HIT").sum()))
            m3.metric("SL Hits", int((p_df["Status"] == "SL HIT").sum()))
            m4.metric("Paper Day P&L", f"₹{float(p_df['P&L (₹)'].sum()):,.0f}")
            st.dataframe(p_df, use_container_width=True, hide_index=True)
        else:
            st.info("Paper Trade ON — waiting for valid NSE scanner entries.")
    elif active_mode == "REAL":
        st.markdown('<div class="lq-section-header"><span class="lq-section-title">💸 Real Order Book (Live DhanHQ)</span><span class="lq-section-badge badge-green">REAL MODE ONLY</span></div>', unsafe_allow_html=True)
        t1, t2 = st.tabs(["📘 Live DhanHQ Order Book", "🧾 Bot Real Execution Log"])
        with t1:
            try:
                live_ob = dhan.get_order_list()
                if isinstance(live_ob, dict) and live_ob.get("status") == "success" and live_ob.get("data"):
                    st.dataframe(pd.DataFrame(live_ob["data"]), use_container_width=True, hide_index=True)
                else:
                    st.info("No live orders in DhanHQ Order Book for today.")
            except Exception as e:
                st.warning(f"Order book error: {e}")
        with t2:
            r_orders = st.session_state.get("real_orders", [])
            if r_orders:
                r_df = pd.DataFrame(r_orders)
                st.metric("Real Signal Day P&L", f"₹{float(r_df['P&L (₹)'].sum()):,.0f}")
                st.dataframe(r_df, use_container_width=True, hide_index=True)
            else:
                st.info("Real Trade ON — waiting for live NSE entries.")

    st.markdown('<div class="lq-section-header"><span class="lq-section-title">🎯 Strike Scanner (Real NSE Data)</span><span class="lq-section-badge badge-blue">INCREMENTAL 10S</span></div>', unsafe_allow_html=True)
    render_strike_table_html(df_sum, price_min, price_max)

    if not df_trades.empty:
        st.markdown('<div class="lq-section-header"><span class="lq-section-title">📜 Trade Log</span><span class="lq-section-badge badge-purple">1 ENTRY PER MIN</span></div>', unsafe_allow_html=True)
        render_trade_log_html(df_trades)


live_market_panel()
