from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import inspect
import pandas as pd
import streamlit as st

from credentials_manager import (
    load_saved_credentials,
    render_credentials_panel,
    apply_proxy_env,
)

# =============================================================================
# 0. LOAD SAVED CREDENTIALS & APPLY STATIC IP PROXY BEFORE DHAN IMPORTS
# =============================================================================
_boot_creds = load_saved_credentials() or {}
apply_proxy_env(_boot_creds.get("proxy_url", ""))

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
from ui_v2 import inject_v2_theme, render_v2_strike_table, render_v2_trade_log

IST = timezone(timedelta(hours=5, minutes=30))

st.set_page_config(
    page_title="LEO QUANTA V2 — Live DhanHQ Dashboard",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "v2_theme" not in st.session_state:
    st.session_state["v2_theme"] = "Day Mode"
if "v2_paper_on" not in st.session_state:
    st.session_state["v2_paper_on"] = False
if "v2_real_on" not in st.session_state:
    st.session_state["v2_real_on"] = False


def _safe_inject_theme(theme_name: str) -> None:
    if not callable(inject_v2_theme):
        return
    try:
        params = inspect.signature(inject_v2_theme).parameters
        positional = [
            p for p in params.values()
            if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        ]
        if len(positional) >= 1:
            inject_v2_theme(theme_name)
        else:
            inject_v2_theme()
    except Exception:
        try:
            inject_v2_theme()
        except Exception:
            pass


_safe_inject_theme(st.session_state.get("v2_theme", "Day Mode"))


def _on_v2_paper():
    if st.session_state["v2_paper_on"]:
        st.session_state["v2_real_on"] = False


def _on_v2_real():
    if st.session_state["v2_real_on"]:
        st.session_state["v2_paper_on"] = False


def is_nse_market_open() -> bool:
    now_ist = datetime.now(IST)
    if now_ist.weekday() >= 5:
        return False
    mins = now_ist.hour * 60 + now_ist.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)


def _extract_hhmm(val) -> str:
    if val is None:
        return "00:00"
    if isinstance(val, (datetime, pd.Timestamp)):
        return val.strftime("%H:%M")
    s = str(val).strip()
    if " " in s:
        s = s.split(" ")[-1]
    return s[:5] if len(s) >= 5 else "00:00"


