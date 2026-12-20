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
from ui_v2 import inject_v2_theme, render_v2_strike_table, render_v2_trade_log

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

inject_v2_theme(st.session_state["v2_theme"])

# =============================================================================
# 1. MANDATORY LOGIN / REGISTRATION & 24-HOUR DHAN TOKEN CHECK
# =============================================================================
auth_user, dhan_client_id, dhan_access_token = require_login_and_token()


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


def apply_trailing_profit_ladder(trades_df: pd.DataFrame, df_candles_map: dict, active_mode: str, dhan, auto_sl_live: bool) -> pd.DataFrame:
    """
    Applies the LEO QUANTA Dynamic Profit Ladder:
    - Profit >= ₹7,500  -> Lock SL at +₹3,000 profit
    - Profit >= ₹9,500  -> Lock SL at +₹9,000 profit, expand Target to ₹12,000
    - Profit >= ₹11,500 -> Lock SL at +₹10,000 profit, expand Target to ₹15,000
    Also tracks live open positions on Real Trade mode to show current trailing levels.
    """
    if trades_df.empty:
        return trades_df

    df_out = trades_df.copy()
    ladder_notes = []

    for idx, row in df_out.iterrows():
        label = row["Strike"]
        qty = int(row["Qty"])
        entry_px = float(row["Entry"])
        entry_time = str(row["Entry Time"])
        status = str(row["Status"])
        orig_sl = float(row["SL"])
        orig_tgt = float(row["Target"])

        new_sl = orig_sl
        new_tgt = orig_tgt
        new_status = status
        new_pnl = float(row["P&L (₹)"])
        note = "Initial"

        df_c = df_candles_map.get(label)
        if df_c is not None and qty > 0 and not df_c.empty:
            sub = df_c[df_c["timestamp"] >= entry_time]
            max_profit = 0.0
            stage = 0
            hit_exit = False

            for _, c_row in sub.iterrows():
                c_high = float(c_row["high"])
                c_low = float(c_row["low"])
                peak_pnl = (c_high - entry_px) * qty
                if peak_pnl > max_profit:
                    max_profit = peak_pnl

                # Stage 1: Profit >= ₹7,500 -> SL to +₹3,000
                if stage < 1 and max_profit >= 7500:
                    stage = 1
                    new_sl = round(entry_px + (3000.0 / qty), 2)
                    note = "T1: SL→₹3,000"

                # Stage 2: Profit >= ₹9,500 -> SL to +₹9,000, Target to ₹12,000
                if stage < 2 and max_profit >= 9500:
                    stage = 2
                    new_sl = round(entry_px + (9000.0 / qty), 2)
                    new_tgt = round(entry_px + (12000.0 / qty), 2)
                    note = "T2: SL→₹9,000 | TGT→₹12,000"

                # Stage 3: Profit >= ₹11,500 -> SL to +₹10,000, Target to ₹15,000
                if stage < 3 and max_profit >= 11500:
                    stage = 3
                    new_sl = round(entry_px + (10000.0 / qty), 2)
                    new_tgt = round(entry_px + (15000.0 / qty), 2)
                    note = "T3: SL→₹10,000 | TGT→₹15,000"

                # Check exits after stage upgrades
                if stage >= 1:
                    if c_high >= new_tgt:
                        new_status = "TARGET HIT"
                        new_pnl = round((new_tgt - entry_px) * qty, 0)
                        df_out.at[idx, "Exit Time"] = str(c_row["timestamp"])
                        hit_exit = True
                        break
                    elif c_low <= new_sl:
                        new_status = "TRAILING SL HIT"
                        new_pnl = round((new_sl - entry_px) * qty, 0)
                        df_out.at[idx, "Exit Time"] = str(c_row["timestamp"])
                        hit_exit = True
                        break

            # If in Stage >= 1 and still open, show locked trailing profit floor
            if stage >= 1 and not hit_exit and status == "OPEN AT EOD":
                new_pnl = round((float(sub.iloc[-1]["close"]) - entry_px) * qty, 0)

        df_out.at[idx, "SL"] = new_sl
        df_out.at[idx, "Target"] = new_tgt
        df_out.at[idx, "Status"] = new_status
        df_out.at[idx, "P&L (₹)"] = new_pnl
        ladder_notes.append(note)

    df_out["Trail Status"] = ladder_notes
    return df_out


