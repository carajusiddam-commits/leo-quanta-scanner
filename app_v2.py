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

st.set_page_config(
    page_title="LEO QUANTA",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# =============================================================================
# 1. CLEAN WHITE THEME + LIGHT GREY SIDEBAR + BLUE ACCENTS
# =============================================================================
st.markdown(
    """
    <style>
    .stApp {
        background-color: #FFFFFF;
        color: #111827;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
    }
    .block-container {
        max-width: 1400px;
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }

    /* Light Grey Sidebar */
    section[data-testid="stSidebar"] {
        background-color: #F3F4F6 !important;
        border-right: 1px solid #E5E7EB;
    }
    section[data-testid="stSidebar"] * {
        color: #111827;
    }
    section[data-testid="stSidebar"] .stRadio > div {
        gap: 4px;
    }
    section[data-testid="stSidebar"] .stRadio > div > label {
        padding: 6px 10px;
        border-radius: 6px;
        font-size: 14px;
    }
    section[data-testid="stSidebar"] .stRadio > div > label:hover {
        background-color: #E5E7EB;
    }

    /* Top Header */
    .lq-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 12px;
        padding-bottom: 12px;
        border-bottom: 1px solid #E5E7EB;
        margin-bottom: 14px;
    }
    .lq-title {
        font-size: 22px;
        font-weight: 700;
        color: #111827;
        margin: 0;
    }
    .lq-tags {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        align-items: center;
    }
    .lq-tag {
        font-size: 12px;
        font-weight: 600;
        padding: 4px 10px;
        border-radius: 6px;
        background-color: #F3F4F6;
        color: #374151;
        border: 1px solid #E5E7EB;
    }
    .lq-tag-accent {
        background-color: #EFF6FF;
        color: #1D4ED8;
        border-color: #BFDBFE;
    }

    /* Cards */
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
        margin-bottom: 18px;
    }
    .lq-card {
        background-color: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 8px;
        padding: 14px 16px;
    }
    .lq-card-label {
        font-size: 12px;
        font-weight: 500;
        color: #6B7280;
        margin-bottom: 4px;
    }
    .lq-card-val {
        font-size: 20px;
        font-weight: 700;
        color: #111827;
    }

    /* Strictly P&L Colors */
    .pnl-pos { color: #16A34A !important; }
    .pnl-neg { color: #DC2626 !important; }

    /* Key-Value Panel */
    .lq-panel {
        background-color: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 8px;
        padding: 16px;
        margin-bottom: 12px;
    }
    .lq-panel-title {
        font-size: 14px;
        font-weight: 600;
        color: #111827;
        margin: 0 0 10px 0;
    }
    .lq-kv {
        display: flex;
        justify-content: space-between;
        padding: 6px 0;
        border-bottom: 1px solid #F3F4F6;
        font-size: 13.5px;
    }
    .lq-kv:last-child {
        border-bottom: none;
    }
    .lq-kv-label {
        color: #6B7280;
    }
    .lq-kv-val {
        font-weight: 600;
        color: #111827;
    }

    .lq-sb-user {
        margin-top: 16px;
        padding-top: 12px;
        border-top: 1px solid #E5E7EB;
        font-size: 13px;
        font-weight: 600;
        color: #374151;
    }

    @media (max-width: 1100px) {
        .lq-grid-6 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    }
    @media (max-width: 768px) {
        .lq-grid-3 { grid-template-columns: 1fr; }
        .lq-grid-6 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# =============================================================================
# 2. SESSION DEFAULTS
# =============================================================================
_defaults = {
    "lq_nav": "Dashboard",
    "lq_mode": "View only",
    "lq_index": "NIFTY",
    "lq_scan_date": datetime.today().date(),
    "lq_atm_mode": "Auto (Previous Day Closing)",
    "lq_manual_atm": 25800,
    "lq_price_min": 100,
    "lq_price_max": 200,
    "lq_filter_range": True,
    "lq_num_sides": 5,
    "lq_risk": 2500,
    "lq_target": 10000,
    "lq_max_sweep": 15.0,
    "lq_min_buf": 5.0,
    "lq_auto_hide": True,
    "lq_same_min_cap": True,
    "lq_expiry_cutoff": True,
    "lq_auto_sl": True,
}
for k, v in _defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# =============================================================================
# 3. LOGIN & POST-LOGIN DHAN CONNECTION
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
apply_proxy_env(dhan_session["proxy_url"])

if st.session_state.pop("lq_dhan_just_connected", False):
    st.success("Dhan account connected.")


def is_nse_market_open() -> bool:
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    if now_ist.weekday() >= 5:
        return False
    mins = now_ist.hour * 60 + now_ist.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)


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
# 4. SIDEBAR (4 ITEMS, INDEX, SCAN DATE, 3 BUTTONS, USER AT BOTTOM)
# =============================================================================
with st.sidebar:
    st.markdown("### LEO QUANTA")
    nav_page = st.radio(
        "Navigation",
        ["Dashboard", "Orders & Logs", "Settings", "Account"],
        key="lq_nav",
        label_visibility="collapsed",
    )

    st.markdown("---")
    index_choice = st.selectbox("Index", ["NIFTY", "SENSEX"], key="lq_index")
    scan_date = st.date_input("Scan Date", key="lq_scan_date")

    st.markdown("---")
    if st.button("Refresh data", use_container_width=True):
        cached_intraday_candles.clear()
        st.rerun()
    if st.button("Update Dhan token", use_container_width=True):
        st.session_state["lq_force_dhan_page"] = True
        st.rerun()
    if st.button("Logout", use_container_width=True):
        clear_all_session_and_disk_credentials()
        st.rerun()

    st.markdown(f'<div class="lq-sb-user">{active_user}</div>', unsafe_allow_html=True)

lot_size = 65 if index_choice == "NIFTY" else 20
strike_step = 50 if index_choice == "NIFTY" else 100

# =============================================================================
# 5. TOP OF PAGE (TITLE, STATUS TAGS, SINGLE MODE SELECTOR)
# =============================================================================
market_open = is_nse_market_open()
dhan_connected = bool(dhan_session.get("verified") and dhan_client_id and dhan_access_token)
selected_mode = st.session_state["lq_mode"]

st.markdown(
    f"""
    <div class="lq-header">
        <p class="lq-title">LEO QUANTA</p>
        <div class="lq-tags">
            <span class="lq-tag lq-tag-accent">Mode: {selected_mode}</span>
            <span class="lq-tag">{'Dhan Connected' if dhan_connected else 'Dhan Disconnected'}</span>
            <span class="lq-tag">{'Market Open' if market_open else 'Market Closed'}</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

mode_col, _ = st.columns([1.4, 2.6])
with mode_col:
    selected_mode = st.radio(
        "Trading mode",
        ["View only", "Paper", "Real"],
        key="lq_mode",
        horizontal=True,
        label_visibility="collapsed",
    )

if selected_mode == "Real":
    st.warning("Real mode is selected. Live orders will be placed on your DhanHQ account when scanning runs.")

active_mode = "REAL" if selected_mode == "Real" else ("PAPER" if selected_mode == "Paper" else "OFF")

# =============================================================================
# 6. SETTINGS PAGE (4 TABS, INSTANT APPLY, NO SAVE BUTTON)
# =============================================================================
if nav_page == "Settings":
    if active_mode in ("PAPER", "REAL"):
        st.warning(
            f"Trading mode is currently set to **{selected_mode}**. "
            "The bot only scans and trades while you are on **Dashboard** or **Orders & Logs**."
        )

    tab_atm, tab_filter, tab_rules, tab_safety = st.tabs(
        ["ATM selection", "Strike filter", "Trade rules", "Safety"]
    )

    with tab_atm:
        st.radio(
            "ATM selection method",
            ["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"],
            key="lq_atm_mode",
        )
        st.number_input("Manual ATM strike", step=strike_step, key="lq_manual_atm")

    with tab_filter:
        c1, c2 = st.columns(2)
        with c1:
            st.number_input("Min 9:15 premium (₹)", step=10, key="lq_price_min")
        with c2:
            st.number_input("Max 9:15 premium (₹)", step=10, key="lq_price_max")
        st.checkbox("Show only strikes within premium range", key="lq_filter_range")
        st.slider("Strikes each side (ATM ± N)", 1, 10, key="lq_num_sides")

    with tab_rules:
        c1, c2 = st.columns(2)
        with c1:
            st.number_input("Risk per trade (₹)", step=500, key="lq_risk")
            st.number_input("Max sweep depth (pts)", step=1.0, key="lq_max_sweep")
            st.checkbox("One entry per minute", key="lq_same_min_cap")
        with c2:
            st.number_input("Target profit (₹)", step=500, key="lq_target")
            st.number_input("Min buffer above pivot (pts)", step=0.5, key="lq_min_buf")
            st.checkbox("Expiry day cutoff (no entries after 3:00 PM)", key="lq_expiry_cutoff")
        st.checkbox("Auto-hide weak entries (<1%)", key="lq_auto_hide")

    with tab_safety:
        st.checkbox("Auto stop-loss on real trades", key="lq_auto_sl")

# =============================================================================
# 7. ACCOUNT PAGE
# =============================================================================
elif nav_page == "Account":
    st.markdown(
        f"""
        <div class="lq-panel" style="max-width: 520px;">
            <p class="lq-panel-title">Account details</p>
            <div class="lq-kv"><span class="lq-kv-label">User ID</span><span class="lq-kv-val">{active_user}</span></div>
            <div class="lq-kv"><span class="lq-kv-label">Plan</span><span class="lq-kv-val">Standard</span></div>
            <div class="lq-kv"><span class="lq-kv-label">Dhan Client ID</span><span class="lq-kv-val">{dhan_client_id}</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# =============================================================================
# 8. DASHBOARD & ORDERS/LOGS (LIVE SCANNING & EXECUTION)
# =============================================================================
else:
    auto_interval = "10s" if market_open else None

    @st.fragment(run_every=auto_interval)
    def live_panel():
        dhan = get_dhan_client(dhan_client_id, dhan_access_token)

        try:
            avail_bal, utilized_amt, raw_funds = fetch_fund_limits(dhan)
            if isinstance(raw_funds, dict) and str(raw_funds.get("status", "")).lower() == "failure":
                mark_user_token_expired(active_user)
                st.rerun()
        except Exception:
            mark_user_token_expired(active_user)
            st.rerun()

        atm_mode = st.session_state["lq_atm_mode"]
        manual_atm = int(st.session_state["lq_manual_atm"])
        price_min = int(st.session_state["lq_price_min"])
        price_max = int(st.session_state["lq_price_max"])
        filter_only_range = bool(st.session_state["lq_filter_range"])
        num_otm_itm = int(st.session_state["lq_num_sides"])
        risk_per_trade = float(st.session_state["lq_risk"])
        target_amount = float(st.session_state["lq_target"])
        max_sweep_depth = float(st.session_state["lq_max_sweep"])
        min_buffer = float(st.session_state["lq_min_buf"])
        auto_hide_weak = bool(st.session_state["lq_auto_hide"])
        enable_same_min_cap = bool(st.session_state["lq_same_min_cap"])
        enable_expiry_cutoff = bool(st.session_state["lq_expiry_cutoff"])
        auto_sl_live = bool(st.session_state["lq_auto_sl"])

        is_live_now = is_nse_market_open()
        date_str = scan_date.strftime("%Y-%m-%d")
        spot_info = _fetch_nifty_spot_card(dhan_client_id, dhan_access_token, date_str)

        df_sum = pd.DataFrame()
        df_trades = pd.DataFrame()

        if scan_date.weekday() >= 5:
            st.info(f"NSE is closed on {scan_date.strftime('%d %b %Y')}. Showing Dhan account balances.")
        else:
            next_day = (scan_date + timedelta(days=1)).strftime("%Y-%m-%d")
            scrip_df = load_dhan_scrip_master()
            opt_df, nearest_expiry, exch_seg = get_option_chain_instruments(scrip_df, index_choice, scan_date)
            is_expiry_day = (scan_date == nearest_expiry)

            atm_strike = cached_atm_strike(
                dhan_client_id, dhan_access_token, index_choice, atm_mode, date_str, strike_step, manual_atm
            )
            strikes = [atm_strike + i * strike_step for i in range(-num_otm_itm, num_otm_itm + 1)]
            tasks = []
            for s in strikes:
                for opt_type in ["CE", "PE"]:
                    m = opt_df[(opt_df["STRIKE"] == float(s)) & (opt_df["SEM_OPTION_TYPE"] == opt_type)]
                    if not m.empty:
                        sec_id = str(m.iloc[0]["SEM_SMST_SECURITY_ID"])
                        tasks.append((
                            dhan_client_id, dhan_access_token, sec_id, exch_seg,
                            f"{index_choice} {s} {opt_type}", s, opt_type, date_str, next_day,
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

                moneyness = (s - atm_strike) if opt_type == "CE" else (atm_strike - s)
                tag = "ATM" if s == atm_strike else (
                    f"ITM {abs(s - atm_strike) // strike_step}" if moneyness < 0
                    else f"OTM {abs(s - atm_strike) // strike_step}"
                )

                strike_summary.append({
                    "Strike": label,
                    "Type": opt_type,
                    "Tag": tag,
                    "9:15 Price (₹)": round(open_915, 2),
                    "In range": "Yes" if in_range else "No",
                    "Entries": len(trades),
                    "Target": sum(1 for tr in trades if tr["Status"] == "TARGET HIT"),
                    "SL": sum(1 for tr in trades if "SL HIT" in str(tr["Status"])),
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
        open_trades = int((df_trades["Status"] == "OPEN AT EOD").sum()) if not df_trades.empty else 0

        realized_pnl = float(df_trades[df_trades["Status"] != "OPEN AT EOD"]["P&L (₹)"].sum()) if not df_trades.empty else 0.0
        unrealized_pnl = float(df_trades[df_trades["Status"] == "OPEN AT EOD"]["P&L (₹)"].sum()) if not df_trades.empty else 0.0
        net_pnl = realized_pnl + unrealized_pnl
        win_rate = (target_hits / (target_hits + sl_hits) * 100.0) if (target_hits + sl_hits) > 0 else 0.0

        def _pnl_cls(v: float) -> str:
            if v > 0:
                return "pnl-pos"
            if v < 0:
                return "pnl-neg"
            return ""

        def _fmt_pnl(v: float) -> str:
            if v > 0:
                return f"+₹{v:,.0f}"
            if v < 0:
                return f"-₹{abs(v):,.0f}"
            return "₹0"

        def _style_pnl_df(df: pd.DataFrame, col: str):
            def _cell(val):
                try:
                    num = float(val)
                    if num > 0:
                        return "color: #16A34A; font-weight: 600;"
                    if num < 0:
                        return "color: #DC2626; font-weight: 600;"
                except Exception:
                    pass
                return ""
            if col in df.columns:
                return df.style.map(_cell, subset=[col])
            return df

        if nav_page == "Dashboard":
            # 1. Account cards
            st.markdown(
                f"""
                <div class="lq-grid-3">
                    <div class="lq-card">
                        <div class="lq-card-label">Available capital</div>
                        <div class="lq-card-val">₹{avail_bal:,.2f}</div>
                    </div>
                    <div class="lq-card">
                        <div class="lq-card-label">Margin used</div>
                        <div class="lq-card-val">₹{utilized_amt:,.2f}</div>
                    </div>
                    <div class="lq-card">
                        <div class="lq-card-label">Open orders</div>
                        <div class="lq-card-val">{open_orders_cnt}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            # 2. Performance cards
            st.markdown(
                f"""
                <div class="lq-grid-6">
                    <div class="lq-card">
                        <div class="lq-card-label">Net P&amp;L</div>
                        <div class="lq-card-val {_pnl_cls(net_pnl)}">{_fmt_pnl(net_pnl)}</div>
                    </div>
                    <div class="lq-card">
                        <div class="lq-card-label">Win rate</div>
                        <div class="lq-card-val">{win_rate:.1f}%</div>
                    </div>
                    <div class="lq-card">
                        <div class="lq-card-label">Entries</div>
                        <div class="lq-card-val">{total_entries}</div>
                    </div>
                    <div class="lq-card">
                        <div class="lq-card-label">Target hits</div>
                        <div class="lq-card-val">{target_hits}</div>
                    </div>
                    <div class="lq-card">
                        <div class="lq-card-label">SL hits</div>
                        <div class="lq-card-val">{sl_hits}</div>
                    </div>
                    <div class="lq-card">
                        <div class="lq-card-label">Open trades</div>
                        <div class="lq-card-val">{open_trades}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            # 3. NIFTY 50 chart next to session P&L and bot status
            left_col, right_col = st.columns([1.6, 1.0], gap="medium")
            with left_col:
                st.markdown('<div class="lq-panel"><p class="lq-panel-title">NIFTY 50</p>', unsafe_allow_html=True)
                if spot_info["ltp"] is not None:
                    c1, c2, c3 = st.columns(3)
                    c1.metric("Last price", f"{spot_info['ltp']:,.2f}", f"{spot_info['chg']:+.2f} ({spot_info['pct']:+.2f}%)")
                    c2.metric("Day high", f"{spot_info['high']:,.2f}")
                    c3.metric("Day low", f"{spot_info['low']:,.2f}")
                    if not spot_info["df"].empty and "close" in spot_info["df"].columns:
                        st.line_chart(
                            spot_info["df"][["timestamp", "close"]].set_index("timestamp"),
                            height=180,
                            use_container_width=True,
                        )
                else:
                    st.caption("NIFTY 50 intraday data is unavailable for the selected date.")
                st.markdown("</div>", unsafe_allow_html=True)

            with right_col:
                bot_status = "Running" if (active_mode in ("PAPER", "REAL") and dhan_connected) else "Idle"
                st.markdown(
                    f"""
                    <div class="lq-panel">
                        <p class="lq-panel-title">Session P&amp;L</p>
                        <div class="lq-kv"><span class="lq-kv-label">Realized</span><span class="lq-kv-val {_pnl_cls(realized_pnl)}">{_fmt_pnl(realized_pnl)}</span></div>
                        <div class="lq-kv"><span class="lq-kv-label">Unrealized</span><span class="lq-kv-val {_pnl_cls(unrealized_pnl)}">{_fmt_pnl(unrealized_pnl)}</span></div>
                        <div class="lq-kv"><span class="lq-kv-label">Total</span><span class="lq-kv-val {_pnl_cls(net_pnl)}">{_fmt_pnl(net_pnl)}</span></div>
                    </div>
                    <div class="lq-panel">
                        <p class="lq-panel-title">Bot status</p>
                        <div class="lq-kv"><span class="lq-kv-label">State</span><span class="lq-kv-val">{bot_status}</span></div>
                        <div class="lq-kv"><span class="lq-kv-label">Mode</span><span class="lq-kv-val">{selected_mode}</span></div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            # 4. Two tabs: Strikes and Trade log
            tab_strikes, tab_trades = st.tabs(["Strikes", "Trade log"])
            with tab_strikes:
                if df_sum.empty:
                    st.info("No strikes matched the current filter.")
                else:
                    st.dataframe(_style_pnl_df(df_sum, "Net P&L (₹)"), use_container_width=True, hide_index=True)

            with tab_trades:
                if df_trades.empty:
                    st.info("No trades logged for this session.")
                else:
                    st.dataframe(_style_pnl_df(df_trades, "P&L (₹)"), use_container_width=True, hide_index=True)

        elif nav_page == "Orders & Logs":
            t_paper, t_dhan, t_bot, t_trade = st.tabs(
                ["Paper orders", "Dhan order book", "Bot log", "Trade log"]
            )
            with t_paper:
                if paper_orders:
                    st.dataframe(pd.DataFrame(paper_orders), use_container_width=True, hide_index=True)
                else:
                    st.info("No paper orders recorded.")

            with t_dhan:
                if live_dhan_orders:
                    st.dataframe(pd.DataFrame(live_dhan_orders), use_container_width=True, hide_index=True)
                else:
                    st.info("No live orders in Dhan order book.")

            with t_bot:
                if real_orders_bot:
                    st.dataframe(pd.DataFrame(real_orders_bot), use_container_width=True, hide_index=True)
                else:
                    st.info("No bot execution entries recorded.")

            with t_trade:
                if df_trades.empty:
                    st.info("No trades logged for this session.")
                else:
                    st.dataframe(_style_pnl_df(df_trades, "P&L (₹)"), use_container_width=True, hide_index=True)

    live_panel()
