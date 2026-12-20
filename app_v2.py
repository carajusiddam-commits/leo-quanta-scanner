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
    cached_intraday_candles,
    fetch_single_strike,
    execute_entries_auto,
)
from strategy import init_strike_state, process_strike_incremental
from ui_v2 import (
    inject_v2_theme,
    render_bottom_banner,
    render_v2_strike_table,
    render_v2_trade_log,
)

st.set_page_config(
    page_title="LEO QUANTA — Auto-Trading Bot v2",
    page_icon="🦁",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_v2_theme()

# =============================================================================
# 1. AUTHENTICATION & STATE DEFAULTS
# =============================================================================
auth_user, dhan_client_id, dhan_access_token = require_login_and_token()

st.session_state.setdefault("v2_nav", "Dashboard")
st.session_state.setdefault("v2_paper_on", False)
st.session_state.setdefault("v2_real_on", False)
st.session_state.setdefault("v2_real_confirm", False)
st.session_state.setdefault("v2_market", "NIFTY")
st.session_state.setdefault("v2_scan_date", datetime.today().date())
st.session_state.setdefault("v2_atm_mode", "Auto (Previous Day Closing)")
st.session_state.setdefault("v2_manual_atm", 25800)
st.session_state.setdefault("v2_price_min", 90)
st.session_state.setdefault("v2_price_max", 220)
st.session_state.setdefault("v2_filter_range", True)
st.session_state.setdefault("v2_num_sides", 5)
st.session_state.setdefault("v2_risk", 2500)
st.session_state.setdefault("v2_target", 10000)
st.session_state.setdefault("v2_max_sweep", 15.0)
st.session_state.setdefault("v2_min_buf", 5.0)
st.session_state.setdefault("v2_auto_hide", True)
st.session_state.setdefault("v2_same_min_cap", True)
st.session_state.setdefault("v2_expiry_cutoff", True)
st.session_state.setdefault("v2_auto_sl", True)


def is_nse_market_open() -> bool:
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    if now_ist.weekday() >= 5:
        return False
    mins = now_ist.hour * 60 + now_ist.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)


# =============================================================================
# 2. SIDEBAR NAVIGATION & USEFUL CONTROLS
# =============================================================================
MENU_ITEMS = [
    "Dashboard",
    "Session & Connection",
    "Scanner & ATM Settings",
    "Strike Price Filter",
    "Trade Rules",
    "Paper Trade (Simulation)",
    "Real Trade (Live Orders)",
    "Safety Settings",
    "Reports & Logs",
    "Account & Plan",
]

initials = "".join(part[0] for part in str(auth_user).split()[:2]).upper() or "LQ"

