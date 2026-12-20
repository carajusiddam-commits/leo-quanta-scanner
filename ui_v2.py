from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
import pandas as pd
import streamlit as st

from credentials_manager import (
    apply_proxy_env,
    clear_all_session_and_disk_credentials,
    get_user_dhan_session,
    mark_user_token_expired,
    render_dhan_connection_page,
    require_user_id_password_login,
)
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
from ui_v2 import inject_v2_theme, render_v2_strike_table, render_v2_trade_log

APP_VERSION = "V3.0"

st.set_page_config(
    page_title="LEO QUANTA — Trading Terminal",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

_defaults = {
    "v2_theme": "Day Mode",
    "v2_paper_on": False,
    "v2_real_on": False,
    "v3_real_confirm_armed": False,
    "v3_nav": "Dashboard",
    "v3_index_choice": "NIFTY",
    "v3_scan_date": datetime.today().date(),
    "v3_atm_mode": "Auto (Previous Day Closing)",
    "v3_manual_atm": 25800,
    "v3_price_min": 100,
    "v3_price_max": 200,
    "v3_filter_range": True,
    "v3_num_sides": 5,
    "v3_risk": 2500,
    "v3_target": 10000,
    "v3_max_sweep": 15.0,
    "v3_min_buf": 5.0,
    "v3_auto_hide": True,
    "v3_same_min_cap": True,
    "v3_expiry_cutoff": True,
    "v3_auto_sl": True,
}
for k, v in _defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

inject_v2_theme(st.session_state["v2_theme"])

# =============================================================================
# 1. LOGIN -> POST-LOGIN DHAN CONNECTION PAGE
# =============================================================================
active_user = require_user_id_password_login()

dhan_session = get_user_dhan_session(active_user)
apply_proxy_env(dhan_session["proxy_url"])

if bool(st.session_state.get("lq_force_dhan_page", True)) or not dhan_session["verified"]:
    render_dhan_connection_page(
        active_user=active_user,
        dhan_client_fn=get_dhan_client,
        fund_limits_fn=fetch_fund_limits,
    )

dhan_client_id = dhan_session["dhan_client_id"]
dhan_access_token = dhan_session["dhan_access_token"]
proxy_url = dhan_session["proxy_url"]
apply_proxy_env(proxy_url)

if st.session_state.pop("lq_dhan_just_connected", False):
    st.success("DHAN ACCOUNT CONNECTED SUCCESSFULLY")


def is_nse_market_open() -> bool:
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    if now_ist.weekday() >= 5:
        return False
    mins = now_ist.hour * 60 + now_ist.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)


def _activate_paper_mode() -> None:
    st.session_state["v2_paper_on"] = True
    st.session_state["v2_real_on"] = False
    st.session_state["v3_real_confirm_armed"] = False


def _activate_real_mode_confirmed() -> None:
    st.session_state["v2_real_on"] = True
    st.session_state["v2_paper_on"] = False
    st.session_state["v3_real_confirm_armed"] = False


def _disable_all_trading_modes() -> None:
    st.session_state["v2_paper_on"] = False
    st.session_state["v2_real_on"] = False
    st.session_state["v3_real_confirm_armed"] = False