def apply_leo_trailing_ladder(
    trades_df: pd.DataFrame,
    candles_by_strike: dict,
    t1_trig: float,
    t1_sl: float,
    t2_trig: float,
    t2_sl: float,
    t2_tgt: float,
    t3_trig: float,
    t3_sl: float,
    t3_tgt: float,
) -> pd.DataFrame:
    if trades_df is None or trades_df.empty:
        return trades_df

    out_df = trades_df.copy()

    for idx, row in out_df.iterrows():
        strike_label = str(row.get("Strike", ""))
        df_c = candles_by_strike.get(strike_label)
        qty = int(row.get("Qty", 0) or 0)
        entry_px = float(row.get("Entry", 0.0) or 0.0)
        entry_hhmm = _extract_hhmm(row.get("Entry Time", "00:00"))
        orig_sl = float(row.get("SL", 0.0) or 0.0)
        orig_tgt = float(row.get("Target", 0.0) or 0.0)
        orig_status = str(row.get("Status", ""))
        orig_pnl = float(row.get("P&L (₹)", 0.0) or 0.0)

        if df_c is None or df_c.empty or qty <= 0 or entry_px <= 0 or "timestamp" not in df_c.columns:
            continue

        bar_times = df_c["timestamp"].apply(_extract_hhmm)
        sub_df = df_c[bar_times >= entry_hhmm]
        if sub_df.empty:
            continue

        active_sl = orig_sl
        active_tgt = orig_tgt
        stage = 0
        peak_profit = 0.0
        final_status = orig_status
        final_pnl = orig_pnl
        final_exit_time = str(row.get("Exit Time", ""))

        for _, c_bar in sub_df.iterrows():
            c_high = float(c_bar["high"])
            c_low = float(c_bar["low"])
            c_time = _extract_hhmm(c_bar["timestamp"])

            bar_peak_profit = (c_high - entry_px) * qty
            if bar_peak_profit > peak_profit:
                peak_profit = bar_peak_profit

            if stage < 1 and peak_profit >= t1_trig:
                stage = 1
                active_sl = max(active_sl, round(entry_px + (t1_sl / qty), 2))

            if stage < 2 and peak_profit >= t2_trig:
                stage = 2
                active_sl = max(active_sl, round(entry_px + (t2_sl / qty), 2))
                active_tgt = max(active_tgt, round(entry_px + (t2_tgt / qty), 2))

            if stage < 3 and peak_profit >= t3_trig:
                stage = 3
                active_sl = max(active_sl, round(entry_px + (t3_sl / qty), 2))
                active_tgt = max(active_tgt, round(entry_px + (t3_tgt / qty), 2))

            if active_tgt > 0 and c_high >= active_tgt:
                final_status = "TARGET HIT"
                final_pnl = round((active_tgt - entry_px) * qty, 0)
                final_exit_time = c_time
                break

            if active_sl > 0 and c_low <= active_sl:
                final_status = "TRAILING SL HIT" if stage >= 1 else "SL HIT"
                final_pnl = round((active_sl - entry_px) * qty, 0)
                final_exit_time = c_time
                break

        out_df.at[idx, "SL"] = active_sl
        out_df.at[idx, "Target"] = active_tgt
        out_df.at[idx, "Status"] = final_status
        out_df.at[idx, "P&L (₹)"] = final_pnl
        if final_exit_time:
            out_df.at[idx, "Exit Time"] = final_exit_time

    return out_df


def safe_dhan_session(client_id: str, access_token: str):
    cid = (client_id or "").strip()
    tok = (access_token or "").strip()
    if not (cid and tok):
        return None, 0.0, 0.0, False
    try:
        dhan = get_dhan_client(cid, tok)
        if dhan is None:
            return None, 0.0, 0.0, False
        avail, utilized, _ = fetch_fund_limits(dhan)
        return dhan, float(avail or 0.0), float(utilized or 0.0), True
    except Exception:
        return None, 0.0, 0.0, False


