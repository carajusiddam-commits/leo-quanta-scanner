from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import inspect
import re
import pandas as pd
import streamlit as st

try:
    from credentials_manager import (
        load_saved_credentials,
        render_credentials_panel,
        apply_proxy_env,
    )
    _HAS_CREDS_MOD = True
except Exception:
    _HAS_CREDS_MOD = False
    load_saved_credentials = None
    render_credentials_panel = None
    apply_proxy_env = None

IST = timezone(timedelta(hours=5, minutes=30))

if _HAS_CREDS_MOD and callable(load_saved_credentials):
    try:
        _boot_creds = load_saved_credentials() or {}
    except Exception:
        _boot_creds = {}
else:
    _boot_creds = {}

if _HAS_CREDS_MOD and callable(apply_proxy_env):
    try:
        apply_proxy_env(_boot_creds.get("proxy_url", ""))
    except Exception:
        pass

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
    page_title="LEO QUANTA — Live DhanHQ / NIFTY Scanner",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.session_state.setdefault("v2_theme", "Day Mode")
st.session_state.setdefault("v2_paper_on", False)
st.session_state.setdefault("v2_real_on", False)


def _call_compat(fn, *args, **kwargs):
    if not callable(fn):
        return None
    sig = inspect.signature(fn)
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()):
        return fn(*args, **kwargs)
    filtered = {k: v for k, v in kwargs.items() if k in sig.parameters}
    return fn(*args, **filtered)


def _safe_theme(theme_name: str) -> None:
    try:
        sig = inspect.signature(inject_v2_theme)
        pos_params = [
            p
            for p in sig.parameters.values()
            if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        ]
        if len(pos_params) >= 1:
            inject_v2_theme(theme_name)
        else:
            inject_v2_theme()
    except Exception:
        try:
            inject_v2_theme()
        except Exception:
            pass


_safe_theme(st.session_state.get("v2_theme", "Day Mode"))


def _on_v2_paper():
    if st.session_state.get("v2_paper_on"):
        st.session_state["v2_real_on"] = False


def _on_v2_real():
    if st.session_state.get("v2_real_on"):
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


def _parse_strike_num(label: str, fallback: float = 0.0) -> float:
    m = re.search(r"(\d+(?:\.\d+)?)(?:CE|PE)$", str(label))
    if m:
        return float(m.group(1))
    return fallback


@st.cache_data(ttl=15, show_spinner=False)
def _cached_dhan_funds(client_id: str, access_token: str):
    cid = (client_id or "").strip()
    tok = (access_token or "").strip()
    if not (cid and tok):
        return 0.0, 0.0, False
    try:
        dhan = get_dhan_client(cid, tok)
        if dhan is None:
            return 0.0, 0.0, False
        avail, utilized, _ = fetch_fund_limits(dhan)
        return float(avail or 0.0), float(utilized or 0.0), True
    except Exception:
        return 0.0, 0.0, False


def safe_dhan_session(client_id: str, access_token: str):
    cid = (client_id or "").strip()
    tok = (access_token or "").strip()
    if not (cid and tok):
        return None, 0.0, 0.0, False
    try:
        dhan = get_dhan_client(cid, tok)
        if dhan is None:
            return None, 0.0, 0.0, False
        avail, utilized, ok = _cached_dhan_funds(cid, tok)
        return dhan, avail, utilized, ok
    except Exception:
        return None, 0.0, 0.0, False


def _clear_scan_caches():
    for fn in (cached_intraday_candles, _cached_dhan_funds):
        try:
            fn.clear()
        except Exception:
            pass


