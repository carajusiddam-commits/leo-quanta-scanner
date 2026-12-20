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

    .stApp {
        background-color: #0B1120 !important;
        color: #F8FAFC !important;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    }
    .block-container {
        max-width: 1380px;
        padding-top: 1.2rem !important;
        padding-bottom: 2rem !important;
    }

    section[data-testid="stSidebar"] {
        background-color: #0F172A !important;
        border-right: 1px solid #1E293B !important;
    }
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] .stMarkdown p {
        color: #E2E8F0 !important;
    }

    .lq-header {
        background-color: #111827;
        border: 1px solid #1E293B;
        border-radius: 12px;
        padding: 16px 20px;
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
        margin: 0;
    }
    .lq-sub {
        font-size: 12px;
        color: #94A3B8;
        margin-top: 2px;
    }
    .lq-badges {
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
    }
    .lq-badge {
        padding: 5px 11px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 700;
    }
    .b-green {
        background-color: rgba(16, 185, 129, 0.16);
        color: #34D399;
        border: 1px solid rgba(16, 185, 129, 0.35);
    }
    .b-red {
        background-color: rgba(244, 63, 94, 0.16);
        color: #FB7185;
        border: 1px solid rgba(244, 63, 94, 0.35);
    }
    .b-slate {
        background-color: #1E293B;
        color: #E2E8F0;
        border: 1px solid #334155;
    }

    .lq-kpi-grid {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 12px;
        margin-bottom: 16px;
    }
    .lq-kpi {
        background-color: #111827;
        border: 1px solid #1E293B;
        border-radius: 12px;
        padding: 15px 18px;
    }
    .lq-kpi-lbl {
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #94A3B8;
    }
    .lq-kpi-val {
        font-size: 22px;
        font-weight: 800;
        color: #FFFFFF;
        margin-top: 6px;
    }
    .c-pos { color: #34D399 !important; }
    .c-neg { color: #FB7185 !important; }

    .lq-section {
        background-color: #111827;
        border: 1px solid #1E293B;
        border-radius: 12px;
        padding: 16px 18px;
        margin-bottom: 14px;
    }
    .lq-sec-title {
        font-size: 14px;
        font-weight: 700;
        color: #FFFFFF;
        margin: 0 0 10px 0;
    }

    @media (max-width: 900px) {
        .lq-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# =============================================================================
# 1. AUTHENTICATION & STATE
# =============================================================================
auth_user, dhan_client_id, dhan_access_token = require_login_and_token()

st.session_state.setdefault("v2_mode", "OFF")
st.session_state.setdefault("v2_real_confirmed", False)


def _on_mode_change():
    if st.session_state["v2_mode"] != "REAL":
        st.session_state["v2_real_confirmed"] = False


def is_nse_market_open() -> bool:
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    if now_ist.weekday() >= 5:
        return False
    mins = now_ist.hour * 60 + now_ist.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)


# =============================================================================
# 2. SIDEBAR CONTROLS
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

    with st.expander("Strike Filter", expanded=False):
        price_min = st.number_input("Min 9:15 Price (₹)", value=100, step=10)
        price_max = st.number_input("Max 9:15 Price (₹)", value=200, step=10)
        filter_only_range = st.checkbox("Show only range", value=True)
        num_otm_itm = st.slider("Strikes Each Side", 1, 10, 5)

    with st.expander("Trade Rules", expanded=False):
        risk_per_trade = st.number_input("Risk Per Trade (₹)", value=2500, step=500)
        target_amount = st.number_input("Target Profit (₹)", value=10000, step=500)
        max_sweep_depth = st.number_input("Max Sweep Depth (pts)", value=15.0, step=1.0)
        min_buffer = st.number_input("Min Buffer Above Pivot (pts)", value=5.0, step=0.5)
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
        st.session_state["v2_real_confirmed"] = False
        st.rerun()

# =============================================================================
# 3. HEADER & MODE BAR
# =============================================================================
market_open = is_nse_market_open()
selected_mode = st.session_state["v2_mode"]
real_confirmed = bool(st.session_state["v2_real_confirmed"])
active_mode = (
    "REAL" if (selected_mode == "REAL" and real_confirmed)
    else ("PAPER" if selected_mode == "PAPER" else "OFF")
)

st.markdown(
    f"""
    <div class="lq-header">
        <div>
            <p class="lq-title">LEO QUANTA</p>
            <div class="lq-sub">{index_choice} Options · {scan_date.strftime("%d %b %Y")}</div>
        </div>
        <div class="lq-badges">
            <span class="lq-badge b-slate">MODE: {active_mode}</span>
            <span class="lq-badge {'b-green' if market_open else 'b-red'}">{'MARKET OPEN' if market_open else 'MARKET CLOSED'}</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

m_col1, m_col2 = st.columns([2, 2])
with m_col1:
    st.radio(
        "Mode",
        ["OFF", "PAPER", "REAL"],
        key="v2_mode",
        on_change=_on_mode_change,
        horizontal=True,
        label_visibility="collapsed",
    )
with m_col2:
    if selected_mode == "REAL":
        st.checkbox("Confirm live DhanHQ order execution", key="v2_real_confirmed")

# =============================================================================
# 4. LIVE SCANNER & DATA TABLES (NO SPOT CARD, NO SESSION P&L, NO BOT STATUS)
# =============================================================================
auto_interval = "10s" if market_open else None


@st.fragment(run_every=auto_interval)
def live_v2_panel():
    dhan = get_dhan_client(dhan_client_id, dhan_access_token)
    avail_bal, utilized_amt, _ = fetch_fund_limits(dhan)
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

            moneyness = (s - atm_strike) if opt_type == "CE" else (atm_strike - s)
            tag = "ATM" if s == atm_strike else (
                f"ITM {abs(s - atm_strike) // strike_step}" if moneyness < 0
                else f"OTM {abs(s - atm_strike) // strike_step}"
            )
            strike_summary.append({
                "Strike": label,
                "Type": opt_type,
                "Tag": tag,
                "9:15 Price": round(open_915, 2),
                "Entries": len(trades),
                "Target": sum(1 for tr in trades if tr.get("Status") == "TARGET HIT"),
                "SL": sum(1 for tr in trades if "SL HIT" in str(tr.get("Status", ""))),
                "Net P&L": sum(float(tr.get("P&L (₹)", 0.0)) for tr in trades),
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

    total_entries = len(df_trades)
    target_hits = int((df_trades["Status"] == "TARGET HIT").sum()) if not df_trades.empty else 0
    sl_hits = int(df_trades["Status"].astype(str).str.contains("SL HIT").sum()) if not df_trades.empty else 0
    net_pnl = float(df_trades["P&L (₹)"].sum()) if not df_trades.empty else 0.0
    win_rate = (target_hits / (target_hits + sl_hits) * 100.0) if (target_hits + sl_hits) > 0 else 0.0
    pnl_cls = "c-pos" if net_pnl >= 0 else "c-neg"
    pnl_str = f"+₹{net_pnl:,.0f}" if net_pnl > 0 else (f"-₹{abs(net_pnl):,.0f}" if net_pnl < 0 else "₹0")

    st.markdown(
        f"""
        <div class="lq-kpi-grid">
            <div class="lq-kpi">
                <div class="lq-kpi-lbl">Available Capital</div>
                <div class="lq-kpi-val">₹{avail_bal:,.2f}</div>
            </div>
            <div class="lq-kpi">
                <div class="lq-kpi-lbl">Margin Utilized</div>
                <div class="lq-kpi-val">₹{utilized_amt:,.2f}</div>
            </div>
            <div class="lq-kpi">
                <div class="lq-kpi-lbl">Net P&amp;L ({total_entries} trades)</div>
                <div class="lq-kpi-val {pnl_cls}">{pnl_str}</div>
            </div>
            <div class="lq-kpi">
                <div class="lq-kpi-lbl">Win Rate</div>
                <div class="lq-kpi-val">{win_rate:.1f}%</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_scan, tab_trades, tab_orders = st.tabs(["Strike Scanner", "Trade Log", "Orders"])

    with tab_scan:
        st.markdown('<div class="lq-section"><div class="lq-sec-title">Strike Scanner</div>', unsafe_allow_html=True)
        if not df_sum.empty:
            st.dataframe(df_sum, use_container_width=True, hide_index=True)
        else:
            st.info("No strikes to show for the selected date and filter.")
        st.markdown("</div>", unsafe_allow_html=True)

    with tab_trades:
        st.markdown('<div class="lq-section"><div class="lq-sec-title">Trade Log</div>', unsafe_allow_html=True)
        if not df_trades.empty:
            st.dataframe(df_trades, use_container_width=True, hide_index=True)
        else:
            st.info("No trades generated.")
        st.markdown("</div>", unsafe_allow_html=True)

    with tab_orders:
        st.markdown('<div class="lq-section"><div class="lq-sec-title">Orders</div>', unsafe_allow_html=True)
        if active_mode == "PAPER":
            paper_orders = st.session_state.get("paper_orders", [])
            if paper_orders:
                st.dataframe(pd.DataFrame(paper_orders), use_container_width=True, hide_index=True)
            else:
                st.info("No paper orders recorded.")
        elif active_mode == "REAL":
            live_orders = []
            try:
                ob = dhan.get_order_list()
                if isinstance(ob, dict) and ob.get("status") == "success" and ob.get("data"):
                    live_orders = ob["data"]
            except Exception:
                pass
            if live_orders:
                st.dataframe(pd.DataFrame(live_orders), use_container_width=True, hide_index=True)
            else:
                st.info("No live orders found in DhanHQ.")
        else:
            st.info("Mode is OFF.")
        st.markdown("</div>", unsafe_allow_html=True)


live_v2_panel()