# =============================================================================
# 1. SIDEBAR (DAILY CREDENTIALS BOX FIRST — NO GITHUB EDITS NEEDED)
# =============================================================================
with st.sidebar:
    st.markdown(
        '<div class="v2-brand">'
        '<div class="v2-brand-title">LEO QUANTA ⚡</div>'
        '<div class="v2-brand-sub">Institutional Dashboard V2</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    creds = render_credentials_panel(expanded_default=not bool(_boot_creds.get("dhan_access_token"))) or {}

    with st.expander("🎨 Dashboard Settings", expanded=True):
        st.session_state["v2_theme"] = st.radio(
            "Theme Mode",
            ["Day Mode", "Night Mode"],
            index=0 if st.session_state["v2_theme"] == "Day Mode" else 1,
            horizontal=True,
        )

    with st.expander("⚙️ Scanner & ATM Settings", expanded=True):
        index_choice = st.selectbox("Index", ["NIFTY", "SENSEX"])
        lot_size = 65 if index_choice == "NIFTY" else 20
        strike_step = 50 if index_choice == "NIFTY" else 100
        scan_date = st.date_input("Scan Date", value=datetime.now(IST).date())
        atm_mode = st.radio(
            "ATM Selection",
            ["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"],
            index=0,
        )
        manual_atm = st.number_input(
            "Manual ATM Strike",
            value=25800 if index_choice == "NIFTY" else 84500,
            step=strike_step,
        )

    with st.expander("🎯 9:15 AM Strike Price Filter", expanded=False):
        price_min = st.number_input("Min 9:15 Price (₹)", value=100, step=10)
        price_max = st.number_input("Max 9:15 Price (₹)", value=200, step=10)
        filter_only_range = st.checkbox(f"Show ONLY ₹{price_min}–₹{price_max}", value=False)
        num_otm_itm = st.slider("Strikes Each Side (ATM ± N)", 1, 10, 5)

    with st.expander("📐 Leo Quanta Rules", expanded=False):
        risk_per_trade = st.number_input("Risk Per Trade (₹)", value=2500, step=500)
        target_amount = st.number_input("Target Profit (₹)", value=10000, step=500)
        max_sweep_depth = st.number_input("Max Sweep Depth (pts)", value=15.0, step=1.0)
        min_buffer = st.number_input("Min Buffer Above Pivot (pts)", value=5.0, step=0.5)
        auto_hide_weak = st.checkbox("Auto-hide weak entries (<1%)", value=True)
        enable_same_min_cap = st.checkbox("1 Entry Per Minute Cap", value=True)
        enable_expiry_cutoff = st.checkbox("Expiry Day: No entries after 3:00 PM", value=True)

    with st.expander("📈 Dynamic Trailing SL & Target", expanded=False):
        enable_trailing_ladder = st.checkbox("Enable Trailing Profit Ladder", value=True)
        t1_trig = st.number_input("Stage 1 Profit Trigger (₹)", value=7500.0, step=500.0)
        t1_sl = st.number_input("Stage 1 Lock SL Profit (₹)", value=3000.0, step=500.0)
        t2_trig = st.number_input("Stage 2 Profit Trigger (₹)", value=9500.0, step=500.0)
        t2_sl = st.number_input("Stage 2 Lock SL Profit (₹)", value=7500.0, step=500.0)
        t2_tgt = st.number_input("Stage 2 New Target (₹)", value=12000.0, step=500.0)
        t3_trig = st.number_input("Stage 3 Profit Trigger (₹)", value=11500.0, step=500.0)
        t3_sl = st.number_input("Stage 3 Lock SL Profit (₹)", value=10000.0, step=500.0)
        t3_tgt = st.number_input("Stage 3 New Target (₹)", value=15000.0, step=500.0)

    with st.expander("🛡️ Safety Settings", expanded=False):
        auto_sl_live = st.checkbox("Auto-place SL order on Real Trade", value=True)

# =============================================================================
# 2. USE DASHBOARD CREDENTIALS (OR FALLBACK TO AUTH_MANAGER LOGIN)
# =============================================================================
if creds.get("dhan_client_id") and creds.get("dhan_access_token"):
    auth_user = creds.get("user_id") or st.session_state.get("auth_user") or "Trader"
    dhan_client_id = str(creds["dhan_client_id"]).strip()
    dhan_access_token = str(creds["dhan_access_token"]).strip()
else:
    auth_user, dhan_client_id, dhan_access_token = require_login_and_token()
    dhan_client_id = (dhan_client_id or "").strip()
    dhan_access_token = (dhan_access_token or "").strip()

with st.sidebar:
    with st.expander("👤 Account & Session", expanded=True):
        st.success(f"Logged in as **{auth_user}**")
        st.caption(f"Dhan ID: `{dhan_client_id or 'Not Set'}`")
        if creds.get("proxy_url"):
            st.caption("🌐 Static IP Proxy: Active")
        if st.button("🔄 Refresh Live Data", use_container_width=True):
            cached_intraday_candles.clear()
            st.rerun()
        if st.button("Logout", use_container_width=True):
            for k in ("auth_user", "token_verified", "lq_cred_dhan_access_token"):
                st.session_state.pop(k, None)
            st.rerun()

_safe_inject_theme(st.session_state.get("v2_theme", "Day Mode"))

# =============================================================================
# 3. HEADER & BRAND PHILOSOPHY
# =============================================================================
_, _, _, dhan_connected = safe_dhan_session(dhan_client_id, dhan_access_token)
market_open = is_nse_market_open()
active_mode = "REAL" if st.session_state["v2_real_on"] else ("PAPER" if st.session_state["v2_paper_on"] else "OFF")
bot_running = active_mode in ("PAPER", "REAL")

st.markdown(
    f"""
    <div class="v2-header">
        <div>
            <p class="v2-title">LEO QUANTA ⚡</p>
            <p class="v2-subtitle">LIVE DHANHQ / NSE AUTO-TRADING BOT</p>
        </div>
        <div class="v2-pills">
            <span class="v2-pill {'green' if bot_running else 'orange'}">{'BOT RUNNING' if bot_running else 'BOT PAUSED'}</span>
            <span class="v2-pill {'green' if dhan_connected else 'red'}">{'DHAN CONNECTED' if dhan_connected else 'DHAN DISCONNECTED'}</span>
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

t_col1, t_col2 = st.columns(2)
with t_col1:
    st.toggle("📝 Paper Trade Mode (Safe Simulation)", key="v2_paper_on", on_change=_on_v2_paper)
with t_col2:
    st.toggle("💸 Real Trade Mode (DhanHQ Live Orders)", key="v2_real_on", on_change=_on_v2_real)

# =============================================================================
# 4. LIVE AUTO-REFRESH LOOP (EVERY 10s DURING MARKET HOURS ONLY)
# =============================================================================
auto_interval = "10s" if market_open else None


@st.fragment(run_every=auto_interval)
def live_v2_panel():
    dhan, avail_bal, utilized_amt, cur_conn = safe_dhan_session(dhan_client_id, dhan_access_token)
    is_live_now = is_nse_market_open()

    df_sum = pd.DataFrame()
    df_trades = pd.DataFrame()

    if not cur_conn:
        st.info("DhanHQ is not connected. Enter a valid Client ID and active 24-hour Access Token in the sidebar.")
    elif scan_date.weekday() >= 5:
        st.info(
            f"NSE is CLOSED today (**{scan_date.strftime('%d %b %Y, %A')}**). "
            "Your **real DhanHQ account capital** is shown below. Select a weekday (Mon–Fri) to view strikes and trades."
        )
    else:
        date_str = scan_date.strftime("%Y-%m-%d")
        next_day = (scan_date + timedelta(days=1)).strftime("%Y-%m-%d")
        scrip_df = load_dhan_scrip_master()
        opt_df, nearest_expiry, exch_seg = get_option_chain_instruments(scrip_df, index_choice, scan_date)
        is_expiry_day = (scan_date == nearest_expiry)

        if is_expiry_day and enable_expiry_cutoff:
            st.warning(f"⚠️ **EXPIRY DAY ({nearest_expiry})** — New entries after **3:00 PM IST (15:00)** are automatically blocked.")

        atm_strike = cached_atm_strike(dhan_client_id, dhan_access_token, index_choice, atm_mode, date_str, strike_step, int(manual_atm))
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
                if res is not None and len(res) >= 5 and res[4] is not None and not res[4].empty:
                    fetched_results.append(res)

        fetched_results.sort(key=lambda x: x[1])
        candles_by_strike = {}

        all_trades, strike_summary = [], []
        for sec_id, label, s, opt_type, df_intraday in fetched_results:
            candles_by_strike[label] = df_intraday
            open_915 = float(df_intraday.iloc[0]["open"])
            in_range = price_min <= open_915 <= price_max
            if filter_only_range and not in_range:
                continue

            prev_ohlc = cached_prev_day_ohlc(dhan_client_id, dhan_access_token, sec_id, exch_seg, date_str)
            ph, pl, pc = prev_ohlc if prev_ohlc else (float(df_intraday.iloc[0]["high"]), float(df_intraday.iloc[0]["low"]), open_915)
            fresh_state = init_strike_state(ph, pl, pc)

            trades, _ = process_strike_incremental(
                df=df_intraday, strike_label=label, state=fresh_state,
                lot_size=lot_size, risk_per_trade=risk_per_trade, target_amount=target_amount,
                max_sweep_depth=max_sweep_depth, min_buffer_above_pivot=min_buffer, auto_hide_weak=auto_hide_weak,
            )

            if is_expiry_day and enable_expiry_cutoff:
                trades = [tr for tr in trades if _extract_hhmm(tr.get("Entry Time", "00:00")) < "15:00"]

            moneyness = (s - atm_strike) if opt_type == "CE" else (atm_strike - s)
            tag = "ATM" if s == atm_strike else (f"ITM {abs(s-atm_strike)//strike_step}" if moneyness < 0 else f"OTM {abs(s-atm_strike)//strike_step}")
            strike_summary.append({
                "Strike": label, "Type": opt_type, "Tag": tag, "9:15 Price (₹)": round(open_915, 2),
                f"In ₹{price_min}-{price_max}?": "✅ YES" if in_range else "—",
                "Entries": len(trades),
                "Target Hit": sum(1 for tr in trades if tr.get("Status") == "TARGET HIT"),
                "SL Hit": sum(1 for tr in trades if "SL HIT" in str(tr.get("Status", ""))),
                "Net P&L (₹)": sum(float(tr.get("P&L (₹)", 0.0) or 0.0) for tr in trades),
            })
            for tr in trades:
                tr.update({"Type": opt_type, "Tag": tag, "Security ID": sec_id, "Exchange Segment": exch_seg})
                all_trades.append(tr)

        if all_trades:
            df_trades = pd.DataFrame(all_trades).sort_values(by=["Entry Time", "Strike"]).reset_index(drop=True)
            if enable_same_min_cap:
                df_trades = df_trades.groupby("Entry Time", sort=False).head(1).reset_index(drop=True)

            if enable_trailing_ladder:
                df_trades = apply_leo_trailing_ladder(
                    df_trades,
                    candles_by_strike,
                    float(t1_trig),
                    float(t1_sl),
                    float(t2_trig),
                    float(t2_sl),
                    float(t2_tgt),
                    float(t3_trig),
                    float(t3_sl),
                    float(t3_tgt),
                )

            if active_mode in ("PAPER", "REAL") and dhan is not None:
                execute_entries_auto(df_trades, active_mode, dhan, date_str, auto_sl_live, is_live_now)

        if strike_summary:
            df_sum = pd.DataFrame(strike_summary).sort_values("Strike").reset_index(drop=True)

    paper_orders = st.session_state.get("paper_orders", [])
    real_orders_bot = st.session_state.get("real_orders", [])
    live_dhan_orders = []
    if active_mode == "REAL" and dhan is not None:
        try:
            ob_resp = dhan.get_order_list()
            if isinstance(ob_resp, dict) and ob_resp.get("status") == "success" and ob_resp.get("data"):
                live_dhan_orders = ob_resp["data"]
        except Exception:
            live_dhan_orders = []

    if active_mode == "PAPER":
        op_label = "Orders / Positions (Paper)"
        op_value = f"{len(paper_orders)} Orders"
        op_icon = "📝"
    elif active_mode == "REAL":
        op_label = "Orders / Positions (Real)"
        op_value = f"{len(live_dhan_orders) or len(real_orders_bot)} Orders"
        op_icon = "💸"
    else:
        op_label = "Orders & Positions"
        op_value = "0 Orders"
        op_icon = "📋"

    # =========================================================================
    # 5. KPI CARDS (3RD CARD = ORDERS & POSITIONS)
    # =========================================================================
    total_entries = len(df_trades)
    target_hits = int((df_trades["Status"] == "TARGET HIT").sum()) if (not df_trades.empty and "Status" in df_trades.columns) else 0
    sl_hits = int(df_trades["Status"].astype(str).str.contains("SL HIT").sum()) if (not df_trades.empty and "Status" in df_trades.columns) else 0
    open_trades = int((df_trades["Status"] == "OPEN AT EOD").sum()) if (not df_trades.empty and "Status" in df_trades.columns) else 0
    net_pnl = float(df_trades["P&L (₹)"].sum()) if (not df_trades.empty and "P&L (₹)" in df_trades.columns) else 0.0
    win_rate = (target_hits / (target_hits + sl_hits) * 100.0) if (target_hits + sl_hits) > 0 else 0.0
    pnl_color_cls = "c-green" if net_pnl >= 0 else "c-red"
    pnl_accent = "accent-green" if net_pnl >= 0 else "accent-red"
    pnl_str = f"+₹{net_pnl:,.0f}" if net_pnl > 0 else (f"-₹{abs(net_pnl):,.0f}" if net_pnl < 0 else "₹0")

    st.markdown(
        f"""
        <div class="v2-kpi-grid-3">
            <div class="v2-kpi-card accent-blue">
                <div class="v2-kpi-top"><span class="v2-kpi-label">Available Capital (Dhan)</span><span class="v2-kpi-icon">💰</span></div>
                <div class="v2-kpi-val c-blue">₹{avail_bal:,.2f}</div>
            </div>
            <div class="v2-kpi-card accent-orange">
                <div class="v2-kpi-top"><span class="v2-kpi-label">Margin Utilized</span><span class="v2-kpi-icon">📊</span></div>
                <div class="v2-kpi-val c-orange">₹{utilized_amt:,.2f}</div>
            </div>
            <div class="v2-kpi-card accent-purple">
                <div class="v2-kpi-top"><span class="v2-kpi-label">{op_label}</span><span class="v2-kpi-icon">{op_icon}</span></div>
                <div class="v2-kpi-val c-purple">{op_value}</div>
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

    # =========================================================================
    # 6. ORDERS & POSITIONS PANEL (PAPER OR REAL BASED ON TOGGLE)
    # =========================================================================
    if active_mode == "PAPER":
        st.markdown('<div class="v2-section"><span class="v2-section-title">📝 Paper Orders &amp; Positions</span><span class="v2-section-badge">SIMULATED BUY / SELL</span></div>', unsafe_allow_html=True)
        if paper_orders:
            st.dataframe(pd.DataFrame(paper_orders), use_container_width=True, hide_index=True)
        else:
            st.info("Paper Trade Mode is ON — waiting for valid NSE scanner Buy/Sell entries.")
    elif active_mode == "REAL":
        st.markdown('<div class="v2-section"><span class="v2-section-title">💸 Real Orders &amp; Positions (DhanHQ)</span><span class="v2-section-badge">LIVE MONEY</span></div>', unsafe_allow_html=True)
        t_ob, t_bot = st.tabs(["📘 Live DhanHQ Order Book", "🧾 Bot Execution Log"])
        with t_ob:
            if live_dhan_orders:
                st.dataframe(pd.DataFrame(live_dhan_orders), use_container_width=True, hide_index=True)
            else:
                st.info("No live real-money orders found in DhanHQ Order Book for today.")
        with t_bot:
            if real_orders_bot:
                st.dataframe(pd.DataFrame(real_orders_bot), use_container_width=True, hide_index=True)
            else:
                st.info("Real Trade Mode is ON — waiting for live NSE entries.")

    # =========================================================================
    # 7. STRIKE SCANNER & TRADE LOG
    # =========================================================================
    if not df_sum.empty:
        st.markdown('<div class="v2-section"><span class="v2-section-title">🎯 Strike Scanner (Real NSE Data)</span><span class="v2-section-badge">AUTO 10S LIVE</span></div>', unsafe_allow_html=True)
        render_v2_strike_table(df_sum, int(price_min), int(price_max))

    if not df_trades.empty:
        st.markdown('<div class="v2-section"><span class="v2-section-title">📜 Trade Log</span><span class="v2-section-badge">TRAILING LADDER ON</span></div>', unsafe_allow_html=True)
        render_v2_trade_log(df_trades)


live_v2_panel()