def _fetch_nifty_spot_card(dhan_id: str, dhan_tok: str, date_str: str) -> dict:
    info = {"ltp": None, "chg": None, "pct": None, "high": None, "low": None, "df": pd.DataFrame()}
    try:
        next_day = (datetime.strptime(date_str, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
        df_spot = cached_intraday_candles(dhan_id, dhan_tok, "13", "IDX_I", date_str, next_day)
        if df_spot is not None and not df_spot.empty:
            open_px = float(df_spot.iloc[0]["open"])
            ltp_px = float(df_spot.iloc[-1]["close"])
            high_px = float(df_spot["high"].max())
            low_px = float(df_spot["low"].min())
            chg = ltp_px - open_px
            pct = (chg / open_px * 100.0) if open_px else 0.0
            info.update({"ltp": ltp_px, "chg": chg, "pct": pct, "high": high_px, "low": low_px, "df": df_spot})
    except Exception:
        pass
    return info


# =============================================================================
# 2. SIDEBAR (NO CREDENTIAL FIELDS)
# =============================================================================
NAV_ITEMS = [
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

with st.sidebar:
    st.markdown(
        """
        <div class="lq-sb-top">
            <div class="lq-sb-name">LEO QUANTA ⚡</div>
            <div class="lq-sb-tag">NSE Derivatives Terminal</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.session_state["v3_nav"] = st.radio(
        "Navigation",
        NAV_ITEMS,
        index=NAV_ITEMS.index(st.session_state["v3_nav"]) if st.session_state["v3_nav"] in NAV_ITEMS else 0,
        label_visibility="collapsed",
    )

    st.markdown("---")
    st.session_state["v2_theme"] = st.radio(
        "Theme",
        ["Day Mode", "Night Mode"],
        index=0 if st.session_state["v2_theme"] == "Day Mode" else 1,
        horizontal=True,
    )

    if st.button("Refresh Live Data", use_container_width=True):
        cached_intraday_candles.clear()
        st.rerun()

    if st.button("Logout", use_container_width=True):
        clear_all_session_and_disk_credentials()
        st.rerun()

    st.markdown(
        f"""
        <div class="lq-sb-userbox">
            <div class="lq-sb-user-title">{active_user.upper()}</div>
            <div class="lq-sb-user-sub">Institutional Pro • {APP_VERSION}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

inject_v2_theme(st.session_state["v2_theme"])

nav_page = st.session_state["v3_nav"]
index_choice = st.session_state["v3_index_choice"]
lot_size = 65 if index_choice == "NIFTY" else 20
strike_step = 50 if index_choice == "NIFTY" else 100
scan_date = st.session_state["v3_scan_date"]
atm_mode = st.session_state["v3_atm_mode"]
manual_atm = int(st.session_state["v3_manual_atm"])
price_min = int(st.session_state["v3_price_min"])
price_max = int(st.session_state["v3_price_max"])
filter_only_range = bool(st.session_state["v3_filter_range"])
num_otm_itm = int(st.session_state["v3_num_sides"])
risk_per_trade = float(st.session_state["v3_risk"])
target_amount = float(st.session_state["v3_target"])
max_sweep_depth = float(st.session_state["v3_max_sweep"])
min_buffer = float(st.session_state["v3_min_buf"])
auto_hide_weak = bool(st.session_state["v3_auto_hide"])
enable_same_min_cap = bool(st.session_state["v3_same_min_cap"])
enable_expiry_cutoff = bool(st.session_state["v3_expiry_cutoff"])
auto_sl_live = bool(st.session_state["v3_auto_sl"])

# =============================================================================
# 3. HEADER, DISCIPLINE STRIP & MODE SWITCHES
# =============================================================================
market_open = is_nse_market_open()
dhan_connected = bool(dhan_session.get("verified") and dhan_client_id and dhan_access_token)
active_mode = "REAL" if st.session_state["v2_real_on"] else ("PAPER" if st.session_state["v2_paper_on"] else "OFF")
bot_running = active_mode in ("PAPER", "REAL") and dhan_connected

st.markdown(
    f"""
    <div class="lq-topbar">
        <div class="lq-brand-row">
            <div class="lq-mark">LQ</div>
            <div>
                <p class="lq-h1">LEO QUANTA ⚡</p>
                <p class="lq-h1-sub">LIVE DHANHQ / NSE AUTO-TRADING BOT • {active_user.upper()}</p>
            </div>
        </div>
        <div class="lq-status-group">
            <span class="lq-chip {'lq-chip-ok' if bot_running else 'lq-chip-warn'}">{'BOT RUNNING' if bot_running else 'BOT PAUSED'}</span>
            <span class="lq-chip {'lq-chip-ok' if dhan_connected else 'lq-chip-bad'}">{'DHAN CONNECTED' if dhan_connected else 'DHAN DISCONNECTED'}</span>
            <span class="lq-chip {'lq-chip-ok' if market_open else 'lq-chip-bad'}">{'MARKET OPEN' if market_open else 'MARKET CLOSED'}</span>
            <span class="lq-chip lq-chip-info">{index_choice}</span>
        </div>
    </div>
    <div class="lq-rule-strip">
        <span class="lq-rule-keys">TRADE LESS • WAIT MORE • PROTECT CAPITAL.</span>
        <span class="lq-rule-note">Let the algorithm handle the execution. You focus on the discipline.</span>
    </div>
    """,
    unsafe_allow_html=True,
)

c_mkt, c_pap, c_real, c_stop = st.columns([1.15, 1.45, 1.45, 0.85])
with c_mkt:
    st.session_state["v3_index_choice"] = st.selectbox(
        "Market",
        ["NIFTY", "SENSEX"],
        index=0 if index_choice == "NIFTY" else 1,
        label_visibility="collapsed",
    )
    index_choice = st.session_state["v3_index_choice"]
    lot_size = 65 if index_choice == "NIFTY" else 20
    strike_step = 50 if index_choice == "NIFTY" else 100

with c_pap:
    paper_on = st.session_state["v2_paper_on"]
    if st.button(
        f"{'Active: ' if paper_on else ''}PAPER TRADE MODE – Safe Simulation",
        use_container_width=True,
        type="primary" if paper_on else "secondary",
    ):
        _activate_paper_mode()
        st.success("Paper Trade Mode active.")
        st.rerun()

with c_real:
    real_on = st.session_state["v2_real_on"]
    if not real_on:
        if st.button("REAL TRADE MODE – DhanHQ Live Orders", use_container_width=True):
            st.session_state["v3_real_confirm_armed"] = True
            st.rerun()
    else:
        st.button("Active: REAL TRADE MODE", use_container_width=True, type="primary", disabled=True)

with c_stop:
    if st.button("Stop Mode", use_container_width=True):
        _disable_all_trading_modes()
        st.info("Trading mode set to paused.")
        st.rerun()

if st.session_state.get("v3_real_confirm_armed") and not st.session_state["v2_real_on"]:
    st.warning("Real Trade Mode will place live orders on DhanHQ. Confirm to proceed.")
    y_col, n_col = st.columns([1, 1])
    with y_col:
        if st.button("Confirm Real Trade Mode", type="primary", use_container_width=True):
            _activate_real_mode_confirmed()
            st.success("Real Trade Mode enabled.")
            st.rerun()
    with n_col:
        if st.button("Cancel", use_container_width=True):
            st.session_state["v3_real_confirm_armed"] = False
            st.rerun()

active_mode = "REAL" if st.session_state["v2_real_on"] else ("PAPER" if st.session_state["v2_paper_on"] else "OFF")
bot_running = active_mode in ("PAPER", "REAL") and dhan_connected

# =============================================================================
# 4. DEDICATED SETTINGS SUB-VIEWS
# =============================================================================
if nav_page == "Session & Connection":
    st.markdown('<div class="lq-panel"><p class="lq-panel-title">Session &amp; Connection</p></div>', unsafe_allow_html=True)
    st.info(f"User: **{active_user}** | Dhan Client ID: **`{dhan_client_id}`** | Status: **{'CONNECTED' if dhan_connected else 'DISCONNECTED'}**")
    if st.button("Reopen Dhan Connection Page", type="primary"):
        st.session_state["lq_force_dhan_page"] = True
        st.rerun()

elif nav_page == "Scanner & ATM Settings":
    with st.form("form_atm_settings"):
        st.subheader("Scanner & ATM Settings")
        f_date = st.date_input("Scan Date", value=scan_date)
        f_atm = st.radio(
            "ATM Selection",
            ["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"],
            index=["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"].index(atm_mode),
        )
        f_man = st.number_input("Manual ATM Strike", value=manual_atm, step=strike_step)
        if st.form_submit_button("Save Scanner Settings", type="primary"):
            st.session_state["v3_scan_date"] = f_date
            st.session_state["v3_atm_mode"] = f_atm
            st.session_state["v3_manual_atm"] = int(f_man)
            cached_intraday_candles.clear()
            st.success("Scanner settings saved.")
            st.rerun()

elif nav_page == "Strike Price Filter":
    with st.form("form_price_filter"):
        st.subheader("Strike Price Filter")
        f_min = st.number_input("Min 9:15 Price (₹)", value=price_min, step=10)
        f_max = st.number_input("Max 9:15 Price (₹)", value=price_max, step=10)
        f_only = st.checkbox("Show Only Selected Price Range", value=filter_only_range)
        f_sides = st.slider("Strikes Each Side (ATM ± N)", 1, 10, num_otm_itm)
        if st.form_submit_button("Save Strike Filter", type="primary"):
            st.session_state["v3_price_min"] = int(f_min)
            st.session_state["v3_price_max"] = int(f_max)
            st.session_state["v3_filter_range"] = bool(f_only)
            st.session_state["v3_num_sides"] = int(f_sides)
            st.success("Strike filter saved.")
            st.rerun()

elif nav_page == "Trade Rules":
    with st.form("form_trade_rules"):
        st.subheader("Trade Rules")
        f_risk = st.number_input("Risk Per Trade (₹)", value=int(risk_per_trade), step=500)
        f_tgt = st.number_input("Target Profit (₹)", value=int(target_amount), step=500)
        f_sweep = st.number_input("Max Sweep Depth (pts)", value=float(max_sweep_depth), step=1.0)
        f_buf = st.number_input("Min Buffer Above Pivot (pts)", value=float(min_buffer), step=0.5)
        f_weak = st.checkbox("Auto-hide weak entries (<1%)", value=auto_hide_weak)
        f_cap = st.checkbox("1 Entry Per Minute Cap", value=enable_same_min_cap)
        f_exp = st.checkbox("Expiry Day: No entries after 3:00 PM", value=enable_expiry_cutoff)
        if st.form_submit_button("Save Trade Rules", type="primary"):
            st.session_state["v3_risk"] = float(f_risk)
            st.session_state["v3_target"] = float(f_tgt)
            st.session_state["v3_max_sweep"] = float(f_sweep)
            st.session_state["v3_min_buf"] = float(f_buf)
            st.session_state["v3_auto_hide"] = bool(f_weak)
            st.session_state["v3_same_min_cap"] = bool(f_cap)
            st.session_state["v3_expiry_cutoff"] = bool(f_exp)
            st.success("Trade rules saved.")
            st.rerun()

elif nav_page == "Safety Settings":
    with st.form("form_safety"):
        st.subheader("Safety Settings")
        f_sl = st.checkbox("Auto-place Stop-Loss order on Real Trade", value=auto_sl_live)
        if st.form_submit_button("Save Safety Settings", type="primary"):
            st.session_state["v3_auto_sl"] = bool(f_sl)
            st.success("Safety settings saved.")
            st.rerun()

elif nav_page == "Account & Plan":
    st.markdown('<div class="lq-panel"><p class="lq-panel-title">Account &amp; Plan</p></div>', unsafe_allow_html=True)
    st.write(f"**User:** {active_user}")
    st.write("**Plan:** Institutional Pro")
    st.write(f"**Version:** {APP_VERSION}")
    st.write(f"**Dhan Client ID:** `{dhan_client_id}`")

# =============================================================================
# 5. MAIN LIVE WORKSPACE
# =============================================================================
auto_interval = "10s" if market_open else None


@st.fragment(run_every=auto_interval)
def live_workspace():
    now_ist_str = (datetime.utcnow() + timedelta(hours=5, minutes=30)).strftime("%d %b %Y, %I:%M:%S %p IST")
    dhan = get_dhan_client(dhan_client_id, dhan_access_token)

    try:
        avail_bal, utilized_amt, raw_funds = fetch_fund_limits(dhan)
        if isinstance(raw_funds, dict) and str(raw_funds.get("status", "")).lower() == "failure":
            mark_user_token_expired(active_user)
            st.rerun()
    except Exception:
        mark_user_token_expired(active_user)
        st.rerun()

    is_live_now = is_nse_market_open()
    date_str = scan_date.strftime("%Y-%m-%d")
    spot_info = _fetch_nifty_spot_card(dhan_client_id, dhan_access_token, date_str)

    df_sum = pd.DataFrame()
    df_trades = pd.DataFrame()

    if scan_date.weekday() >= 5:
        st.info(f"NSE is closed on **{scan_date.strftime('%d %b %Y, %A')}**. Showing real DhanHQ capital and account summary.")
    else:
        next_day = (scan_date + timedelta(days=1)).strftime("%Y-%m-%d")
        scrip_df = load_dhan_scrip_master()
        opt_df, nearest_expiry, exch_seg = get_option_chain_instruments(scrip_df, index_choice, scan_date)
        is_expiry_day = (scan_date == nearest_expiry)

        atm_strike = cached_atm_strike(dhan_client_id, dhan_access_token, index_choice, atm_mode, date_str, strike_step, manual_atm)
        strikes = [atm_strike + i * strike_step for i in range(-num_otm_itm, num_otm_itm + 1)]
        tasks = []
        for s in strikes:
            for opt_type in ["CE", "PE"]:
                m = opt_df[(opt_df["STRIKE"] == float(s)) & (opt_df["SEM_OPTION_TYPE"] == opt_type)]
                if not m.empty:
                    sec_id = str(m.iloc[0]["SEM_SMST_SECURITY_ID"])
                    tasks.append((dhan_client_id, dhan_access_token, sec_id, exch_seg, f"{index_choice} {s} {opt_type}", s, opt_type, date_str, next_day))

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
            ph, pl, pc = prev_ohlc if prev_ohlc else (float(df_intraday.iloc[0]["high"]), float(df_intraday.iloc[0]["low"]), open_915)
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

            moneyness = (s - atm_strike) if opt_type == "CE" else (atm_strike - s)
            tag = "ATM" if s == atm_strike else (f"ITM {abs(s - atm_strike) // strike_step}" if moneyness < 0 else f"OTM {abs(s - atm_strike) // strike_step}")

            strike_summary.append({
                "Strike": label,
                "Type": opt_type,
                "Tag": tag,
                "9:15 Price (₹)": round(open_915, 2),
                f"In ₹{price_min}-{price_max}?": "✅ YES" if in_range else "—",
                "Entries": len(trades),
                "Target Hit": sum(1 for tr in trades if tr["Status"] == "TARGET HIT"),
                "SL Hit": sum(1 for tr in trades if "SL HIT" in str(tr["Status"])),
                "Net P&L (₹)": sum(tr["P&L (₹)"] for tr in trades),
            })

            for tr in trades:
                tr.update({"Type": opt_type, "Tag": tag, "Security ID": sec_id, "Exchange Segment": exch_seg})
                all_trades.append(tr)

        if all_trades:
            df_trades = pd.DataFrame(all_trades).sort_values(by=["Entry Time", "Strike"]).reset_index(drop=True)
            if enable_same_min_cap:
                df_trades = df_trades.groupby("Entry Time", sort=False).head(1).reset_index(drop=True)
            if active_mode in ("PAPER", "REAL"):
                execute_entries_auto(df_trades, active_mode, dhan, date_str, auto_sl_live, is_live_now)

        if strike_summary:
            df_sum = pd.DataFrame(strike_summary).sort_values("Strike").reset_index(drop=True)

    paper_orders = st.session_state.get("paper_orders", [])
    real_orders_bot = st.session_state.get("real_orders", [])
    live_dhan_orders = []
    if active_mode == "REAL":
        try:
            ob_resp = dhan.get_order_list()
            if isinstance(ob_resp, dict) and ob_resp.get("status") == "success" and ob_resp.get("data"):
                live_dhan_orders = ob_resp["data"]
        except Exception:
            live_dhan_orders = []

    open_orders_cnt = len(live_dhan_orders) if active_mode == "REAL" else (len(paper_orders) if active_mode == "PAPER" else 0)
    total_entries = len(df_trades)
    target_hits = int((df_trades["Status"] == "TARGET HIT").sum()) if not df_trades.empty else 0
    sl_hits = int(df_trades["Status"].astype(str).str.contains("SL HIT").sum()) if not df_trades.empty else 0
    active_open_trades = int((df_trades["Status"] == "OPEN AT EOD").sum()) if not df_trades.empty else 0

    realized_pnl = float(df_trades[df_trades["Status"] != "OPEN AT EOD"]["P&L (₹)"].sum()) if not df_trades.empty else 0.0
    unrealized_pnl = float(df_trades[df_trades["Status"] == "OPEN AT EOD"]["P&L (₹)"].sum()) if not df_trades.empty else 0.0
    net_pnl = realized_pnl + unrealized_pnl
    win_rate = (target_hits / (target_hits + sl_hits) * 100.0) if (target_hits + sl_hits) > 0 else 0.0

    pnl_cls = "lq-pos" if net_pnl >= 0 else "lq-neg"
    fmt_inr = lambda v: f"+₹{v:,.0f}" if v > 0 else (f"-₹{abs(v):,.0f}" if v < 0 else "₹0")

    st.markdown(
        f"""
        <div class="lq-grid-3">
            <div class="lq-metric">
                <div class="lq-metric-title">Available Capital</div>
                <div class="lq-metric-num lq-blue">₹{avail_bal:,.2f}</div>
            </div>
            <div class="lq-metric">
                <div class="lq-metric-title">Margin Utilized</div>
                <div class="lq-metric-num lq-amber">₹{utilized_amt:,.2f}</div>
            </div>
            <div class="lq-metric">
                <div class="lq-metric-title">Open Orders</div>
                <div class="lq-metric-num">{open_orders_cnt}</div>
            </div>
        </div>
        <div class="lq-grid-6">
            <div class="lq-metric">
                <div class="lq-metric-title">Total Entries</div>
                <div class="lq-metric-num">{total_entries}</div>
            </div>
            <div class="lq-metric">
                <div class="lq-metric-title">Target Hits</div>
                <div class="lq-metric-num lq-pos">{target_hits}</div>
            </div>
            <div class="lq-metric">
                <div class="lq-metric-title">Stop Loss Hits</div>
                <div class="lq-metric-num lq-neg">{sl_hits}</div>
            </div>
            <div class="lq-metric">
                <div class="lq-metric-title">Active / Open Trades</div>
                <div class="lq-metric-num lq-amber">{active_open_trades}</div>
            </div>
            <div class="lq-metric">
                <div class="lq-metric-title">Net P&amp;L</div>
                <div class="lq-metric-num {pnl_cls}">{fmt_inr(net_pnl)}</div>
            </div>
            <div class="lq-metric">
                <div class="lq-metric-title">Win Rate</div>
                <div class="lq-metric-num">{win_rate:.1f}%</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    main_col, side_col = st.columns([1.7, 1.0], gap="medium")

    with main_col:
        scanner_status = "SCANNER RUNNING" if dhan_connected else "SCANNER STOPPED"
        st.markdown(
            f"""
            <div class="lq-panel">
                <div class="lq-panel-head">
                    <p class="lq-panel-title">Strike Scanner</p>
                    <span class="lq-chip {'lq-chip-ok' if dhan_connected else 'lq-chip-bad'}">{scanner_status} • {now_ist_str}</span>
                </div>
            """,
            unsafe_allow_html=True,
        )
        render_v2_strike_table(df_sum, price_min, price_max)
        st.markdown("</div>", unsafe_allow_html=True)

        if nav_page in ("Dashboard", "Paper Trade (Simulation)", "Real Trade (Live Orders)", "Reports & Logs"):
            st.markdown('<div class="lq-panel"><div class="lq-panel-head"><p class="lq-panel-title">Trade &amp; Execution Log</p></div>', unsafe_allow_html=True)
            render_v2_trade_log(df_trades)
            if active_mode == "PAPER" and paper_orders:
                st.dataframe(pd.DataFrame(paper_orders), use_container_width=True, hide_index=True)
            elif active_mode == "REAL" and (live_dhan_orders or real_orders_bot):
                st.dataframe(pd.DataFrame(live_dhan_orders or real_orders_bot), use_container_width=True, hide_index=True)
            st.markdown("</div>", unsafe_allow_html=True)

    with side_col:
        st.markdown('<div class="lq-panel"><div class="lq-panel-head"><p class="lq-panel-title">NIFTY 50 Market</p></div>', unsafe_allow_html=True)
        if spot_info["ltp"] is not None:
            chg_cls = "lq-pos" if spot_info["chg"] >= 0 else "lq-neg"
            st.markdown(
                f"""
                <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:8px;">
                    <span style="font-size:22px;font-weight:700;">{spot_info['ltp']:,.2f}</span>
                    <span class="{chg_cls}" style="font-size:12.5px;font-weight:700;">{spot_info['chg']:+.2f} ({spot_info['pct']:+.2f}%)</span>
                </div>
                <div class="lq-kv-row"><span class="lq-kv-label">Day High</span><span class="lq-kv-val">{spot_info['high']:,.2f}</span></div>
                <div class="lq-kv-row"><span class="lq-kv-label">Day Low</span><span class="lq-kv-val">{spot_info['low']:,.2f}</span></div>
                """,
                unsafe_allow_html=True,
            )
            if not spot_info["df"].empty and "close" in spot_info["df"].columns:
                st.line_chart(spot_info["df"][["timestamp", "close"]].set_index("timestamp"), height=145, use_container_width=True)
        else:
            st.caption("NIFTY 50 intraday spot data is not available for the selected date/session.")
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown(
            f"""
            <div class="lq-panel">
                <div class="lq-panel-head"><p class="lq-panel-title">Today's Performance</p></div>
                <div class="lq-kv-row"><span class="lq-kv-label">Realized P&amp;L</span><span class="lq-kv-val {'lq-pos' if realized_pnl >= 0 else 'lq-neg'}">{fmt_inr(realized_pnl)}</span></div>
                <div class="lq-kv-row"><span class="lq-kv-label">Unrealized P&amp;L</span><span class="lq-kv-val {'lq-pos' if unrealized_pnl >= 0 else 'lq-neg'}">{fmt_inr(unrealized_pnl)}</span></div>
                <div class="lq-kv-row"><span class="lq-kv-label">Total P&amp;L</span><span class="lq-kv-val {pnl_cls}">{fmt_inr(net_pnl)}</span></div>
            </div>
            <div class="lq-panel">
                <div class="lq-panel-head">
                    <p class="lq-panel-title">Strategy Status</p>
                    <span class="lq-chip {'lq-chip-ok' if bot_running else 'lq-chip-warn'}">{'ACTIVE' if bot_running else 'INACTIVE'}</span>
                </div>
                <div class="lq-kv-row"><span class="lq-kv-label">Leo Quanta</span><span class="lq-kv-val">{'Active' if bot_running else 'Inactive'}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )


live_workspace()