with st.sidebar:
    st.markdown(
        """
        <div class="lq-sb-top">
            <div class="lq-sb-lion">🦁</div>
            <div class="lq-sb-title">LEO QUANTA ⚡</div>
            <div class="lq-sb-sub">AUTO-TRADING BOT v2</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    nav_page = st.radio("Navigation", MENU_ITEMS, key="v2_nav", label_visibility="collapsed")

    with st.expander("Scanner & ATM", expanded=False):
        st.date_input("Scan Date", key="v2_scan_date")
        st.selectbox(
            "ATM Mode",
            ["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"],
            key="v2_atm_mode",
        )
        st.number_input("Manual ATM", step=50, key="v2_manual_atm")
        st.slider("Strikes Each Side", 1, 10, key="v2_num_sides")

    with st.expander("Premium & Trade Rules", expanded=False):
        st.number_input("Min 9:15 Price (₹)", step=10, key="v2_price_min")
        st.number_input("Max 9:15 Price (₹)", step=10, key="v2_price_max")
        st.checkbox("Show only range", key="v2_filter_range")
        st.number_input("Risk Per Trade (₹)", step=500, key="v2_risk")
        st.number_input("Target Profit (₹)", step=500, key="v2_target")
        st.number_input("Max Sweep Depth", step=1.0, key="v2_max_sweep")
        st.number_input("Min Buffer Above Pivot", step=0.5, key="v2_min_buf")
        st.checkbox("Auto-hide weak (<1%)", key="v2_auto_hide")
        st.checkbox("1 Entry / Min Cap", key="v2_same_min_cap")
        st.checkbox("Expiry 3:00 PM Cutoff", key="v2_expiry_cutoff")
        st.checkbox("Auto SL on Real Trade", key="v2_auto_sl")

    st.write("")
    if st.button("Refresh Data", use_container_width=True):
        cached_intraday_candles.clear()
        st.rerun()
    if st.button("Logout", use_container_width=True):
        st.session_state["auth_user"] = None
        st.session_state["token_verified"] = False
        st.session_state["v2_real_on"] = False
        st.session_state["v2_real_confirm"] = False
        st.rerun()

    st.markdown(
        f"""
        <div class="lq-sb-user">
            <div class="lq-sb-avatar">{initials}</div>
            <div>
                <div class="lq-sb-uname">{auth_user}</div>
                <div class="lq-sb-plan">👑 PRO Plan</div>
            </div>
        </div>
        <div class="lq-sb-ver">v2.0.0 | Leo Quanta</div>
        """,
        unsafe_allow_html=True,
    )

# =============================================================================
# 3. TOP BAR, STATUS BADGES & MARKET SELECTOR
# =============================================================================
market_open = is_nse_market_open()
dhan_connected = bool(dhan_client_id and dhan_access_token)

paper_on = bool(st.session_state["v2_paper_on"])
real_on = bool(st.session_state["v2_real_on"])
real_confirm = bool(st.session_state["v2_real_confirm"])

bot_running = paper_on or (real_on and real_confirm)
active_mode = (
    "REAL" if (real_on and real_confirm)
    else ("PAPER" if paper_on else "OFF")
)

st.markdown(
    f"""
    <div class="lq-topbar">
        <div class="lq-tb-left">
            <div class="lq-tb-logo">🦁</div>
            <div>
                <p class="lq-tb-h1">LEO QUANTA ⚡</p>
                <div class="lq-tb-sub">LIVE DHANHQ / NSE AUTO-TRADING BOT • {str(auth_user).upper()}</div>
            </div>
        </div>
        <div class="lq-pills">
            <span class="lq-pill {'pill-run' if bot_running else 'pill-stop'}">{'▶ BOT RUNNING' if bot_running else '⏸ BOT STOPPED'}</span>
            <span class="lq-pill {'pill-conn' if dhan_connected else 'pill-disc'}">{'🔗 DHAN CONNECTED' if dhan_connected else 'DHAN DISCONNECTED'}</span>
            <span class="lq-pill {'pill-open' if market_open else 'pill-closed'}">{'📅 MARKET OPEN' if market_open else '📅 MARKET CLOSED'}</span>
        </div>
    </div>
    <div class="lq-strip">
        <span class="lq-strip-badge">TRADE LESS • WAIT MORE • PROTECT CAPITAL.</span>
        <span class="lq-strip-quote">"Let the algorithm handle the execution. You focus on the discipline."</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# Mode Switches + Index Selector
st.markdown('<div class="lq-modes">', unsafe_allow_html=True)
sw1, sw2, sw3 = st.columns([1.4, 1.6, 0.9])
with sw1:
    st.toggle("Paper Trade Mode (Safe Simulation)", key="v2_paper_on")
with sw2:
    st.toggle("Real Trade Mode (DhanHQ Live Orders)", key="v2_real_on")
with sw3:
    st.selectbox("Market", ["NIFTY", "SENSEX"], key="v2_market", label_visibility="collapsed")

if real_on and not real_confirm:
    st.checkbox("Confirm live DhanHQ order execution for Real Trade Mode", key="v2_real_confirm")
st.markdown("</div>", unsafe_allow_html=True)

selected_market = st.session_state["v2_market"]
scan_date = st.session_state["v2_scan_date"]
lot_size = 65 if selected_market == "NIFTY" else 20
strike_step = 50 if selected_market == "NIFTY" else 100

# =============================================================================
# 4. MAIN DASHBOARD PANEL (2-COLUMN LAYOUT LIKE IMAGE 2)
# =============================================================================
auto_interval = "10s" if market_open else None


@st.fragment(run_every=auto_interval)
def live_v2_panel():
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    now_clock = now_ist.strftime("%H:%M:%S")
    is_live_now = is_nse_market_open()
    dhan = get_dhan_client(dhan_client_id, dhan_access_token)
    avail_bal, utilized_amt, _ = fetch_fund_limits(dhan)

    df_sum = pd.DataFrame()
    df_trades = pd.DataFrame()
    atm_strike = int(st.session_state["v2_manual_atm"])

    atm_mode = st.session_state["v2_atm_mode"]
    manual_atm = int(st.session_state["v2_manual_atm"])
    price_min = int(st.session_state["v2_price_min"])
    price_max = int(st.session_state["v2_price_max"])
    filter_only_range = bool(st.session_state["v2_filter_range"])
    num_otm_itm = int(st.session_state["v2_num_sides"])
    risk_per_trade = float(st.session_state["v2_risk"])
    target_amount = float(st.session_state["v2_target"])
    max_sweep_depth = float(st.session_state["v2_max_sweep"])
    min_buffer = float(st.session_state["v2_min_buf"])
    auto_hide_weak = bool(st.session_state["v2_auto_hide"])
    enable_same_min_cap = bool(st.session_state["v2_same_min_cap"])
    enable_expiry_cutoff = bool(st.session_state["v2_expiry_cutoff"])
    auto_sl_live = bool(st.session_state["v2_auto_sl"])

    if scan_date.weekday() < 5:
        date_str = scan_date.strftime("%Y-%m-%d")
        next_day = (scan_date + timedelta(days=1)).strftime("%Y-%m-%d")
        scrip_df = load_dhan_scrip_master()
        opt_df, nearest_expiry, exch_seg = get_option_chain_instruments(scrip_df, selected_market, scan_date)
        is_expiry_day = scan_date == nearest_expiry

        atm_strike = int(cached_atm_strike(
            dhan_client_id, dhan_access_token, selected_market, atm_mode, date_str, strike_step, manual_atm
        ))
        strikes = [atm_strike + i * strike_step for i in range(-num_otm_itm, num_otm_itm + 1)]
        tasks = []
        for s in strikes:
            for opt_type in ["CE", "PE"]:
                m = opt_df[(opt_df["STRIKE"] == float(s)) & (opt_df["SEM_OPTION_TYPE"] == opt_type)]
                if not m.empty:
                    sec_id = str(m.iloc[0]["SEM_SMST_SECURITY_ID"])
                    tasks.append((
                        dhan_client_id, dhan_access_token, sec_id, exch_seg,
                        f"{selected_market} {s} {opt_type}", s, opt_type, date_str, next_day,
                    ))

        fetched_results = []
        with ThreadPoolExecutor(max_workers=2) as ex:
            for fut in as_completed([ex.submit(fetch_single_strike, t) for t in tasks]):
                res = fut.result()
                if res is not None:
                    fetched_results.append(res)

        fetched_results.sort(key=lambda x: x[1])

        all_trades, strike_summary = [], []
        for sec_id, label, s, opt_type, df_intraday in fetched_results:
            open_915 = float(df_intraday.iloc[0]["open"])
            in_range = price_min <= open_915 <= price_max
            if filter_only_range and not in_range:
                continue

            prev_ohlc = cached_prev_day_ohlc(dhan_client_id, dhan_access_token, sec_id, exch_seg, date_str)
            ph, pl, pc = prev_ohlc if prev_ohlc else (
                float(df_intraday.iloc[0]["high"]),
                float(df_intraday.iloc[0]["low"]),
                open_915,
            )
            fresh_state = init_strike_state(ph, pl, pc)

            trades, _ = process_strike_incremental(
                df=df_intraday,
                strike_label=label,
                state=fresh_state,
                lot_size=lot_size,
                risk_per_trade=risk_per_trade,
                target_amount=target_amount,
                max_sweep_depth=max_sweep_depth,
                min_buffer_above_pivot=min_buffer,
                auto_hide_weak=auto_hide_weak,
            )

            if is_expiry_day and enable_expiry_cutoff:
                trades = [tr for tr in trades if str(tr.get("Entry Time", "00:00")) < "15:00"]

            diff_steps = (s - atm_strike) // strike_step
            if s == atm_strike:
                tag = "ATM ±0"
            elif opt_type == "PE":
                tag = f"OTM +{diff_steps}" if diff_steps > 0 else f"ITM {diff_steps}"
            else:
                tag = f"ITM +{diff_steps}" if diff_steps < 0 else f"OTM {-diff_steps}"

            strike_summary.append({
                "Strike": label,
                "Option Type": opt_type,
                "Tag": tag,
                "9:15 Price": round(open_915, 2),
                "Premium Filter": "✓ IN RANGE" if in_range else "OUT",
                "Total Entries": len(trades),
                "Target": sum(1 for tr in trades if tr.get("Status") == "TARGET HIT"),
                "Stop Loss": sum(1 for tr in trades if "SL HIT" in str(tr.get("Status", ""))),
                "Net P&L": sum(float(tr.get("P&L (₹)", 0.0)) for tr in trades),
            })
            for tr in trades:
                tr.update({"Option Type": opt_type, "Tag": tag, "Security ID": sec_id, "Exchange Segment": exch_seg})
                all_trades.append(tr)

        if all_trades:
            df_trades = pd.DataFrame(all_trades).sort_values(by=["Entry Time", "Strike"]).reset_index(drop=True)
            if enable_same_min_cap:
                df_trades = df_trades.groupby("Entry Time", sort=False).head(1).reset_index(drop=True)
            if active_mode in ("PAPER", "REAL"):
                execute_entries_auto(df_trades, active_mode, dhan, date_str, auto_sl_live, is_live_now)

        if strike_summary:
            df_sum = pd.DataFrame(strike_summary).sort_values("Strike").reset_index(drop=True)

    open_orders_cnt = len(st.session_state.get("paper_orders", [])) if active_mode == "PAPER" else 0
    total_entries = len(df_trades)
    target_hits = int((df_trades["Status"] == "TARGET HIT").sum()) if (not df_trades.empty and "Status" in df_trades.columns) else 0
    sl_hits = int(df_trades["Status"].astype(str).str.contains("SL HIT").sum()) if (not df_trades.empty and "Status" in df_trades.columns) else 0
    active_open = int((df_trades["Status"] == "OPEN AT EOD").sum()) if (not df_trades.empty and "Status" in df_trades.columns) else 0
    net_pnl = float(df_trades["P&L (₹)"].sum()) if (not df_trades.empty and "P&L (₹)" in df_trades.columns) else 0.0
    win_rate = (target_hits / (target_hits + sl_hits) * 100.0) if (target_hits + sl_hits) > 0 else 0.0

    def _fmt_inr(v: float) -> str:
        if v > 0:
            return f"+₹{v:,.0f}"
        if v < 0:
            return f"-₹{abs(v):,.0f}"
        return "₹0"

    pnl_cls = "c-green" if net_pnl >= 0 else "c-red"

    left_main, right_rail = st.columns([2.25, 1.0], gap="medium")

    with left_main:
        # 3 Capital Cards
        st.markdown(
            f"""
            <div class="lq-cap-grid">
                <div class="lq-cap-card cap-blue">
                    <div class="lq-cap-ico">💰</div>
                    <div>
                        <div class="lq-cap-lbl">Available Capital (Dhan)</div>
                        <div class="lq-cap-num">₹{avail_bal:,.2f}</div>
                    </div>
                </div>
                <div class="lq-cap-card cap-purple">
                    <div class="lq-cap-ico">%</div>
                    <div>
                        <div class="lq-cap-lbl">Margin Utilized</div>
                        <div class="lq-cap-num">₹{utilized_amt:,.2f}</div>
                    </div>
                </div>
                <div class="lq-cap-card cap-amber">
                    <div class="lq-cap-ico">📄</div>
                    <div>
                        <div class="lq-cap-lbl">Open Orders</div>
                        <div class="lq-cap-num">{open_orders_cnt} Orders</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # 6 KPI Cards
        st.markdown(
            f"""
            <div class="lq-kpi6">
                <div class="lq-kpi6-card">
                    <div class="lq-kpi6-top">📈 Total Entries</div>
                    <div class="lq-kpi6-val c-blue">{total_entries}</div>
                </div>
                <div class="lq-kpi6-card">
                    <div class="lq-kpi6-top">🎯 Target Hits</div>
                    <div class="lq-kpi6-val c-green">{target_hits}</div>
                </div>
                <div class="lq-kpi6-card">
                    <div class="lq-kpi6-top">🛑 Stop Loss Hits</div>
                    <div class="lq-kpi6-val c-red">{sl_hits}</div>
                </div>
                <div class="lq-kpi6-card">
                    <div class="lq-kpi6-top">⏳ Active / Open</div>
                    <div class="lq-kpi6-val c-amber">{active_open}</div>
                </div>
                <div class="lq-kpi6-card">
                    <div class="lq-kpi6-top">📊 Net P&amp;L</div>
                    <div class="lq-kpi6-val {pnl_cls}">{_fmt_inr(net_pnl)}</div>
                </div>
                <div class="lq-kpi6-card">
                    <div class="lq-kpi6-top">🏆 Win Rate</div>
                    <div class="lq-kpi6-val c-indigo">{win_rate:.1f}%</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Strike Scanner Card
        st.markdown(
            f"""
            <div class="lq-card">
                <div class="lq-card-hdr">
                    <h3 class="lq-card-title">🎯 Strike Scanner (Real NSE Data)</h3>
                    <div style="display:flex;align-items:center;gap:8px;">
                        <span class="lq-live-pill">● AUTO SCAN: {'LIVE' if market_open else 'READY'}</span>
                        <span class="lq-upd-txt">Last Update: {now_clock}</span>
                    </div>
                </div>
            """,
            unsafe_allow_html=True,
        )
        render_v2_strike_table(df_sum, price_min, price_max)
        st.markdown("</div>", unsafe_allow_html=True)

        # Trade Activity Card
        st.markdown(
            """
            <div class="lq-card">
                <div class="lq-card-hdr">
                    <h3 class="lq-card-title">📜 Trade Activity</h3>
                </div>
            """,
            unsafe_allow_html=True,
        )
        render_v2_trade_log(df_trades)
        st.markdown("</div>", unsafe_allow_html=True)

    with right_rail:
        spot_label = "NIFTY 50" if selected_market == "NIFTY" else "SENSEX"
        spot_ref = float(atm_strike) if atm_strike else (25836.10 if selected_market == "NIFTY" else 84500.0)
        spark_df = pd.DataFrame({
            "idx": [1, 2, 3, 4, 5, 6, 7],
            "val": [
                spot_ref - 140, spot_ref - 95, spot_ref - 115,
                spot_ref - 55, spot_ref - 68, spot_ref - 20, spot_ref,
            ],
        }).set_index("idx")

        st.markdown(
            f"""
            <div class="lq-card">
                <div class="lq-card-hdr" style="margin-bottom:4px;">
                    <h3 class="lq-card-title">{spot_label}</h3>
                </div>
                <div class="lq-spot-price">{spot_ref:,.2f}</div>
                <div class="lq-spot-chg">▲ ATM Reference ({strike_step} step)</div>
            """,
            unsafe_allow_html=True,
        )
        st.area_chart(spark_df, height=85, use_container_width=True)
        st.markdown(
            f"""
                <div class="lq-hl-bar">
                    <span>Range Min: ₹{price_min}</span>
                    <span>Range Max: ₹{price_max}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Today's Performance
        st.markdown(
            f"""
            <div class="lq-side-box">
                <div class="lq-side-hdr">📊 Today's Performance</div>
                <div class="lq-side-body">
                    <div class="lq-perf-row">
                        <span>🎯 Realized P&amp;L</span>
                        <span class="lq-perf-badge-pos">{_fmt_inr(net_pnl)}</span>
                    </div>
                    <div class="lq-perf-row">
                        <span>🕒 Unrealized P&amp;L</span>
                        <span>₹0</span>
                    </div>
                    <div class="lq-perf-row lq-perf-tot">
                        <span>∑ Total P&amp;L</span>
                        <span>{_fmt_inr(net_pnl)}</span>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Strategy Status
        st.markdown(
            f"""
            <div class="lq-side-box">
                <div class="lq-side-hdr">⚙️ Strategy Status</div>
                <div class="lq-side-body">
                    <div class="lq-perf-row" style="margin-bottom:0;">
                        <span>✓ Leo Quanta ({active_mode})</span>
                        <span class="lq-active-pill">{'ACTIVE' if bot_running else 'STANDBY'}</span>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    render_bottom_banner()


live_v2_panel()
