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

st.set_page_config(
    page_title="LEO QUANTA",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    div[data-testid="stToolbar"] { display: none !important; }
    div[data-testid="stDecoration"] { display: none !important; }
    div[data-testid="stStatusWidget"] { display: none !important; }
    div[data-testid="stBottom"] { display: none !important; }
    #MainMenu, footer { visibility: hidden; }

    html, body, .stApp {
        background-color: #060B16 !important;
        color: #F8FAFC !important;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    }
    .block-container {
        max-width: 1460px;
        padding-top: 1.0rem !important;
        padding-bottom: 2.0rem !important;
    }

    section[data-testid="stSidebar"] {
        background-color: #091021 !important;
        border-right: 1px solid #17223B !important;
    }
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] .stMarkdown p {
        color: #E2E8F0 !important;
    }

    /* Top Banner */
    .lq-banner {
        background: #0D1528;
        border: 1px solid #1C2A4A;
        border-radius: 14px;
        padding: 16px 22px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 12px;
        margin-bottom: 14px;
    }
    .lq-title {
        font-size: 20px;
        font-weight: 800;
        color: #FFFFFF;
        letter-spacing: 0.02em;
        margin: 0;
    }
    .lq-sub {
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.08em;
        color: #38BDF8;
        margin-top: 4px;
    }
    .lq-badges {
        display: flex;
        align-items: center;
        gap: 8px;
        flex-wrap: wrap;
    }
    .lq-pill {
        padding: 5px 12px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 800;
        letter-spacing: 0.05em;
    }
    .p-paused { background: rgba(245, 158, 11, 0.16); color: #FBBF24; border: 1px solid rgba(245, 158, 11, 0.45); }
    .p-active { background: rgba(16, 185, 129, 0.18); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.5); }
    .p-conn   { background: rgba(16, 185, 129, 0.15); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.4); }
    .p-disc   { background: rgba(244, 63, 94, 0.16); color: #FB7185; border: 1px solid rgba(244, 63, 94, 0.45); }
    .p-closed { background: rgba(244, 63, 94, 0.16); color: #FB7185; border: 1px solid rgba(244, 63, 94, 0.45); }
    .p-open   { background: rgba(16, 185, 129, 0.16); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.45); }
    .p-idx    { background: #16233E; color: #E2E8F0; border: 1px solid #2B3F6B; }

    /* Trade Toggle Cards */
    .lq-sw-card {
        background: #0D1528;
        border: 1px solid #1C2A4A;
        border-radius: 14px;
        padding: 14px 18px 8px 18px;
        margin-bottom: 14px;
    }
    .lq-sw-title {
        font-size: 13px;
        font-weight: 800;
        letter-spacing: 0.03em;
        color: #FFFFFF;
    }
    .lq-sw-hint {
        font-size: 12px;
        color: #64748B;
        margin-left: 6px;
    }

    /* Top 3 Capital Cards */
    .lq-cap3 {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 12px;
        margin-bottom: 12px;
    }
    .lq-cbox {
        background: #0D1528;
        border: 1px solid #1C2A4A;
        border-radius: 14px;
        padding: 16px 20px;
    }
    .lq-clbl {
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color: #94A3B8;
    }
    .lq-cval {
        font-size: 24px;
        font-weight: 800;
        margin-top: 8px;
    }
    .c-green { color: #10B981; }
    .c-amber { color: #F59E0B; }
    .c-blue  { color: #38BDF8; }

    /* 6 Stats Cards */
    .lq-stats6 {
        display: grid;
        grid-template-columns: repeat(6, minmax(0, 1fr));
        gap: 12px;
        margin-bottom: 18px;
    }
    .lq-sbox {
        background: #0D1528;
        border: 1px solid #1C2A4A;
        border-radius: 14px;
        padding: 14px 16px;
    }
    .lq-slbl {
        font-size: 10.5px;
        font-weight: 700;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color: #94A3B8;
    }
    .lq-sval {
        font-size: 22px;
        font-weight: 800;
        margin-top: 8px;
    }
    .v-blue  { color: #38BDF8; }
    .v-green { color: #10B981; }
    .v-red   { color: #F43F5E; }
    .v-amber { color: #F59E0B; }
    .v-purp  { color: #818CF8; }

    .lq-sec-hdr {
        font-size: 14px;
        font-weight: 800;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        color: #E2E8F0;
        margin: 8px 0 10px 0;
    }

    @media (max-width: 1100px) {
        .lq-stats6 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    }
    @media (max-width: 768px) {
        .lq-cap3 { grid-template-columns: 1fr; }
        .lq-stats6 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# =============================================================================
# 1. AUTHENTICATION & STATE
# =============================================================================
auth_user, dhan_client_id, dhan_access_token = require_login_and_token()

st.session_state.setdefault("lq_paper_on", False)
st.session_state.setdefault("lq_real_on", False)
st.session_state.setdefault("lq_real_confirm", False)


def _on_paper_toggle():
    if st.session_state.get("lq_paper_on"):
        st.session_state["lq_real_on"] = False
        st.session_state["lq_real_confirm"] = False


def _on_real_toggle():
    if st.session_state.get("lq_real_on"):
        st.session_state["lq_paper_on"] = False
    else:
        st.session_state["lq_real_confirm"] = False


def is_nse_market_open() -> bool:
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    if now_ist.weekday() >= 5:
        return False
    mins = now_ist.hour * 60 + now_ist.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)


# =============================================================================
# 2. SIDEBAR OPTIONS (ALL OLD OPTIONS + DATE & STRIKE SEARCH)
# =============================================================================
with st.sidebar:
    st.markdown("### LEO QUANTA")
    st.caption(f"User: **{auth_user}**  \nClient ID: `{dhan_client_id}`")
    st.divider()

    index_choice = st.selectbox("Index", ["NIFTY", "SENSEX"])
    lot_size = 65 if index_choice == "NIFTY" else 20
    strike_step = 50 if index_choice == "NIFTY" else 100
    scan_date = st.date_input("Scan Date", value=datetime.today().date())
    atm_mode = st.selectbox(
        "ATM Mode",
        ["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"],
    )
    manual_atm = st.number_input(
        "Manual ATM Strike",
        value=25800 if index_choice == "NIFTY" else 84500,
        step=strike_step,
    )
    price_min = st.number_input("Min 9:15 Price", value=100, step=10)
    price_max = st.number_input("Max 9:15 Price", value=200, step=10)
    filter_only_range = st.checkbox("Filter Only Price Range", value=True)
    num_otm_itm = st.slider("Strikes Each Side", 1, 10, 5)
    risk_per_trade = st.number_input("Risk Per Trade", value=2500, step=500)
    target_amount = st.number_input("Target Profit", value=10000, step=500)
    max_sweep_depth = st.number_input("Max Sweep Depth", value=15.0, step=1.0)
    min_buffer = st.number_input("Min Buffer Above Pivot", value=5.0, step=0.5)
    auto_hide_weak = st.checkbox("Auto-hide weak entries (<1%)", value=True)
    enable_same_min_cap = st.checkbox("1 Entry Per Minute Cap", value=True)
    enable_expiry_cutoff = st.checkbox("Expiry Day: Block after 3:00 PM", value=True)
    auto_sl_live = st.checkbox("Auto-place SL order on Real Trade", value=True)

    st.divider()
    if st.button("Refresh Data", use_container_width=True):
        cached_intraday_candles.clear()
        st.rerun()
    if st.button("Logout", use_container_width=True):
        st.session_state["auth_user"] = None
        st.session_state["token_verified"] = False
        st.session_state["lq_paper_on"] = False
        st.session_state["lq_real_on"] = False
        st.session_state["lq_real_confirm"] = False
        st.rerun()

# =============================================================================
# 3. TOP HEADER & PAPER / REAL TOGGLE CARDS
# =============================================================================
market_open = is_nse_market_open()
dhan_connected = bool(dhan_client_id and dhan_access_token)

paper_on = bool(st.session_state["lq_paper_on"])
real_on = bool(st.session_state["lq_real_on"])
real_confirm = bool(st.session_state["lq_real_confirm"])

bot_running = paper_on or (real_on and real_confirm)
active_mode = (
    "REAL" if (real_on and real_confirm)
    else ("PAPER" if paper_on else "OFF")
)

st.markdown(
    f"""
    <div class="lq-banner">
        <div>
            <p class="lq-title">LEO QUANTA ⚡</p>
            <div class="lq-sub">LIVE DHANHQ / NSE AUTO-TRADING BOT</div>
        </div>
        <div class="lq-badges">
            <span class="lq-pill {'p-active' if bot_running else 'p-paused'}">{'BOT RUNNING' if bot_running else 'BOT PAUSED'}</span>
            <span class="lq-pill {'p-conn' if dhan_connected else 'p-disc'}">{'DHAN CONNECTED' if dhan_connected else 'DHAN DISCONNECTED'}</span>
            <span class="lq-pill {'p-open' if market_open else 'p-closed'}">{'MARKET OPEN' if market_open else 'MARKET CLOSED'}</span>
            <span class="lq-pill p-idx">{index_choice}</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

t1, t2 = st.columns(2, gap="medium")
with t1:
    st.markdown(
        """
        <div class="lq-sw-card">
            <span class="lq-sw-title">📄 PAPER TRADE</span>
            <span class="lq-sw-hint">— Turning ON auto-turns Real OFF</span>
        """,
        unsafe_allow_html=True,
    )
    st.toggle("ON PAPER TRADE", key="lq_paper_on", on_change=_on_paper_toggle)
    st.markdown("</div>", unsafe_allow_html=True)

with t2:
    st.markdown(
        """
        <div class="lq-sw-card">
            <span class="lq-sw-title">💸 REAL TRADE (DhanHQ NSE)</span>
            <span class="lq-sw-hint">— Turning ON auto-turns Paper OFF</span>
        """,
        unsafe_allow_html=True,
    )
    st.toggle("ON REAL TRADE", key="lq_real_on", on_change=_on_real_toggle)
    st.markdown("</div>", unsafe_allow_html=True)

if real_on and not real_confirm:
    st.warning("Real Trade is ON. Confirm below to enable live DhanHQ order execution.")
    st.checkbox("Confirm live DhanHQ order execution", key="lq_real_confirm")

# =============================================================================
# 4. METRICS & SCANNER FRAGMENT
# =============================================================================
auto_interval = "10s" if market_open else None


@st.fragment(run_every=auto_interval)
def live_panel():
    dhan = get_dhan_client(dhan_client_id, dhan_access_token)
    avail_bal, utilized_amt, sod_limit = fetch_fund_limits(dhan)
    if not sod_limit:
        sod_limit = avail_bal + utilized_amt

    is_live_now = is_nse_market_open()
    df_sum = pd.DataFrame()
    df_trades = pd.DataFrame()

    if scan_date.weekday() < 5:
        date_str = scan_date.strftime("%Y-%m-%d")
        next_day = (scan_date + timedelta(days=1)).strftime("%Y-%m-%d")
        scrip_df = load_dhan_scrip_master()
        opt_df, nearest_expiry, exch_seg = get_option_chain_instruments(scrip_df, index_choice, scan_date)
        is_expiry_day = scan_date == nearest_expiry

        atm_strike = cached_atm_strike(
            dhan_client_id, dhan_access_token, index_choice, atm_mode, date_str, strike_step, int(manual_atm)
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

            strike_summary.append({
                "Strike": label,
                "Type": opt_type,
                "9:15 Price": round(open_915, 2),
                "Entries": len(trades),
                "Target": sum(1 for tr in trades if tr.get("Status") == "TARGET HIT"),
                "SL": sum(1 for tr in trades if "SL HIT" in str(tr.get("Status", ""))),
                "Net P&L": sum(float(tr.get("P&L (₹)", 0.0)) for tr in trades),
            })
            for tr in trades:
                tr.update({"Type": opt_type, "Security ID": sec_id, "Exchange Segment": exch_seg})
                all_trades.append(tr)

        if all_trades:
            df_trades = pd.DataFrame(all_trades).sort_values(by=["Entry Time", "Strike"]).reset_index(drop=True)
            if enable_same_min_cap:
                df_trades = df_trades.groupby("Entry Time", sort=False).head(1).reset_index(drop=True)
            if active_mode in ("PAPER", "REAL"):
                execute_entries_auto(df_trades, active_mode, dhan, date_str, auto_sl_live, is_live_now)

        if strike_summary:
            df_sum = pd.DataFrame(strike_summary).sort_values("Strike").reset_index(drop=True)

    total_entries = len(df_trades)
    target_hits = int((df_trades["Status"] == "TARGET HIT").sum()) if (not df_trades.empty and "Status" in df_trades.columns) else 0
    sl_hits = int(df_trades["Status"].astype(str).str.contains("SL HIT").sum()) if (not df_trades.empty and "Status" in df_trades.columns) else 0
    active_open = int((df_trades["Status"] == "OPEN AT EOD").sum()) if (not df_trades.empty and "Status" in df_trades.columns) else 0
    net_pnl = float(df_trades["P&L (₹)"].sum()) if (not df_trades.empty and "P&L (₹)" in df_trades.columns) else 0.0
    win_rate = (target_hits / (target_hits + sl_hits) * 100.0) if (target_hits + sl_hits) > 0 else 0.0

    pnl_str = f"+₹{net_pnl:,.0f}" if net_pnl > 0 else (f"-₹{abs(net_pnl):,.0f}" if net_pnl < 0 else "₹0")
    pnl_color = "v-green" if net_pnl >= 0 else "v-red"

    st.markdown(
        f"""
        <div class="lq-cap3">
            <div class="lq-cbox">
                <div class="lq-clbl">AVAILABLE CAPITAL (DHAN)</div>
                <div class="lq-cval c-green">₹{avail_bal:,.2f}</div>
            </div>
            <div class="lq-cbox">
                <div class="lq-clbl">MARGIN UTILIZED</div>
                <div class="lq-cval c-amber">₹{utilized_amt:,.2f}</div>
            </div>
            <div class="lq-cbox">
                <div class="lq-clbl">START-OF-DAY LIMIT</div>
                <div class="lq-cval c-blue">₹{sod_limit:,.2f}</div>
            </div>
        </div>
        <div class="lq-stats6">
            <div class="lq-sbox">
                <div class="lq-slbl">TOTAL ENTRIES</div>
                <div class="lq-sval v-blue">{total_entries}</div>
            </div>
            <div class="lq-sbox">
                <div class="lq-slbl">TARGET HITS</div>
                <div class="lq-sval v-green">{target_hits}</div>
            </div>
            <div class="lq-sbox">
                <div class="lq-slbl">STOP LOSS HITS</div>
                <div class="lq-sval v-red">{sl_hits}</div>
            </div>
            <div class="lq-sbox">
                <div class="lq-slbl">ACTIVE / OPEN</div>
                <div class="lq-sval v-amber">{active_open}</div>
            </div>
            <div class="lq-sbox">
                <div class="lq-slbl">NET P&amp;L</div>
                <div class="lq-sval {pnl_color}">{pnl_str}</div>
            </div>
            <div class="lq-sbox">
                <div class="lq-slbl">WIN RATE</div>
                <div class="lq-sval v-purp">{win_rate:.1f}%</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="lq-sec-hdr">🎯 STRIKE SCANNER (REAL NSE DATA)</div>', unsafe_allow_html=True)
    if not df_sum.empty:
        st.dataframe(df_sum, use_container_width=True, hide_index=True)
    else:
        st.info("No strikes to show for the selected date and filter.")

    st.markdown('<div class="lq-sec-hdr">📜 TRADE LOG</div>', unsafe_allow_html=True)
    if not df_trades.empty:
        st.dataframe(df_trades, use_container_width=True, hide_index=True)
    else:
        st.info("No trades generated.")


live_panel()