# =============================================================================
# 2. SIDEBAR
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

    with st.expander("👤 Account & Session", expanded=True):
        st.success(f"Logged in as **{auth_user}**")
        st.caption(f"Dhan ID: `{dhan_client_id}`")
        if st.button("🔄 Refresh Live Data", use_container_width=True):
            cached_intraday_candles.clear()
            st.rerun()
        if st.button("Logout", use_container_width=True):
            st.session_state["auth_user"] = None
            st.session_state["token_verified"] = False
            st.rerun()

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
        enable_expiry_cutoff = st.checkbox("Expiry Day: No entries after 3:00 PM", value=True)
        enable_profit_ladder = st.checkbox("Enable Trailing Profit Ladder (₹7.5k/9.5k/11.5k)", value=True)

    with st.expander("🛡️ Safety Settings", expanded=False):
        auto_sl_live = st.checkbox("Auto-place SL order on Real Trade", value=True)

inject_v2_theme(st.session_state["v2_theme"])

# =============================================================================
# 3. HEADER & BRAND PHILOSOPHY
# =============================================================================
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
            <span class="v2-pill green">DHAN CONNECTED</span>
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
    dhan = get_dhan_client(dhan_client_id, dhan_access_token)
    avail_bal, utilized_amt, _ = fetch_fund_limits(dhan)
    is_live_now = is_nse_market_open()

    df_sum = pd.DataFrame()
    df_trades = pd.DataFrame()

    if scan_date.weekday() >= 5:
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
                if res is not None:
                    fetched_results.append(res)

        fetched_results.sort(key=lambda x: x[1])
        df_candles_map = {}

        all_trades, strike_summary = [], []
        for sec_id, label, s, opt_type, df_intraday in fetched_results:
            df_candles_map[label] = df_intraday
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

            # Expiry Day Rule: Block new entries after 15:00 (3:00 PM IST)
            if is_expiry_day and enable_expiry_cutoff:
                trades = [tr for tr in trades if str(tr.get("Entry Time", "00:00")) < "15:00"]

            moneyness = (s - atm_strike) if opt_type == "CE" else (atm_strike - s)
            tag = "ATM" if s == atm_strike else (f"ITM {abs(s-atm_strike)//strike_step}" if moneyness < 0 else f"OTM {abs(s-atm_strike)//strike_step}")
            strike_summary.append({
                "Strike": label, "Type": opt_type, "Tag": tag, "9:15 Price (₹)": round(open_915, 2),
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

            # Apply Dynamic Profit Ladder (₹7.5k -> SL 3k | ₹9.5k -> SL 9k, TGT 12k | ₹11.5k -> SL 10k, TGT 15k)
            if enable_profit_ladder:
                df_trades = apply_trailing_profit_ladder(df_trades, df_candles_map, active_mode, dhan, auto_sl_live)

            if active_mode in ("PAPER", "REAL"):
                execute_entries_auto(df_trades, active_mode, dhan, date_str, auto_sl_live, is_live_now)

        if strike_summary:
            df_sum = pd.DataFrame(strike_summary).sort_values("Strike").reset_index(drop=True)

    # Fetch live orders/positions count depending on active mode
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
    target_hits = int((df_trades["Status"] == "TARGET HIT").sum()) if not df_trades.empty else 0
    sl_hits = int(df_trades["Status"].astype(str).str.contains("SL HIT").sum()) if not df_trades.empty else 0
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
        st.markdown('<div class="v2-section"><span class="v2-section-title">📜 Trade Log</span><span class="v2-section-badge">PROFIT LADDER ON</span></div>', unsafe_allow_html=True)
        render_v2_trade_log(df_trades)


live_v2_panel()
