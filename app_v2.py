from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import inspect
import pandas as pd
import streamlit as st

from auth_manager import require_login_and_token
import dhan_client as dc
import strategy as strat

IST = timezone(timedelta(hours=5, minutes=30))

st.set_page_config(
    page_title="LEO QUANTA — Live DhanHQ / NSE Auto-Trading Bot",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.session_state.setdefault("lq_paper_on", False)
st.session_state.setdefault("lq_real_on", False)
st.session_state.setdefault("lq_real_confirm", False)
st.session_state.setdefault("paper_orders", [])
st.session_state.setdefault("real_orders", [])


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
    now_ist = datetime.now(IST)
    if now_ist.weekday() >= 5:
        return False
    mins = now_ist.hour * 60 + now_ist.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)


st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    div[data-testid="stToolbar"] { display: none !important; }
    div[data-testid="stDecoration"] { display: none !important; }
    div[data-testid="stStatusWidget"] { display: none !important; }
    div[data-testid="stBottom"] { display: none !important; }
    #MainMenu, footer { visibility: hidden; }

    html, body, .stApp {
        background: radial-gradient(circle at 15% 0%, #0B162E 0%, #050913 55%, #04070F 100%) !important;
        color: #F8FAFC !important;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    }
    .block-container {
        max-width: 1460px;
        padding-top: 1.05rem !important;
        padding-bottom: 2.1rem !important;
    }

    /* Sidebar */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #091124 0%, #060C19 100%) !important;
        border-right: 1px solid #172440 !important;
    }
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] .stMarkdown p,
    section[data-testid="stSidebar"] .stCaption {
        color: #CBD5E1 !important;
    }
    section[data-testid="stSidebar"] .stButton > button {
        background: #101C36 !important;
        color: #F8FAFC !important;
        border: 1px solid #22355E !important;
        border-radius: 9px !important;
        font-weight: 600 !important;
        transition: all 0.15s ease;
    }
    section[data-testid="stSidebar"] .stButton > button:hover {
        background: #172A52 !important;
        border-color: #38BDF8 !important;
    }

    /* Top Banner */
    .lq-banner {
        background: linear-gradient(180deg, #0E182F 0%, #0A1224 100%);
        border: 1px solid #1E2E52;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05), 0 10px 28px rgba(0, 0, 0, 0.35);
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
        letter-spacing: 0.01em;
        margin: 0;
        line-height: 1.2;
    }
    .lq-sub {
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.09em;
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
        letter-spacing: 0.06em;
        line-height: 1.2;
    }
    .p-paused { background: rgba(245, 158, 11, 0.14); color: #FBBF24; border: 1px solid rgba(245, 158, 11, 0.42); }
    .p-active { background: rgba(16, 185, 129, 0.16); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.45); }
    .p-conn   { background: rgba(16, 185, 129, 0.14); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.38); }
    .p-disc   { background: rgba(244, 63, 94, 0.15); color: #FB7185; border: 1px solid rgba(244, 63, 94, 0.42); }
    .p-closed { background: rgba(244, 63, 94, 0.15); color: #FB7185; border: 1px solid rgba(244, 63, 94, 0.42); }
    .p-open   { background: rgba(16, 185, 129, 0.15); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.42); }
    .p-idx    { background: #142240; color: #E2E8F0; border: 1px solid #2A3F6B; }

    /* Trade Toggle Cards */
    .lq-sw-card {
        background: linear-gradient(180deg, #0D162B 0%, #091020 100%);
        border: 1px solid #1C2B4D;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04), 0 6px 18px rgba(0, 0, 0, 0.25);
        border-radius: 14px;
        padding: 14px 18px 10px 18px;
        margin-bottom: 14px;
        transition: border-color 0.15s ease;
    }
    .lq-sw-card:hover {
        border-color: #2B4275;
    }
    .lq-sw-title {
        font-size: 13px;
        font-weight: 800;
        letter-spacing: 0.03em;
        color: #F8FAFC;
    }
    .lq-sw-hint {
        font-size: 12px;
        color: #7C8CA8;
        margin-left: 6px;
    }

    /* Metric Grids */
    .lq-cap3 {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 12px;
        margin-bottom: 12px;
    }
    .lq-stats6 {
        display: grid;
        grid-template-columns: repeat(6, minmax(0, 1fr));
        gap: 12px;
        margin-bottom: 18px;
    }
    .lq-box {
        background: linear-gradient(180deg, #0D162B 0%, #091020 100%);
        border: 1px solid #1C2B4D;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04), 0 6px 18px rgba(0, 0, 0, 0.25);
        border-radius: 14px;
        padding: 15px 18px;
        font-variant-numeric: tabular-nums;
        transition: transform 0.15s ease, border-color 0.15s ease;
    }
    .lq-box:hover {
        border-color: #2C457A;
        transform: translateY(-1px);
    }
    .lq-lbl {
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.07em;
        text-transform: uppercase;
        color: #8B9BB7;
    }
    .lq-val {
        font-size: 23px;
        font-weight: 800;
        margin-top: 8px;
        line-height: 1.15;
    }
    .c-green { color: #10B981; }
    .c-amber { color: #F59E0B; }
    .c-blue  { color: #38BDF8; }
    .v-blue  { color: #38BDF8; }
    .v-green { color: #10B981; }
    .v-red   { color: #F43F5E; }
    .v-amber { color: #F59E0B; }
    .v-purp  { color: #818CF8; }

    /* Section Headers & Empty Boxes */
    .lq-sec-hdr {
        font-size: 13.5px;
        font-weight: 800;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color: #E2E8F0;
        margin: 10px 0 10px 0;
    }
    div[data-testid="stAlert"] {
        background-color: #0C1529 !important;
        border: 1px solid #1D2D4F !important;
        color: #CBD5E1 !important;
        border-radius: 12px !important;
    }

    @media (max-width: 1100px) {
        .lq-stats6 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    }
    @media (max-width: 768px) {
        .lq-cap3, .lq-stats6 { grid-template-columns: 1fr; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _call_compat(fn, *args, **kwargs):
    if not callable(fn):
        return None
    sig = inspect.signature(fn)
    accepts_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
    if accepts_var_kw:
        return fn(*args, **kwargs)
    filtered_kwargs = {k: v for k, v in kwargs.items() if k in sig.parameters}
    return fn(*args, **filtered_kwargs)


def get_dhan_safe(client_id: str, access_token: str):
    if not (client_id and access_token):
        return None
    fn = getattr(dc, "get_dhan_client", None)
    if not callable(fn):
        return None
    try:
        return _call_compat(fn, client_id, access_token)
    except Exception:
        return None


def read_funds_safe(dhan) -> tuple[float, float, float, bool]:
    if dhan is None:
        return 0.0, 0.0, 0.0, False
    fn = getattr(dc, "fetch_fund_limits", None)
    if not callable(fn):
        return 0.0, 0.0, 0.0, True
    try:
        res = _call_compat(fn, dhan)
        if isinstance(res, (tuple, list)):
            avail = float(res[0] or 0.0) if len(res) > 0 else 0.0
            used = float(res[1] or 0.0) if len(res) > 1 else 0.0
            sod = float(res[2] or 0.0) if len(res) > 2 else (avail + used)
            return avail, used, sod or (avail + used), True
        if isinstance(res, dict):
            avail = float(res.get("availabelBalance", res.get("available_balance", 0.0)) or 0.0)
            used = float(res.get("utilizedAmount", res.get("utilized_amount", 0.0)) or 0.0)
            sod = float(res.get("sodLimit", avail + used) or (avail + used))
            return avail, used, sod, True
        return 0.0, 0.0, 0.0, True
    except Exception:
        return 0.0, 0.0, 0.0, False


# =============================================================================
# 1. AUTHENTICATION & SESSION CREDENTIALS
# =============================================================================
auth_user, dhan_client_id, dhan_access_token = require_login_and_token()
dhan_client_id = (dhan_client_id or "").strip()
dhan_access_token = (dhan_access_token or "").strip()

# =============================================================================
# 2. SIDEBAR OPTIONS
# =============================================================================
with st.sidebar:
    st.markdown("### LEO QUANTA")
    st.caption(f"User: **{auth_user}**  \nClient ID: `{dhan_client_id or 'Not Set'}`")

    with st.expander("Dhan Connection", expanded=not bool(dhan_client_id and dhan_access_token)):
        cid_in = st.text_input("Dhan Client ID", value=dhan_client_id, key="lq_cid_in")
        tok_in = st.text_input("Dhan Access Token", value=dhan_access_token, type="password", key="lq_tok_in")
        if st.button("Connect DhanHQ", use_container_width=True):
            st.session_state["dhan_client_id"] = cid_in.strip()
            st.session_state["dhan_access_token"] = tok_in.strip()
            st.session_state["token_verified"] = bool(cid_in.strip() and tok_in.strip())
            dhan_client_id = cid_in.strip()
            dhan_access_token = tok_in.strip()
            clear_fn = getattr(getattr(dc, "cached_intraday_candles", None), "clear", None)
            if callable(clear_fn):
                clear_fn()
            st.rerun()

    st.divider()
    index_choice = st.selectbox("Index", ["NIFTY", "SENSEX"])
    lot_size = 65 if index_choice == "NIFTY" else 20
    strike_step = 50 if index_choice == "NIFTY" else 100
    scan_date = st.date_input("Scan Date", value=datetime.now(IST).date())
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
    filter_only_range = st.checkbox("Filter Only Price Range", value=False)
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
        clear_fn = getattr(getattr(dc, "cached_intraday_candles", None), "clear", None)
        if callable(clear_fn):
            clear_fn()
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
dhan = get_dhan_safe(dhan_client_id, dhan_access_token)
avail_bal, utilized_amt, sod_limit, dhan_connected = read_funds_safe(dhan)
market_open = is_nse_market_open()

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
    cur_avail, cur_used, cur_sod, cur_conn = read_funds_safe(dhan)
    is_live_now = is_nse_market_open()

    df_sum = pd.DataFrame()
    df_trades = pd.DataFrame()
    fetched_count = 0

    if cur_conn and scan_date.weekday() < 5:
        date_str = scan_date.strftime("%Y-%m-%d")
        next_day = (scan_date + timedelta(days=1)).strftime("%Y-%m-%d")

        scrip_fn = getattr(dc, "load_dhan_scrip_master", None)
        opt_fn = getattr(dc, "get_option_chain_instruments", None)
        atm_fn = getattr(dc, "cached_atm_strike", None)
        strike_fn = getattr(dc, "fetch_single_strike", None)
        prev_fn = getattr(dc, "cached_prev_day_ohlc", None)
        init_fn = getattr(strat, "init_strike_state", None)
        proc_fn = getattr(strat, "process_strike_incremental", None)
        exec_fn = getattr(dc, "execute_entries_auto", None)

        if callable(scrip_fn) and callable(opt_fn) and callable(strike_fn):
            scrip_df = _call_compat(scrip_fn)
            opt_df, nearest_expiry, exch_seg = _call_compat(opt_fn, scrip_df, index_choice, scan_date)
            is_expiry_day = scan_date == nearest_expiry

            atm_strike = int(manual_atm)
            if callable(atm_fn):
                atm_val = _call_compat(
                    atm_fn,
                    dhan_client_id,
                    dhan_access_token,
                    index_choice,
                    atm_mode,
                    date_str,
                    strike_step,
                    int(manual_atm),
                )
                if atm_val:
                    atm_strike = int(atm_val)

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
                for fut in as_completed([ex.submit(_call_compat, strike_fn, t) for t in tasks]):
                    res = fut.result()
                    if res is not None and len(res) >= 5 and res[4] is not None and not res[4].empty:
                        fetched_results.append(res)

            fetched_count = len(fetched_results)
            fetched_results.sort(key=lambda x: x[1])

            all_trades, strike_summary = [], []
            for sec_id, label, s, opt_type, df_intraday in fetched_results:
                open_915 = float(df_intraday.iloc[0]["open"])
                in_range = price_min <= open_915 <= price_max
                if filter_only_range and not in_range:
                    continue

                prev_ohlc = _call_compat(prev_fn, dhan_client_id, dhan_access_token, sec_id, exch_seg, date_str) if callable(prev_fn) else None
                ph, pl, pc = prev_ohlc if prev_ohlc else (
                    float(df_intraday.iloc[0]["high"]),
                    float(df_intraday.iloc[0]["low"]),
                    open_915,
                )
                fresh_state = _call_compat(init_fn, ph, pl, pc) if callable(init_fn) else {}

                trades = []
                if callable(proc_fn):
                    out = _call_compat(
                        proc_fn,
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
                    if isinstance(out, tuple):
                        trades = out[0] or []
                    elif isinstance(out, list):
                        trades = out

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
                if active_mode in ("PAPER", "REAL") and callable(exec_fn):
                    _call_compat(exec_fn, df_trades, active_mode, dhan, date_str, auto_sl_live, is_live_now)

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
            <div class="lq-box">
                <div class="lq-lbl">AVAILABLE CAPITAL (DHAN)</div>
                <div class="lq-val c-green">₹{cur_avail:,.2f}</div>
            </div>
            <div class="lq-box">
                <div class="lq-lbl">MARGIN UTILIZED</div>
                <div class="lq-val c-amber">₹{cur_used:,.2f}</div>
            </div>
            <div class="lq-box">
                <div class="lq-lbl">START-OF-DAY LIMIT</div>
                <div class="lq-val c-blue">₹{cur_sod:,.2f}</div>
            </div>
        </div>
        <div class="lq-stats6">
            <div class="lq-box">
                <div class="lq-lbl">TOTAL ENTRIES</div>
                <div class="lq-val v-blue">{total_entries}</div>
            </div>
            <div class="lq-box">
                <div class="lq-lbl">TARGET HITS</div>
                <div class="lq-val v-green">{target_hits}</div>
            </div>
            <div class="lq-box">
                <div class="lq-lbl">STOP LOSS HITS</div>
                <div class="lq-val v-red">{sl_hits}</div>
            </div>
            <div class="lq-box">
                <div class="lq-lbl">ACTIVE / OPEN</div>
                <div class="lq-val v-amber">{active_open}</div>
            </div>
            <div class="lq-box">
                <div class="lq-lbl">NET P&amp;L</div>
                <div class="lq-val {pnl_color}">{pnl_str}</div>
            </div>
            <div class="lq-box">
                <div class="lq-lbl">WIN RATE</div>
                <div class="lq-val v-purp">{win_rate:.1f}%</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="lq-sec-hdr">🎯 STRIKE SCANNER (REAL NSE DATA)</div>', unsafe_allow_html=True)
    if not df_sum.empty:
        st.dataframe(df_sum, use_container_width=True, hide_index=True)
    elif cur_conn and scan_date.weekday() < 5 and fetched_count > 0 and filter_only_range:
        st.info("No strikes matched the selected date and filter.")
    else:
        st.info("No strikes to show for the selected date and filter.")

    st.markdown('<div class="lq-sec-hdr">📜 TRADE LOG</div>', unsafe_allow_html=True)
    if not df_trades.empty:
        st.dataframe(df_trades, use_container_width=True, hide_index=True)
    else:
        st.info("No trades generated.")


live_panel()
