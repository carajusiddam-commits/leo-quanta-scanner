from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
import pandas as pd
import streamlit as st

from ui_v2 import inject_v2_theme, render_v2_strike_table, render_v2_trade_log

# Read-only reuse of existing backend modules (original app.py is completely untouched)
try:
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
    BACKEND_AVAILABLE = True
except Exception:
    BACKEND_AVAILABLE = False

st.set_page_config(
    page_title="LEO QUANTA V2 — Institutional Fintech Dashboard",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# =============================================================================
# INDEPENDENT THEME STATE (Day Mode Default — separate from trading controls)
# =============================================================================
if "v2_theme" not in st.session_state:
    st.session_state["v2_theme"] = "Day Mode"
if "v2_paper_on" not in st.session_state:
    st.session_state["v2_paper_on"] = False
if "v2_real_on" not in st.session_state:
    st.session_state["v2_real_on"] = False
if "v2_state_cache" not in st.session_state:
    st.session_state["v2_state_cache"] = {}
if "v2_state_key" not in st.session_state:
    st.session_state["v2_state_key"] = ""


def _safe_inject_theme(theme_name: str) -> None:
    try:
        inject_v2_theme(theme_name)
    except TypeError:
        inject_v2_theme()


def _on_v2_paper():
    if st.session_state["v2_paper_on"]:
        st.session_state["v2_real_on"] = False


def _on_v2_real():
    if st.session_state["v2_real_on"]:
        st.session_state["v2_paper_on"] = False


def is_nse_market_open() -> bool:
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    if now_ist.weekday() >= 5:
        return False
    mins = now_ist.hour * 60 + now_ist.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)


def get_sample_data(index_choice: str, price_min: int, price_max: int):
    """Institutional preview sample data when running V2 without live credentials."""
    range_col = f"In ₹{price_min}-{price_max}?"
    df_sum = pd.DataFrame([
        {"Strike": f"{index_choice} 25750 PE", "Type": "PE", "Tag": "ITM 2", "9:15 Price (₹)": 167.00, range_col: "✅ YES", "Entries": 2, "Target Hit": 1, "SL Hit": 1, "Net P&L (₹)": 7450},
        {"Strike": f"{index_choice} 25800 CE", "Type": "CE", "Tag": "ATM",   "9:15 Price (₹)": 125.00, range_col: "✅ YES", "Entries": 1, "Target Hit": 1, "SL Hit": 0, "Net P&L (₹)": 10000},
        {"Strike": f"{index_choice} 25800 PE", "Type": "PE", "Tag": "ITM 3", "9:15 Price (₹)": 183.85, range_col: "✅ YES", "Entries": 3, "Target Hit": 1, "SL Hit": 2, "Net P&L (₹)": 5120},
        {"Strike": f"{index_choice} 25850 CE", "Type": "CE", "Tag": "OTM 1", "9:15 Price (₹)": 104.20, range_col: "✅ YES", "Entries": 1, "Target Hit": 0, "SL Hit": 1, "Net P&L (₹)": -2410},
    ])
    df_trades = pd.DataFrame([
        {"Strike": f"{index_choice} 25800 CE", "Type": "CE", "Mode": "Pivot Sweep (A)",     "Entry Time": "09:40", "Exit Time": "10:40", "Entry": 126.50, "SL": 118.20, "Target": 152.10, "Lots": 6, "Qty": 390, "Status": "TARGET HIT",  "P&L (₹)": 10000},
        {"Strike": f"{index_choice} 25750 PE", "Type": "PE", "Mode": "Direct Breakout (B)", "Entry Time": "10:12", "Exit Time": "10:29", "Entry": 172.00, "SL": 161.50, "Target": 197.60, "Lots": 4, "Qty": 260, "Status": "SL HIT",      "P&L (₹)": -2550},
        {"Strike": f"{index_choice} 25750 PE", "Type": "PE", "Mode": "Pivot Sweep (A)",     "Entry Time": "11:05", "Exit Time": "11:52", "Entry": 164.80, "SL": 156.90, "Target": 190.40, "Lots": 6, "Qty": 390, "Status": "TARGET HIT",  "P&L (₹)": 10000},
        {"Strike": f"{index_choice} 25800 PE", "Type": "PE", "Mode": "Direct Breakout (B)", "Entry Time": "11:48", "Exit Time": "12:14", "Entry": 130.30, "SL": 122.50, "Target": 161.07, "Lots": 5, "Qty": 325, "Status": "TARGET HIT",  "P&L (₹)": 10000},
        {"Strike": f"{index_choice} 25800 PE", "Type": "PE", "Mode": "Pivot Sweep (A)",     "Entry Time": "13:18", "Exit Time": "13:34", "Entry": 148.80, "SL": 135.75, "Target": 200.08, "Lots": 3, "Qty": 195, "Status": "SL HIT",      "P&L (₹)": -2470},
        {"Strike": f"{index_choice} 25800 PE", "Type": "PE", "Mode": "Pivot Sweep (A)",     "Entry Time": "14:22", "Exit Time": "14:41", "Entry": 108.90, "SL": 104.15, "Target": 128.13, "Lots": 8, "Qty": 520, "Status": "SL HIT",      "P&L (₹)": -2410},
        {"Strike": f"{index_choice} 25850 CE", "Type": "CE", "Mode": "Direct Breakout (B)", "Entry Time": "14:55", "Exit Time": "EOD Open","Entry": 112.40, "SL": 105.00, "Target": 141.60, "Lots": 5, "Qty": 325, "Status": "OPEN AT EOD", "P&L (₹)": 0},
    ])
    return 145000.00, 32500.00, 177500.00, df_sum, df_trades