# =============================================================================
# 1. CREDENTIALS & SIDEBAR CONTROLS
# =============================================================================
with st.sidebar:
    st.markdown(
        '<div class="v2-brand">'
        '<div class="v2-brand-title">LEO QUANTA ⚡</div>'
        '<div class="v2-brand-sub">Live DhanHQ / NSE Scanner</div>'
        "</div>",
        unsafe_allow_html=True,
    )
    creds = {}
    if _HAS_CREDS_MOD and callable(render_credentials_panel):
        try:
            creds = (
                _call_compat(
                    render_credentials_panel,
                    expanded_default=not bool(_boot_creds.get("dhan_access_token")),
                )
                or {}
            )
        except Exception:
            creds = {}

    with st.expander("🎨 Dashboard Settings", expanded=True):
        st.session_state["v2_theme"] = st.radio(
            "Theme Mode",
            ["Day Mode", "Night Mode"],
            index=0 if st.session_state.get("v2_theme") == "Day Mode" else 1,
            horizontal=True,
        )

    with st.expander("📐 Leo Quanta Rules", expanded=False):
        risk_per_trade = st.number_input("Risk Per Trade (₹)", value=2500, step=500)
        target_amount = st.number_input("Target Profit (₹)", value=10000, step=500)
        max_sweep_depth = st.number_input("Max Sweep Depth (pts)", value=15.0, step=1.0)
        min_buffer = st.number_input("Min Buffer Above Pivot (pts)", value=5.0, step=0.5)
        auto_hide_weak = st.checkbox("Auto-hide weak entries (<1%)", value=True)
        enable_same_min_cap = st.checkbox("1 Entry Per Minute Cap", value=True)
        enable_expiry_cutoff = st.checkbox("Expiry Day: No entries after 3:00 PM", value=True)

    with st.expander("🛡️ Safety Settings", expanded=False):
        auto_sl_live = st.checkbox("Auto-place SL order on Real Trade", value=True)

if creds.get("dhan_client_id") and creds.get("dhan_access_token"):
    auth_user = creds.get("user_id") or st.session_state.get("auth_user") or "Trader"
    dhan_client_id = str(creds["dhan_client_id"]).strip()
    dhan_access_token = str(creds["dhan_access_token"]).strip()
else:
    auth_user, dhan_client_id, dhan_access_token = require_login_and_token()
    dhan_client_id = (dhan_client_id or "").strip()
    dhan_access_token = (dhan_access_token or "").strip()

if st.session_state.get("dhan_client_id"):
    dhan_client_id = str(st.session_state["dhan_client_id"]).strip()
if st.session_state.get("dhan_access_token"):
    dhan_access_token = str(st.session_state["dhan_access_token"]).strip()

with st.sidebar:
    with st.expander("👤 Account & Session", expanded=True):
        st.success(f"Logged in as **{auth_user}**")
        st.caption(f"Dhan ID: `{dhan_client_id or 'Not Set'}`")
        if creds.get("proxy_url"):
            st.caption("🌐 Static IP Proxy: Active")
        if st.button("🔄 Refresh Live Data", use_container_width=True):
            _clear_scan_caches()
            st.rerun()
        if st.button("Logout", use_container_width=True):
            for k in (
                "auth_user",
                "token_verified",
                "dhan_client_id",
                "dhan_access_token",
                "lq_cred_dhan_access_token",
            ):
                st.session_state.pop(k, None)
            st.rerun()

_safe_theme(st.session_state.get("v2_theme", "Day Mode"))

# =============================================================================
# 2. HEADER & STATUS BAR
# =============================================================================
_, _, _, dhan_connected = safe_dhan_session(dhan_client_id, dhan_access_token)
market_open = is_nse_market_open()
active_mode = (
    "REAL"
    if st.session_state.get("v2_real_on")
    else ("PAPER" if st.session_state.get("v2_paper_on") else "OFF")
)
bot_running = active_mode in ("PAPER", "REAL")
now_ist_str = datetime.now(IST).strftime("%d %b %Y • %H:%M:%S IST")

