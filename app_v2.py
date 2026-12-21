from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
import re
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
    page_title="Leo Quanta | Trading Terminal",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)


# =============================================================================
# THEME: white, neutral, one blue accent
# =============================================================================
def apply_theme() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
        :root {
            --bg:#ffffff; --soft:#f8fafc; --border:#e5e7eb; --text:#111827;
            --muted:#6b7280; --primary:#2563eb; --green:#15803d; --red:#b91c1c;
        }
        html, body, .stApp, [class*="css"] { font-family:'Inter',-apple-system,'Segoe UI',sans-serif; }
        .stApp { background:var(--bg); color:var(--text); }
        .block-container { padding-top:1.5rem; max-width:1280px; }
        footer { visibility:hidden; }

        /* Sidebar */
        section[data-testid="stSidebar"] { background:var(--soft); border-right:1px solid var(--border); }
        section[data-testid="stSidebar"] .stButton > button {
            background:#fff; border:1px solid var(--border); color:var(--text);
            border-radius:8px; font-weight:600; font-size:13px; box-shadow:0 1px 2px rgba(16,24,40,.04);
        }
        section[data-testid="stSidebar"] .stButton > button:hover { border-color:var(--primary); color:var(--primary); }
        .sb-brand { display:flex; align-items:center; gap:10px; padding:2px 0 16px 0; }
        .sb-logo { width:34px; height:34px; border-radius:9px; background:var(--primary); color:#fff;
                   display:flex; align-items:center; justify-content:center; font-weight:800; font-size:15px; }
        .sb-title { font-size:15px; font-weight:800; line-height:1.1; }
        .sb-sub { font-size:10.5px; color:var(--muted); letter-spacing:.07em; font-weight:600; }
        .sb-label { font-size:11px; font-weight:600; color:var(--muted); letter-spacing:.07em;
                    text-transform:uppercase; margin:18px 0 6px 0; }
        .sb-user { margin-top:18px; padding:10px 12px; background:#fff; border:1px solid var(--border);
                   border-radius:10px; font-size:13px; font-weight:700; }
        .sb-user span { display:block; font-size:11px; color:var(--muted); font-weight:500; margin-top:1px; }

        /* Top bar */
        .hdr { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;
               padding-bottom:14px; border-bottom:1px solid var(--border); margin-bottom:18px; }
        .hdr-title { font-size:24px; font-weight:700; margin:0; letter-spacing:-.01em; }
        .hdr-sub { font-size:12px; color:var(--muted); margin:2px 0 0 0; }
        .pill { display:inline-block; padding:4px 11px; border-radius:999px; font-size:11px; font-weight:600;
                border:1px solid var(--border); background:var(--soft); color:var(--text); margin-left:6px; }
        .pill.green { background:#f0fdf4; color:#166534; border-color:#bbf7d0; }
        .pill.red   { background:#fef2f2; color:#991b1b; border-color:#fecaca; }
        .pill.amber { background:#fffbeb; color:#92400e; border-color:#fde68a; }
        .pill.blue  { background:#eff6ff; color:#1e40af; border-color:#bfdbfe; }

        /* Section titles */
        .sec { font-size:15px; font-weight:600; margin:24px 0 10px 0; display:flex;
               justify-content:space-between; align-items:baseline; }
        .sec small, .card-title small { font-size:11px; font-weight:500; color:var(--muted); }
        .card-title { font-size:15px; font-weight:600; display:flex; justify-content:space-between;
                      align-items:baseline; margin-bottom:10px; }

        /* KPI cards (equal height, 16px grid) */
        .kpi-grid { display:grid; gap:16px; margin-bottom:16px; }
        .kpi-grid.c3 { grid-template-columns:repeat(3,minmax(0,1fr)); }
        .kpi-grid.c6 { grid-template-columns:repeat(6,minmax(0,1fr)); }
        .kpi { background:#fff; border:1px solid var(--border); border-radius:12px; padding:14px 16px;
               min-height:84px; box-shadow:0 1px 2px rgba(16,24,40,.04); }
        .kpi-label { font-size:11px; font-weight:600; color:var(--muted); text-transform:uppercase; letter-spacing:.05em; }
        .kpi-val { font-size:21px; font-weight:700; margin-top:6px; font-variant-numeric:tabular-nums; }
        .pos { color:var(--green); } .neg { color:var(--red); }

        /* Cards */
        .card { background:#fff; border:1px solid var(--border); border-radius:12px; padding:16px 18px;
                box-shadow:0 1px 2px rgba(16,24,40,.04); }
        .row { display:flex; justify-content:space-between; align-items:center; padding:8px 0; font-size:13.5px; }
        .row + .row { border-top:1px solid #f1f5f9; }
        .row .k { color:var(--muted); }
        .row .v { font-weight:600; font-variant-numeric:tabular-nums; }
        .divider { height:1px; background:var(--border); margin:12px 0; }
        .note { font-size:12.5px; color:var(--muted); padding:6px 0; }

        /* Bordered streamlit containers look like cards */
        div[data-testid="stVerticalBlockBorderWrapper"] { border-radius:12px; border-color:var(--border);
                                                           box-shadow:0 1px 2px rgba(16,24,40,.04); }
        div[data-testid="stMetric"] label p { font-size:11px !important; color:var(--muted); text-transform:uppercase; letter-spacing:.05em; }
        div[data-testid="stMetricValue"] { font-size:20px; font-weight:700; }
        button[data-baseweb="tab"] { font-weight:600; font-size:13px; }

        @media (max-width:1100px) { .kpi-grid.c6 { grid-template-columns:repeat(3,minmax(0,1fr)); } }
        @media (max-width:768px)  { .kpi-grid.c3 { grid-template-columns:1fr; }
                                    .kpi-grid.c6 { grid-template-columns:repeat(2,minmax(0,1fr)); } }
        </style>
        """,
        unsafe_allow_html=True,
    )


apply_theme()

# =============================================================================
# 1. LOGIN
# =============================================================================
active_user = require_user_id_password_login()

# =============================================================================
# 2. DHAN CONNECTION
# =============================================================================
dhan_session = get_user_dhan_session(active_user)
apply_proxy_env(dhan_session["proxy_url"])

force_conn_page = bool(st.session_state.get("lq_force_dhan_page", True))
if force_conn_page or not dhan_session["verified"]:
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
    st.success("Dhan account connected successfully.")


def is_nse_market_open() -> bool:
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    if now_ist.weekday() >= 5:
        return False
    mins = now_ist.hour * 60 + now_ist.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)


def _extract_strike_num(label: str, fallback: float = 0.0) -> float:
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:CE|PE)?$", str(label).strip())
    return float(m.group(1)) if m else fallback


def _fetch_index_spot_card(dhan_id: str, dhan_tok: str, index_name: str, date_str: str) -> dict:
    info = {"ltp": None, "chg": None, "pct": None, "high": None, "low": None, "df": pd.DataFrame()}
    sec_id = "13" if index_name == "NIFTY" else "51"
    try:
        next_day = (datetime.strptime(date_str, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
        df_spot = cached_intraday_candles(dhan_id, dhan_tok, sec_id, "IDX_I", date_str, next_day)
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


def style_table(df: pd.DataFrame):
    """Display-only styling: green/red P&L columns and thousands separators."""
    try:
        pnl_cols = [c for c in df.columns if "P&L" in str(c)]
        if not pnl_cols:
            return df

        def colour(v):
            if isinstance(v, (int, float)):
                if v > 0:
                    return "color:#15803d;font-weight:600"
                if v < 0:
                    return "color:#b91c1c;font-weight:600"
            return ""

        sty = df.style
        apply_fn = getattr(sty, "map", None) or sty.applymap
        sty = apply_fn(colour, subset=pnl_cols)
        return sty.format("{:,.2f}", subset=pnl_cols, na_rep="—")
    except Exception:
        return df


# =============================================================================
# 3. SETTINGS DEFAULTS (persist across pages)
# =============================================================================
DEFAULTS = {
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
    "lq_mode": "OFF",
}
for _k, _v in DEFAULTS.items():
    st.session_state.setdefault(_k, _v)

# =============================================================================
# 4. SIDEBAR
# =============================================================================
with st.sidebar:
    st.markdown(
        """
        <div class="sb-brand">
            <div class="sb-logo">LQ</div>
            <div><div class="sb-title">Leo Quanta</div><div class="sb-sub">TRADING TERMINAL</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    nav = st.radio("Menu", ["Dashboard", "Orders & Logs", "Settings", "Account"], label_visibility="collapsed")

    st.markdown('<div class="sb-label">Market</div>', unsafe_allow_html=True)
    index_choice = st.selectbox("Index", ["NIFTY", "SENSEX"], key="v3_index_choice")
    scan_date = st.date_input("Scan date", value=datetime.today().date(), key="v3_scan_date")
    lot_size = 65 if index_choice == "NIFTY" else 20
    strike_step = 50 if index_choice == "NIFTY" else 100

    st.markdown('<div class="sb-label">Actions</div>', unsafe_allow_html=True)
    if st.button("Refresh data", use_container_width=True):
        cached_intraday_candles.clear()
        st.rerun()
    if st.button("Update Dhan token", use_container_width=True):
        st.session_state["lq_force_dhan_page"] = True
        st.rerun()
    if st.button("Logout", use_container_width=True):
        clear_all_session_and_disk_credentials()
        st.rerun()

    st.markdown(
        f'<div class="sb-user">{active_user.upper()}<span>Leo Quanta · Active</span></div>',
        unsafe_allow_html=True,
    )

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
# 5. TOP BAR + TRADING MODE
# =============================================================================
market_open = is_nse_market_open()
active_mode = st.session_state["lq_mode"]
mode_label = {"OFF": "View only", "PAPER": "Paper trading", "REAL": "Live trading"}[active_mode]
mode_cls = {"OFF": "", "PAPER": "blue", "REAL": "amber"}[active_mode]
sub = {
    "Dashboard": f"{index_choice} options · {scan_date.strftime('%d %b %Y')}",
    "Orders & Logs": "Orders, executions and trade history",
    "Settings": "Scanner, filter and risk rules",
    "Account": "Profile and Dhan connection",
}[nav]

st.markdown(
    f"""
    <div class="hdr">
        <div><p class="hdr-title">{nav}</p><p class="hdr-sub">{sub}</p></div>
        <div>
            <span class="pill {mode_cls}">{mode_label}</span>
            <span class="pill green">Dhan connected</span>
            <span class="pill {'green' if market_open else 'red'}">{'Market open' if market_open else 'Market closed'}</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if nav in ("Dashboard", "Orders & Logs"):
    mc1, mc2 = st.columns([1.3, 2])
    with mc1:
        st.radio(
            "Trading mode",
            ["OFF", "PAPER", "REAL"],
            key="lq_mode",
            horizontal=True,
            format_func=lambda x: {"OFF": "View only", "PAPER": "Paper", "REAL": "Real"}[x],
        )
    active_mode = st.session_state["lq_mode"]
    with mc2:
        if active_mode == "REAL":
            st.warning("Real mode is on. Orders will be placed in your Dhan account.")
        elif active_mode == "PAPER":
            st.markdown('<div class="note">Paper mode: simulated orders only, no real money.</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="note">View only: scanner runs, no orders are placed.</div>', unsafe_allow_html=True)

bot_running = active_mode in ("PAPER", "REAL")
st.session_state["v2_paper_on"] = active_mode == "PAPER"
st.session_state["v2_real_on"] = active_mode == "REAL"

# =============================================================================
# 6. SETTINGS / ACCOUNT PAGES
# =============================================================================
if nav == "Settings":
    if bot_running:
        st.warning("Auto trading runs only on the Dashboard and Orders & Logs pages. Go back there after changing settings.")
    st.markdown('<div class="note">Changes apply immediately. There is no save button.</div>', unsafe_allow_html=True)

    t_atm, t_filter, t_rules, t_safety = st.tabs(["ATM selection", "Strike filter", "Trade rules", "Safety"])

    with t_atm:
        modes = ["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"]
        st.radio("ATM strike source", modes, key="v3_atm_mode")
        st.caption("The ATM strike is the centre of the strikes that get scanned.")
        if st.session_state["v3_atm_mode"] == "Manual":
            st.number_input("Manual ATM strike", key="v3_manual_atm", step=strike_step)

    with t_filter:
        c1, c2 = st.columns(2)
        c1.number_input("Minimum 9:15 premium (₹)", key="v3_price_min", step=10)
        c2.number_input("Maximum 9:15 premium (₹)", key="v3_price_max", step=10)
        st.caption("Only strikes whose 9:15 price falls in this range are shown.")
        st.checkbox("Show only strikes inside this range", key="v3_filter_range")
        st.slider("Strikes on each side of ATM", 1, 10, key="v3_num_sides")
        st.caption("A higher number scans more strikes but loads slower.")

    with t_rules:
        c1, c2 = st.columns(2)
        c1.number_input("Risk per trade (₹)", key="v3_risk", step=500)
        c2.number_input("Target profit (₹)", key="v3_target", step=500)
        c3, c4 = st.columns(2)
        c3.number_input("Max sweep depth (pts)", key="v3_max_sweep", step=1.0)
        c4.number_input("Min buffer above pivot (pts)", key="v3_min_buf", step=0.5)
        st.caption("Risk sets the stop-loss size. Target sets the profit exit.")
        st.checkbox("Hide weak entries (below 1%)", key="v3_auto_hide")
        st.checkbox("Allow only 1 entry per minute", key="v3_same_min_cap")
        st.checkbox("Expiry day: block new entries after 3:00 PM", key="v3_expiry_cutoff")

    with t_safety:
        st.checkbox("Auto-place stop-loss order on real trades", key="v3_auto_sl")
        st.caption("Recommended. A protective stop-loss is placed right after each real entry.")

elif nav == "Account":
    st.markdown(
        f"""
        <div class="card">
            <div class="card-title">Account details</div>
            <div class="row"><span class="k">User ID</span><span class="v">{active_user}</span></div>
            <div class="row"><span class="k">Plan</span><span class="v">Leo Quanta</span></div>
            <div class="row"><span class="k">Dhan client ID</span><span class="v">{dhan_client_id}</span></div>
            <div class="row"><span class="k">Proxy</span><span class="v">{proxy_url or 'Direct / None'}</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# =============================================================================
# 7. LIVE PANEL
# =============================================================================
auto_interval = "10s" if market_open else None


def kpi(label: str, value: str, cls: str = "") -> str:
    return f'<div class="kpi"><div class="kpi-label">{label}</div><div class="kpi-val {cls}">{value}</div></div>'


@st.fragment(run_every=auto_interval)
def live_panel(view: str):
    now_ist_str = (datetime.utcnow() + timedelta(hours=5, minutes=30)).strftime("%d %b %Y, %I:%M:%S %p IST")
    dhan = get_dhan_client(dhan_client_id, dhan_access_token)

    avail_bal = 0.0
    utilized_amt = 0.0
    funds_err = None
    try:
        avail_bal, utilized_amt, raw_funds = fetch_fund_limits(dhan)
        if isinstance(raw_funds, dict) and str(raw_funds.get("status", "")).lower() == "failure":
            err_msg = str(raw_funds.get("remarks") or raw_funds.get("message") or "").lower()
            if "token" in err_msg or "auth" in err_msg or "expired" in err_msg or "401" in err_msg:
                mark_user_token_expired(active_user)
                st.rerun()
            funds_err = "Could not refresh Dhan funds right now."
    except Exception:
        funds_err = "Temporary error fetching Dhan funds."

    if funds_err:
        st.caption(f"⚠️ {funds_err}")

    is_live_now = is_nse_market_open()
    date_str = scan_date.strftime("%Y-%m-%d")

    df_sum = pd.DataFrame()
    df_trades = pd.DataFrame()
    spot_info = _fetch_index_spot_card(dhan_client_id, dhan_access_token, index_choice, date_str)
    no_data_msg = None

    if scan_date.weekday() >= 5:
        no_data_msg = f"NSE is closed on {scan_date.strftime('%A, %d %b %Y')}. Pick a weekday to see strikes and trades."
    else:
        try:
            next_day = (scan_date + timedelta(days=1)).strftime("%Y-%m-%d")
            scrip_df = load_dhan_scrip_master()
            opt_df, nearest_expiry, exch_seg = get_option_chain_instruments(scrip_df, index_choice, scan_date)
            is_expiry_day = (scan_date == nearest_expiry)

            if is_expiry_day and enable_expiry_cutoff:
                st.warning(f"Expiry day ({nearest_expiry}): new entries after 3:00 PM IST are blocked.")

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
            fetched_results.sort(key=lambda x: (_extract_strike_num(x[1], float(x[2])), x[3]))

            all_trades, strike_summary = [], []
            for sec_id, label, s, opt_type, df_intraday in fetched_results:
                if df_intraday is None or df_intraday.empty:
                    continue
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
                    trades = [tr for tr in trades if str(tr.get("Entry Time", "00:00")) < "15:00"]

                moneyness = (s - atm_strike) if opt_type == "CE" else (atm_strike - s)
                tag = "ATM" if s == atm_strike else (f"ITM {abs(s-atm_strike)//strike_step}" if moneyness < 0 else f"OTM {abs(s-atm_strike)//strike_step}")
                strike_summary.append({
                    "_strike_num": float(s),
                    "Strike": label, "Type": opt_type, "Tag": tag, "9:15 Price (₹)": round(open_915, 2),
                    "In range?": "Yes" if in_range else "—",
                    "Entries": len(trades),
                    "Target Hit": sum(1 for tr in trades if tr["Status"] == "TARGET HIT"),
                    "SL Hit": sum(1 for tr in trades if tr["Status"] == "SL HIT"),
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
                df_sum = (
                    pd.DataFrame(strike_summary)
                    .sort_values(by=["_strike_num", "Type"])
                    .drop(columns=["_strike_num"])
                    .reset_index(drop=True)
                )
        except Exception as exc:
            st.error(f"Scanner error: {exc}")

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

    open_orders_count = len(live_dhan_orders) if active_mode == "REAL" else (len(paper_orders) if active_mode == "PAPER" else 0)
    total_entries = len(df_trades)
    target_hits = int((df_trades["Status"] == "TARGET HIT").sum()) if not df_trades.empty else 0
    sl_hits = int((df_trades["Status"] == "SL HIT").sum()) if not df_trades.empty else 0
    open_trades = int((df_trades["Status"] == "OPEN AT EOD").sum()) if not df_trades.empty else 0

    realized_pnl = float(df_trades[df_trades["Status"] != "OPEN AT EOD"]["P&L (₹)"].sum()) if not df_trades.empty else 0.0
    unrealized_pnl = float(df_trades[df_trades["Status"] == "OPEN AT EOD"]["P&L (₹)"].sum()) if not df_trades.empty else 0.0
    total_pnl = realized_pnl + unrealized_pnl
    win_rate = (target_hits / (target_hits + sl_hits) * 100.0) if (target_hits + sl_hits) > 0 else 0.0

    fmt_pnl = lambda v: f"+₹{v:,.0f}" if v > 0 else (f"-₹{abs(v):,.0f}" if v < 0 else "₹0")
    pcls = lambda v: "pos" if v > 0 else ("neg" if v < 0 else "")

    # ------------------------------ DASHBOARD ------------------------------
    if view == "dashboard":
        st.markdown(
            '<div class="kpi-grid c3">'
            + kpi("Available capital", f"₹{avail_bal:,.2f}")
            + kpi("Margin used", f"₹{utilized_amt:,.2f}")
            + kpi("Open orders", str(open_orders_count))
            + "</div>"
            '<div class="kpi-grid c6">'
            + kpi("Net P&amp;L", fmt_pnl(total_pnl), pcls(total_pnl))
            + kpi("Win rate", f"{win_rate:.1f}%")
            + kpi("Entries", str(total_entries))
            + kpi("Target hits", str(target_hits), "pos" if target_hits else "")
            + kpi("SL hits", str(sl_hits), "neg" if sl_hits else "")
            + kpi("Open trades", str(open_trades))
            + "</div>",
            unsafe_allow_html=True,
        )

        left, right = st.columns([1.7, 1.0], gap="medium")
        spot_title = "NIFTY 50" if index_choice == "NIFTY" else "SENSEX"
        with left:
            with st.container(border=True):
                st.markdown(f'<div class="card-title">{spot_title}<small>Live from Dhan</small></div>', unsafe_allow_html=True)
                if spot_info["ltp"] is not None:
                    a, b, c = st.columns(3)
                    a.metric("Last", f"{spot_info['ltp']:,.2f}", f"{spot_info['chg']:+.2f} ({spot_info['pct']:+.2f}%)")
                    b.metric("Day high", f"{spot_info['high']:,.2f}")
                    c.metric("Day low", f"{spot_info['low']:,.2f}")
                    if not spot_info["df"].empty and "close" in spot_info["df"].columns:
                        idx_col = "timestamp" if "timestamp" in spot_info["df"].columns else None
                        chart_df = spot_info["df"][[idx_col, "close"]].copy().set_index(idx_col) if idx_col else spot_info["df"][["close"]].copy()
                        st.line_chart(chart_df, height=210, use_container_width=True)
                else:
                    st.markdown(
                        f'<div class="note">{no_data_msg or "No intraday data for this date. The chart appears when the market is open."}</div>',
                        unsafe_allow_html=True,
                    )

        with right:
            status_txt = {"OFF": "Idle", "PAPER": "Running", "REAL": "Running"}[active_mode]
            st.markdown(
                f"""
                <div class="card">
                    <div class="card-title">Session P&amp;L</div>
                    <div class="row"><span class="k">Realized</span><span class="v {pcls(realized_pnl)}">{fmt_pnl(realized_pnl)}</span></div>
                    <div class="row"><span class="k">Unrealized</span><span class="v {pcls(unrealized_pnl)}">{fmt_pnl(unrealized_pnl)}</span></div>
                    <div class="row"><span class="k"><b>Total</b></span><span class="v {pcls(total_pnl)}" style="font-size:16px;">{fmt_pnl(total_pnl)}</span></div>
                    <div class="divider"></div>
                    <div class="card-title">Bot status</div>
                    <div class="row"><span class="k">State</span><span class="v">{status_txt}</span></div>
                    <div class="row"><span class="k">Mode</span><span class="v">{mode_label}</span></div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown(f'<div class="sec">Strike scanner<small>Updated {now_ist_str}</small></div>', unsafe_allow_html=True)
        t_scan, t_trades = st.tabs(["Strikes", "Trade log"])
        with t_scan:
            if df_sum.empty:
                st.markdown('<div class="note">No strikes to show for this date and filter.</div>', unsafe_allow_html=True)
            else:
                st.dataframe(style_table(df_sum), use_container_width=True, hide_index=True)
        with t_trades:
            if df_trades.empty:
                st.markdown('<div class="note">No entries yet.</div>', unsafe_allow_html=True)
            else:
                st.dataframe(style_table(df_trades), use_container_width=True, hide_index=True)

    # ---------------------------- ORDERS & LOGS ----------------------------
    else:
        st.markdown(
            '<div class="kpi-grid c3">'
            + kpi("Net P&amp;L", fmt_pnl(total_pnl), pcls(total_pnl))
            + kpi("Entries", str(total_entries))
            + kpi("Open orders", str(open_orders_count))
            + "</div>",
            unsafe_allow_html=True,
        )
        st.markdown(f'<div class="sec">Orders<small>Updated {now_ist_str}</small></div>', unsafe_allow_html=True)
        t_paper, t_live, t_bot, t_log = st.tabs(["Paper orders", "Dhan order book", "Bot execution log", "Trade log"])
        with t_paper:
            if paper_orders:
                st.dataframe(style_table(pd.DataFrame(paper_orders)), use_container_width=True, hide_index=True)
            else:
                st.markdown('<div class="note">No paper orders yet.</div>', unsafe_allow_html=True)
        with t_live:
            if active_mode != "REAL":
                st.markdown('<div class="note">Switch to Real mode to load the Dhan order book.</div>', unsafe_allow_html=True)
            elif live_dhan_orders:
                st.dataframe(pd.DataFrame(live_dhan_orders), use_container_width=True, hide_index=True)
            else:
                st.markdown('<div class="note">No orders in the Dhan order book today.</div>', unsafe_allow_html=True)
        with t_bot:
            if real_orders_bot:
                st.dataframe(style_table(pd.DataFrame(real_orders_bot)), use_container_width=True, hide_index=True)
            else:
                st.markdown('<div class="note">No real orders placed by the bot yet.</div>', unsafe_allow_html=True)
        with t_log:
            if df_trades.empty:
                st.markdown('<div class="note">No entries yet.</div>', unsafe_allow_html=True)
            else:
                st.dataframe(style_table(df_trades), use_container_width=True, hide_index=True)


if nav == "Dashboard":
    live_panel("dashboard")
elif nav == "Orders & Logs":
    live_panel("orders")