# =============================================================================
# SIDEBAR (COMPACT INSTITUTIONAL NAVIGATION)
# =============================================================================
with st.sidebar:
    st.markdown(
        '<div class="v2-brand">'
        '<div class="v2-brand-title">LEO QUANTA ⚡</div>'
        '<div class="v2-brand-sub">Institutional Dashboard V2</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    with st.expander("🎨 Dashboard Settings", expanded=True):
        st.session_state["v2_theme"] = st.radio(
            "Theme Mode",
            ["Day Mode", "Night Mode"],
            index=0 if st.session_state["v2_theme"] == "Day Mode" else 1,
            horizontal=True,
        )
        data_source = st.radio(
            "Data Source",
            ["Sample Preview Data", "Live DhanHQ Backend"],
            index=0,
        )

    with st.expander("👤 Account & Session", expanded=(data_source == "Live DhanHQ Backend")):
        dhan_client_id = st.text_input("Dhan Client ID", type="password")
        dhan_access_token = st.text_input("Dhan Access Token", type="password")

    with st.expander("⚙️ Scanner & ATM Settings", expanded=True):
        index_choice = st.selectbox("Index", ["NIFTY", "SENSEX"])
        lot_size = 65 if index_choice == "NIFTY" else 20
        strike_step = 50 if index_choice == "NIFTY" else 100
        scan_date = st.date_input("Scan Date", value=datetime.today().date())
        atm_mode = st.radio("ATM Selection", ["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"], index=0)
        manual_atm = st.number_input("Manual ATM Strike", value=25800 if index_choice == "NIFTY" else 84500, step=strike_step)

    with st.expander("🎯 9:15 AM Strike Price Filter", expanded=False):
        price_min = st.number_input("Min 9:15 Price (₹)", value=100, step=10)
        price_max = st.number_input("Max 9:15 Price (₹)", value=200, step=10)
        filter_only_range = st.checkbox(f"Show ONLY ₹{price_min}–₹{price_max}", value=True)
        num_otm_itm = st.slider("Strikes Each Side (ATM ± N)", 1, 10, 5)

    with st.expander("📐 Leo Quanta Rules", expanded=False):
        risk_per_trade = st.number_input("Risk Per Trade (₹)", value=2500, step=500)
        target_amount = st.number_input("Target Profit (₹)", value=10000, step=500)
        max_sweep_depth = st.number_input("Max Sweep Depth (pts)", value=15.0, step=1.0)
        min_buffer = st.number_input("Min Buffer Above Pivot (pts)", value=5.0, step=0.5)
        auto_hide_weak = st.checkbox("Auto-hide weak entries (<1%)", value=True)
        enable_same_min_cap = st.checkbox("1 Entry Per Minute Cap", value=True)

    with st.expander("🛡️ Safety Settings", expanded=False):
        auto_sl_live = st.checkbox("Auto-place SL order on Real Trade", value=True)

# Apply selected theme (Day Mode default)
_safe_inject_theme(st.session_state["v2_theme"])

# Reset incremental state cache if parameters change
state_key = f"{scan_date}|{index_choice}|{risk_per_trade}|{target_amount}|{max_sweep_depth}|{min_buffer}|{auto_hide_weak}"
if st.session_state["v2_state_key"] != state_key:
    st.session_state["v2_state_cache"] = {}
    st.session_state["v2_state_key"] = state_key

# =============================================================================
# HEADER & BRAND PHILOSOPHY
# =============================================================================
live_mode_active = data_source == "Live DhanHQ Backend" and BACKEND_AVAILABLE and bool(dhan_client_id and dhan_access_token)
market_open = is_nse_market_open()
bot_running = st.session_state["v2_paper_on"] or st.session_state["v2_real_on"]

st.markdown(
    f"""
    <div class="v2-header">
        <div>
            <p class="v2-title">LEO QUANTA ⚡</p>
            <p class="v2-subtitle">LIVE DHANHQ / NSE AUTO-TRADING BOT</p>
        </div>
        <div class="v2-pills">
            <span class="v2-pill {'green' if bot_running else 'orange'}">{'BOT RUNNING' if bot_running else 'BOT PAUSED'}</span>
            <span class="v2-pill {'green' if live_mode_active else 'blue'}">{'DHAN CONNECTED' if live_mode_active else 'PREVIEW MODE'}</span>
            <span class="v2-pill {'green' if market_open else 'red'}">{'MARKET OPEN' if market_open else 'MARKET CLOSED'}</span>
            <span class="v2-pill blue">{index_choice}</span>
        </div>
    </div>
    <div class="v2-philosophy">
        <span class="v2-motto">TRADE LESS • WAIT MORE • PROTECT CAPITAL.</span>
        <span class="v2-quote">"Let the algorithm handle the execution. Let discipline protect the capital."</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# Mutually exclusive Paper / Real switches
t_col1, t_col2 = st.columns(2)
with t_col1:
    st.toggle("📝 Paper Trade Mode (Safe Simulation)", key="v2_paper_on", on_change=_on_v2_paper)
with t_col2:
    st.toggle("💸 Real Trade Mode (DhanHQ Live Orders)", key="v2_real_on", on_change=_on_v2_real)

# =============================================================================
# DATA LOADING (SAMPLE PREVIEW OR EXISTING LIVE BACKEND)
# =============================================================================
avail_bal = utilized_amt = sod_limit = 0.0
df_sum = pd.DataFrame()
df_trades = pd.DataFrame()

if live_mode_active:
    dhan = get_dhan_client(dhan_client_id, dhan_access_token)
    avail_bal, utilized_amt, sod_limit = fetch_fund_limits(dhan)
    if scan_date.weekday() >= 5:
        st.warning(f"NSE is CLOSED on **{scan_date.strftime('%d %b %Y (%A)')}**. Switch to a trading day (Mon–Fri) or use Sample Preview Data.")
    else:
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
            for fut in as_completed([ex.submit(fetch_single_strike, t) for t in tasks]):
                res = fut.result()
                if res is None:
                    continue
                sec_id, label, s, opt_type, df_intraday = res
                open_915 = float(df_intraday.iloc[0]["open"])
                in_range = price_min <= open_915 <= price_max
                if filter_only_range and not in_range:
                    continue
                if label not in st.session_state["v2_state_cache"]:
                    prev_ohlc = cached_prev_day_ohlc(dhan_client_id, dhan_access_token, sec_id, exch_seg, date_str)
                    ph, pl, pc = prev_ohlc if prev_ohlc else (float(df_intraday.iloc[0]["high"]), float(df_intraday.iloc[0]["low"]), open_915)
                    st.session_state["v2_state_cache"][label] = init_strike_state(ph, pl, pc)
                trades, updated = process_strike_incremental(
                    df=df_intraday, strike_label=label, state=st.session_state["v2_state_cache"][label],
                    lot_size=lot_size, risk_per_trade=risk_per_trade, target_amount=target_amount,
                    max_sweep_depth=max_sweep_depth, min_buffer_above_pivot=min_buffer, auto_hide_weak=auto_hide_weak,
                )
                st.session_state["v2_state_cache"][label] = updated
                moneyness = (s - atm_strike) if opt_type == "CE" else (atm_strike - s)
                tag = "ATM" if s == atm_strike else (f"ITM {abs(s-atm_strike)//strike_step}" if moneyness < 0 else f"OTM {abs(s-atm_strike)//strike_step}")
                strike_summary.append({
                    "Strike": label, "Type": opt_type, "Tag": tag, "9:15 Price (₹)": round(open_915, 2),
                    f"In ₹{price_min}-{price_max}?": "✅ YES" if in_range else "—",
                    "Entries": len(trades),
                    "Target Hit": sum(1 for tr in trades if tr["Status"] == "TARGET HIT"),
                    "SL Hit": sum(1 for tr in trades if tr["Status"] == "SL HIT"),
                    "Net P&L (₹)": sum(tr["P&L (₹)"] for tr in trades),
                })
                for tr in trades:
                    tr.update({"Type": opt_type, "Tag": tag, "Security ID": sec_id, "Exchange Segment": exch_seg})
                    all_trades.append(tr)
        if strike_summary:
            df_sum = pd.DataFrame(strike_summary).sort_values("Strike").reset_index(drop=True)
        if all_trades:
            df_trades = pd.DataFrame(all_trades).sort_values(by=["Entry Time", "Strike"]).reset_index(drop=True)
            if enable_same_min_cap:
                df_trades = df_trades.groupby("Entry Time", sort=False).head(1).reset_index(drop=True)
            active_mode = "REAL" if st.session_state["v2_real_on"] else ("PAPER" if st.session_state["v2_paper_on"] else "OFF")
            if active_mode in ("PAPER", "REAL"):
                execute_entries_auto(df_trades, active_mode, dhan, date_str, auto_sl_live, market_open)
else:
    avail_bal, utilized_amt, sod_limit, df_sum, df_trades = get_sample_data(index_choice, int(price_min), int(price_max))

# =============================================================================
# KPI CARDS (9 INSTITUTIONAL METRICS)
# =============================================================================
total_entries = len(df_trades)
target_hits = int((df_trades["Status"] == "TARGET HIT").sum()) if not df_trades.empty else 0
sl_hits = int((df_trades["Status"] == "SL HIT").sum()) if not df_trades.empty else 0
open_trades = int((df_trades["Status"] == "OPEN AT EOD").sum()) if not df_trades.empty else 0
net_pnl = float(df_trades["P&L (₹)"].sum()) if not df_trades.empty else 0.0
win_rate = (target_hits / (target_hits + sl_hits) * 100.0) if (target_hits + sl_hits) > 0 else 0.0
pnl_color_cls = "c-green" if net_pnl >= 0 else "c-red"
pnl_accent = "accent-green" if net_pnl >= 0 else "accent-red"
pnl_str = f"+₹{net_pnl:,.0f}" if net_pnl > 0 else (f"-₹{abs(net_pnl):,.0f}" if net_pnl < 0 else "₹0")

st.markdown(
    f"""
    <div class="v2-kpi-grid-3">
        <div class="v2-kpi-card accent-blue">
            <div class="v2-kpi-top"><span class="v2-kpi-label">Available Capital</span><span class="v2-kpi-icon">💰</span></div>
            <div class="v2-kpi-val c-blue">₹{avail_bal:,.2f}</div>
        </div>
        <div class="v2-kpi-card accent-orange">
            <div class="v2-kpi-top"><span class="v2-kpi-label">Margin Utilized</span><span class="v2-kpi-icon">📊</span></div>
            <div class="v2-kpi-val c-orange">₹{utilized_amt:,.2f}</div>
        </div>
        <div class="v2-kpi-card accent-purple">
            <div class="v2-kpi-top"><span class="v2-kpi-label">Start-of-Day Capital</span><span class="v2-kpi-icon">🏦</span></div>
            <div class="v2-kpi-val c-purple">₹{sod_limit:,.2f}</div>
        </div>
    </div>
    <div class="v2-kpi-grid-6">
        <div class="v2-kpi-card accent-blue">
            <div class="v2-kpi-top"><span class="v2-kpi-label">Total Entries</span><span class="v2-kpi-icon">⚡</span></div>
            <div class="v2-kpi-val c-blue">{total_entries}</div>
        </div>
        <div class="v2-kpi-card accent-green">
            <div class="v2-kpi-top"><span class="v2-kpi-label">Target Hits</span><span class="v2-kpi-icon">🎯</span></div>
            <div class="v2-kpi-val c-green">{target_hits}</div>
        </div>
        <div class="v2-kpi-card accent-red">
            <div class="v2-kpi-top"><span class="v2-kpi-label">Stop Loss Hits</span><span class="v2-kpi-icon">🛡️</span></div>
            <div class="v2-kpi-val c-red">{sl_hits}</div>
        </div>
        <div class="v2-kpi-card accent-orange">
            <div class="v2-kpi-top"><span class="v2-kpi-label">Active / Open</span><span class="v2-kpi-icon">⏳</span></div>
            <div class="v2-kpi-val c-orange">{open_trades}</div>
        </div>
        <div class="v2-kpi-card {pnl_accent}">
            <div class="v2-kpi-top"><span class="v2-kpi-label">Net P&amp;L</span><span class="v2-kpi-icon">📈</span></div>
            <div class="v2-kpi-val {pnl_color_cls}">{pnl_str}</div>
        </div>
        <div class="v2-kpi-card accent-purple">
            <div class="v2-kpi-top"><span class="v2-kpi-label">Win Rate</span><span class="v2-kpi-icon">🏆</span></div>
            <div class="v2-kpi-val c-purple">{win_rate:.1f}%</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# =============================================================================
# ANALYTICS CHARTS (LIGHTWEIGHT NATIVE STREAMLIT)
# =============================================================================
if not df_trades.empty:
    chart_l, chart_r = st.columns([1.4, 1])
    with chart_l:
        st.markdown('<div class="v2-section"><span class="v2-section-title">📈 Cumulative Intraday P&amp;L Curve</span><span class="v2-section-badge">EQUITY</span></div>', unsafe_allow_html=True)
        eq_df = df_trades[["Entry Time", "P&L (₹)"]].copy()
        eq_df["Cumulative P&L (₹)"] = eq_df["P&L (₹)"].cumsum()
        st.area_chart(eq_df.set_index("Entry Time")["Cumulative P&L (₹)"], color="#2563EB", height=220)
    with chart_r:
        st.markdown('<div class="v2-section"><span class="v2-section-title">📊 Strike-wise Net P&amp;L</span><span class="v2-section-badge">DISTRIBUTION</span></div>', unsafe_allow_html=True)
        if not df_sum.empty:
            st.bar_chart(df_sum.set_index("Strike")["Net P&L (₹)"], color="#059669", height=220)

# =============================================================================
# STRIKE SCANNER & TRADE LOG TABLES
# =============================================================================
if not df_sum.empty:
    st.markdown('<div class="v2-section"><span class="v2-section-title">🎯 Strike Scanner</span><span class="v2-section-badge">COLOUR CODED</span></div>', unsafe_allow_html=True)
    render_v2_strike_table(df_sum, int(price_min), int(price_max))

if not df_trades.empty:
    st.markdown('<div class="v2-section"><span class="v2-section-title">📜 Trade Log</span><span class="v2-section-badge">1 ENTRY PER MIN</span></div>', unsafe_allow_html=True)
    render_v2_trade_log(df_trades)