st.markdown(
    f"""
    <div class="v2-header">
        <div>
            <p class="v2-title">LEO QUANTA ⚡</p>
            <p class="v2-subtitle">LIVE DHANHQ / NSE AUTO-TRADING BOT • {now_ist_str}</p>
        </div>
        <div class="v2-pills">
            <span class="v2-pill {'green' if bot_running else 'orange'}">{'BOT RUNNING (' + active_mode + ')' if bot_running else 'BOT PAUSED'}</span>
            <span class="v2-pill {'green' if dhan_connected else 'red'}">{'DHAN CONNECTED' if dhan_connected else 'DHAN DISCONNECTED'}</span>
            <span class="v2-pill {'green' if market_open else 'red'}">{'MARKET OPEN' if market_open else 'MARKET CLOSED'}</span>
            <span class="v2-pill blue">{st.session_state.get("main_index_choice", "NIFTY")}</span>
        </div>
    </div>
    <div class="v2-philosophy">
        <span class="v2-motto">TRADE LESS • WAIT MORE • PROTECT CAPITAL.</span>
        <span class="v2-quote">"Let the algorithm handle the execution. Let discipline protect your capital."</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# =============================================================================
# 3. MAIN-SCREEN DHANHQ LOGIN & SCANNER CONTROLS
# =============================================================================
with st.expander("🔑 DhanHQ Login & Scanner Controls", expanded=not dhan_connected):
    c_cid, c_tok, c_btn = st.columns([2, 3, 1.2])
    with c_cid:
        main_cid = st.text_input("Dhan Client ID", value=dhan_client_id or "", key="main_dhan_cid")
    with c_tok:
        main_tok = st.text_input(
            "Dhan Access Token",
            value=dhan_access_token or "",
            type="password",
            key="main_dhan_tok",
        )
    with c_btn:
        st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
        if st.button("Connect DhanHQ", use_container_width=True, key="main_dhan_connect"):
            cid_val = main_cid.strip()
            tok_val = main_tok.strip()
            st.session_state["dhan_client_id"] = cid_val
            st.session_state["dhan_access_token"] = tok_val
            st.session_state["token_verified"] = bool(cid_val and tok_val)
            _clear_scan_caches()
            st.rerun()

if main_cid.strip() and main_tok.strip():
    dhan_client_id = main_cid.strip()
    dhan_access_token = main_tok.strip()

s_col1, s_col2, s_col3, s_col4, s_col5 = st.columns([1.2, 1.4, 1.5, 1.3, 1.3])
with s_col1:
    index_choice = st.selectbox("Index", ["NIFTY", "SENSEX"], index=0, key="main_index_choice")
with s_col2:
    default_date = datetime.now(IST).date()
    scan_date = st.date_input("Scan Date", value=default_date, key="main_scan_date")
with s_col3:
    atm_mode = st.selectbox(
        "ATM Selection",
        ["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"],
        index=0,
        key="main_atm_mode",
    )
with s_col4:
    strike_step = 50 if index_choice == "NIFTY" else 100
    manual_atm = st.number_input(
        "Manual ATM Strike",
        value=25800 if index_choice == "NIFTY" else 84500,
        step=strike_step,
        key="main_manual_atm",
    )
with s_col5:
    num_otm_itm = st.slider("Strikes Each Side", 1, 10, 5, key="main_num_otm_itm")

f_col1, f_col2, f_col3, f_col4, f_col5 = st.columns([1.2, 1.2, 1.2, 1.6, 1.2])
with f_col1:
    price_min = st.number_input("Min 9:15 Price (₹)", value=100, step=10, key="main_price_min")
with f_col2:
    price_max = st.number_input("Max 9:15 Price (₹)", value=200, step=10, key="main_price_max")
with f_col3:
    side_filter = st.selectbox("Option Side", ["BOTH", "CE", "PE"], index=0, key="main_side_filter")
with f_col4:
    st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
    filter_only_range = st.checkbox(
        f"Show ONLY ₹{price_min}–₹{price_max}", value=False, key="main_filter_only_range"
    )
with f_col5:
    st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
    if st.button("⚡ Scan Now", use_container_width=True, key="main_scan_now"):
        _clear_scan_caches()
        st.rerun()

lot_size = 65 if index_choice == "NIFTY" else 20

t_col1, t_col2 = st.columns(2)
with t_col1:
    st.toggle("📝 Paper Trade Mode (Safe Simulation)", key="v2_paper_on", on_change=_on_v2_paper)
with t_col2:
    st.toggle("💸 Real Trade Mode (DhanHQ Live Orders)", key="v2_real_on", on_change=_on_v2_real)

if active_mode == "REAL":
    st.warning(
        f"💸 **REAL TRADE MODE ACTIVE** — Live DhanHQ orders will be placed with Max Risk ₹{risk_per_trade:,}/trade "
        f"and Auto-SL = **{'ON' if auto_sl_live else 'OFF'}**."
    )

# =============================================================================
# 4. LIVE SCANNER FRAGMENT
# =============================================================================
auto_interval = "10s" if market_open else None


@st.fragment(run_every=auto_interval)
def live_v2_panel():
    dhan, avail_bal, utilized_amt, cur_conn = safe_dhan_session(dhan_client_id, dhan_access_token)
    df_sum = pd.DataFrame()
    df_trades = pd.DataFrame()

    if not cur_conn:
        st.info(
            "DhanHQ is not connected. Enter your Dhan Client ID and active 24-hour Access Token above."
        )
    elif scan_date.weekday() >= 5:
        st.info(
            f"NSE is CLOSED on **{scan_date.strftime('%d %b %Y, %A')}**. "
            "Select a trading weekday (Mon–Fri) in **Scan Date** to scan NIFTY/SENSEX strikes."
        )
    else:
        try:
            date_str = scan_date.strftime("%Y-%m-%d")
            next_day = (scan_date + timedelta(days=1)).strftime("%Y-%m-%d")
            scrip_df = load_dhan_scrip_master()
            opt_df, nearest_expiry, exch_seg = get_option_chain_instruments(
                scrip_df, index_choice, date_str
            )
            is_expiry_day = scan_date == nearest_expiry
            if is_expiry_day and enable_expiry_cutoff:
                st.warning(
                    f"⚠️ **EXPIRY DAY ({nearest_expiry})** — New entries after **3:00 PM IST** are blocked."
                )
            atm_strike = cached_atm_strike(
                dhan_client_id,
                dhan_access_token,
                index_choice,
                atm_mode,
                date_str,
                strike_step,
                manual_atm,
            )
            strikes = [atm_strike + i * strike_step for i in range(-num_otm_itm, num_otm_itm + 1)]
            opt_types = ["CE", "PE"] if side_filter == "BOTH" else [side_filter]
            tasks = []
            for s in strikes:
                for opt_type in opt_types:
                    m = opt_df[
                        (opt_df["STRIKE"] == float(s)) & (opt_df["SEM_OPTION_TYPE"] == opt_type)
                    ]
                    if not m.empty:
                        sec_id = str(m.iloc[0]["SEM_SMST_SECURITY_ID"])
                        tasks.append(
                            (
                                dhan_client_id,
                                dhan_access_token,
                                sec_id,
                                exch_seg,
                                f"{index_choice}{s}{opt_type}",
                                s,
                                opt_type,
                                date_str,
                                next_day,
                            )
                        )
            fetched_results = []
            with ThreadPoolExecutor(max_workers=2) as ex:
                for fut in as_completed([ex.submit(fetch_single_strike, t) for t in tasks]):
                    res = fut.result()
                    if (
                        res is not None
                        and len(res) >= 5
                        and res[4] is not None
                        and not res[4].empty
                    ):
                        fetched_results.append(res)
            fetched_results.sort(key=lambda x: (_parse_strike_num(x[1], float(x[2])), x[3]))

            all_trades, strike_summary = [], []
            for sec_id, label, s, opt_type, df_intraday in fetched_results:
                open_915 = float(df_intraday.iloc[0]["open"])
                in_range = price_min <= open_915 <= price_max
                if filter_only_range and not in_range:
                    continue
                prev_ohlc = cached_prev_day_ohlc(
                    dhan_client_id, dhan_access_token, sec_id, exch_seg, date_str
                )
                ph, pl, pc = (
                    prev_ohlc
                    if prev_ohlc
                    else (
                        float(df_intraday.iloc[0]["high"]),
                        float(df_intraday.iloc[0]["low"]),
                        open_915,
                    )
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
                    trades = [
                        tr for tr in trades if _extract_hhmm(tr.get("Entry Time", "00:00")) < "15:00"
                    ]
                moneyness = (s - atm_strike) if opt_type == "CE" else (atm_strike - s)
                tag = (
                    "ATM"
                    if s == atm_strike
                    else (
                        f"ITM {abs(s - atm_strike) // strike_step}"
                        if moneyness < 0
                        else f"OTM {abs(s - atm_strike) // strike_step}"
                    )
                )
                strike_summary.append(
                    {
                        "_strike_num": float(s),
                        "Strike": label,
                        "Type": opt_type,
                        "Tag": tag,
                        "9:15 Price (₹)": round(open_915, 2),
                        f"In ₹{price_min}-{price_max}?": "✅ YES" if in_range else "—",
                        "Entries": len(trades),
                        "Target Hit": sum(1 for tr in trades if tr.get("Status") == "TARGET HIT"),
                        "SL Hit": sum(1 for tr in trades if "SL HIT" in str(tr.get("Status"))),
                        "Net P&L (₹)": sum(
                            float(tr.get("P&L (₹)", 0.0) or 0.0) for tr in trades
                        ),
                    }
                )
                for tr in trades:
                    tr.update(
                        {
                            "Type": opt_type,
                            "Tag": tag,
                            "Security ID": sec_id,
                            "Exchange": exch_seg,
                        }
                    )
                    all_trades.append(tr)

            if all_trades:
                df_trades = pd.DataFrame(all_trades).sort_values(by=["Entry Time", "Strike"])
                if enable_same_min_cap:
                    df_trades = df_trades.groupby("Entry Time", sort=False).head(1).reset_index(drop=True)
                if active_mode in ("PAPER", "REAL") and dhan is not None:
                    execute_entries_auto(df_trades, active_mode, dhan, date_str, auto_sl_live)

            if strike_summary:
                df_sum = (
                    pd.DataFrame(strike_summary)
                    .sort_values(by=["_strike_num", "Type"])
                    .drop(columns=["_strike_num"])
                    .reset_index(drop=True)
                )
        except Exception as exc:
            st.error(f"Error while scanning strikes: {exc}")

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
    # 5. KPI CARDS
    # =========================================================================
    total_entries = len(df_trades)
    target_hits = (
        int((df_trades["Status"] == "TARGET HIT").sum())
        if (not df_trades.empty and "Status" in df_trades.columns)
        else 0
    )
    sl_hits = (
        int(df_trades["Status"].astype(str).str.contains("SL HIT").sum())
        if (not df_trades.empty and "Status" in df_trades.columns)
        else 0
    )
    open_trades = (
        int((df_trades["Status"] == "OPEN AT EOD").sum())
        if (not df_trades.empty and "Status" in df_trades.columns)
        else 0
    )
    net_pnl = (
        float(df_trades["P&L (₹)"].sum())
        if (not df_trades.empty and "P&L (₹)" in df_trades.columns)
        else 0.0
    )
    win_rate = (target_hits / (target_hits + sl_hits) * 100.0) if (target_hits + sl_hits) > 0 else 0.0
    pnl_color_cls = "c-green" if net_pnl >= 0 else "c-red"
    pnl_accent = "accent-green" if net_pnl >= 0 else "accent-red"
    pnl_str = (
        f"+₹{net_pnl:,.0f}"
        if net_pnl > 0
        else (f"-₹{abs(net_pnl):,.0f}" if net_pnl < 0 else "₹0")
    )

    st.markdown(
        f"""
        <div class="v2-kpi-grid-3">
            <div class="v2-kpi-card accent-blue">
                <div class="v2-kpi-top"><span class="v2-kpi-label">Available Capital (DhanHQ)</span><span class="v2-kpi-icon">💰</span></div>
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
                <div class="v2-kpi-top"><span class="v2-kpi-label">Total Entries</span><span class="v2-kpi-icon">🎯</span></div>
                <div class="v2-kpi-val c-blue">{total_entries}</div>
            </div>
            <div class="v2-kpi-card accent-green">
                <div class="v2-kpi-top"><span class="v2-kpi-label">Target Hits</span><span class="v2-kpi-icon">✅</span></div>
                <div class="v2-kpi-val c-green">{target_hits}</div>
            </div>
            <div class="v2-kpi-card accent-red">
                <div class="v2-kpi-top"><span class="v2-kpi-label">Stop Loss Hits</span><span class="v2-kpi-icon">🛑</span></div>
                <div class="v2-kpi-val c-red">{sl_hits}</div>
            </div>
            <div class="v2-kpi-card accent-orange">
                <div class="v2-kpi-top"><span class="v2-kpi-label">Active / Open</span><span class="v2-kpi-icon">⏳</span></div>
                <div class="v2-kpi-val c-orange">{open_trades}</div>
            </div>
            <div class="v2-kpi-card {pnl_accent}">
                <div class="v2-kpi-top"><span class="v2-kpi-label">Net P&amp;L</span><span class="v2-kpi-icon">💹</span></div>
                <div class="v2-kpi-val {pnl_color_cls}">{pnl_str}</div>
            </div>
            <div class="v2-kpi-card accent-purple">
                <div class="v2-kpi-top"><span class="v2-kpi-label">Win Rate</span><span class="v2-kpi-icon">📈</span></div>
                <div class="v2-kpi-val c-purple">{win_rate:.1f}%</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # =========================================================================
    # 6. ORDERS & POSITIONS PANEL
    # =========================================================================
    if active_mode == "PAPER":
        st.markdown(
            '<div class="v2-section"><span class="v2-section-title">📝 Paper Orders &amp; Positions</span>'
            '<span class="v2-section-badge">SIMULATED BUY / SELL</span></div>',
            unsafe_allow_html=True,
        )
        if paper_orders:
            st.dataframe(pd.DataFrame(paper_orders), use_container_width=True, hide_index=True)
        else:
            st.info("Paper Trade Mode is ON — waiting for valid NSE scanner Buy/Sell entries.")
    elif active_mode == "REAL":
        st.markdown(
            '<div class="v2-section"><span class="v2-section-title">💸 Real Orders &amp; Positions</span>'
            '<span class="v2-section-badge">LIVE MONEY</span></div>',
            unsafe_allow_html=True,
        )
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
    st.markdown(
        f'<div class="v2-section"><span class="v2-section-title">🎯 {index_choice} Strike Scanner</span>'
        f'<span class="v2-section-badge">{"AUTO 10S LIVE" if market_open else "SNAPSHOT"}</span></div>',
        unsafe_allow_html=True,
    )
    if not df_sum.empty:
        render_v2_strike_table(df_sum, int(price_min), int(price_max))
    else:
        st.info(
            f"No {index_choice} strikes shown yet. Connect DhanHQ above and select a trading day."
        )

    st.markdown(
        '<div class="v2-section"><span class="v2-section-title">📜 Trade Log</span>'
        '<span class="v2-section-badge">LEO QUANTA RULES</span></div>',
        unsafe_allow_html=True,
    )
    if not df_trades.empty:
        render_v2_trade_log(df_trades)
    else:
        st.info("No trades generated.")


live_v2_panel()
