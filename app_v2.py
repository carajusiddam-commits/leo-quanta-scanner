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
    page_title="LEO QUANTA — Live DhanHQ Dashboard",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# =============================================================================
# SESSION DEFAULTS
# =============================================================================
st.session_state.setdefault("lq_theme", "Night Mode")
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


def apply_theme(theme_name: str) -> None:
    is_night = str(theme_name).strip().lower() == "night mode"
    bg_app = "#060B16" if is_night else "#F3F6FB"
    bg_card = "#0D1528" if is_night else "#FFFFFF"
    bg_soft = "#111C35" if is_night else "#EBF1FC"
    border_col = "#1D2C4A" if is_night else "#DCE5F2"
    text_main = "#F8FAFC" if is_night else "#0F172A"
    text_muted = "#94A3B8" if is_night else "#64748B"

    st.markdown(
        f"""
        <style>
        div[data-testid="stToolbar"] {{ display: none !important; }}
        div[data-testid="stDecoration"] {{ display: none !important; }}
        div[data-testid="stStatusWidget"] {{ display: none !important; }}
        div[data-testid="stBottom"] {{ display: none !important; }}
        #MainMenu, footer {{ visibility: hidden; }}

        html, body, .stApp {{
            background-color: {bg_app} !important;
            color: {text_main} !important;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        }}
        .block-container {{
            max-width: 1460px;
            padding-top: 1rem !important;
            padding-bottom: 2rem !important;
        }}
        section[data-testid="stSidebar"] {{
            background-color: {bg_card} !important;
            border-right: 1px solid {border_col} !important;
        }}
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] .stMarkdown p {{
            color: {text_main} !important;
        }}

        .lq-banner {{
            background: {bg_card};
            border: 1px solid {border_col};
            border-radius: 14px;
            padding: 16px 22px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            margin-bottom: 14px;
        }}
        .lq-title {{
            font-size: 20px;
            font-weight: 800;
            color: {text_main};
            margin: 0;
        }}
        .lq-sub {{
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.08em;
            color: #38BDF8;
            margin-top: 4px;
        }}
        .lq-badges {{
            display: flex;
            align-items: center;
            gap: 8px;
            flex-wrap: wrap;
        }}
        .lq-pill {{
            padding: 5px 12px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 0.05em;
            border: 1px solid transparent;
        }}
        .p-paused {{ background: rgba(245, 158, 11, 0.16); color: #FBBF24; border-color: rgba(245, 158, 11, 0.45); }}
        .p-active {{ background: rgba(16, 185, 129, 0.18); color: #34D399; border-color: rgba(16, 185, 129, 0.5); }}
        .p-conn   {{ background: rgba(16, 185, 129, 0.15); color: #34D399; border-color: rgba(16, 185, 129, 0.4); }}
        .p-disc   {{ background: rgba(244, 63, 94, 0.16); color: #FB7185; border-color: rgba(244, 63, 94, 0.45); }}
        .p-closed {{ background: rgba(244, 63, 94, 0.16); color: #FB7185; border-color: rgba(244, 63, 94, 0.45); }}
        .p-open   {{ background: rgba(16, 185, 129, 0.16); color: #34D399; border-color: rgba(16, 185, 129, 0.45); }}
        .p-idx    {{ background: {bg_soft}; color: {text_main}; border-color: {border_col}; }}

        .lq-sw-card {{
            background: {bg_card};
            border: 1px solid {border_col};
            border-radius: 14px;
            padding: 14px 18px 8px 18px;
            margin-bottom: 14px;
        }}
        .lq-sw-title {{
            font-size: 13px;
            font-weight: 800;
            color: {text_main};
        }}
        .lq-sw-hint {{
            font-size: 12px;
            color: {text_muted};
            margin-left: 6px;
        }}

        .lq-cap3 {{
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 12px;
        }}
        .lq-stats6 {{
            display: grid;
            grid-template-columns: repeat(6, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 18px;
        }}
        .lq-box {{
            background: {bg_card};
            border: 1px solid {border_col};
            border-radius: 14px;
            padding: 15px 18px;
        }}
        .lq-lbl {{
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            color: {text_muted};
        }}
        .lq-val {{
            font-size: 22px;
            font-weight: 800;
            margin-top: 8px;
            color: {text_main};
        }}
        .c-green {{ color: #10B981 !important; }}
        .c-amber {{ color: #F59E0B !important; }}
        .c-blue  {{ color: #38BDF8 !important; }}
        .c-red   {{ color: #F43F5E !important; }}
        .c-purp  {{ color: #818CF8 !important; }}

        .lq-sec-hdr {{
            font-size: 14px;
            font-weight: 800;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            color: {text_main};
            margin: 12px 0 8px 0;
        }}

        @media (max-width: 1100px) {{
            .lq-stats6 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
        }}
        @media (max-width: 768px) {{
            .lq-cap3, .lq-stats6 {{ grid-template-columns: 1fr; }}
        }}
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
# 1. AUTHENTICATION & THEME
# =============================================================================
auth_user, dhan_client_id, dhan_access_token = require_login_and_token()
dhan_client_id = (dhan_client_id or "").strip()
dhan_access_token = (dhan_access_token or "").strip()

apply_theme(st.session_state["lq_theme"])

# =============================================================================
# 2. SIDEBAR OPTIONS
# =============================================================================
with st.sidebar:
    st.markdown("### LEO QUANTA ⚡")
    st.caption(f"User: **{auth_user}**  \nClient ID: `{dhan_client_id or 'Not Set'}`")
    st.divider()

    st.session_state["lq_theme"] = st.radio(
        "Theme",
        ["Night Mode", "Day Mode"],
        index=0 if st.session_state["lq_theme"] == "Night Mode" else 1,
        horizontal=True,
    )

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

apply_theme(st.session_state["lq_theme"])

# =============================================================================
# 3. HEADER & PAPER / REAL TOGGLE CARDS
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

    if not cur_conn:
        st.info("DhanHQ is not connected. Verify your Client ID and active 24-hour Access Token, then click **Refresh Data**.")
    elif scan_date.weekday() >= 5:
        st.info(f"NSE is closed on **{scan_date.strftime('%d %b %Y, %A')}**. Select a weekday (Mon–Fri) in **Scan Date**.")
    else:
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
    pnl_color = "c-green" if net_pnl >= 0 else "c-red"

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
                <div class="lq-val c-blue">{total_entries}</div>
            </div>
            <div class="lq-box">
                <div class="lq-lbl">TARGET HITS</div>
                <div class="lq-val c-green">{target_hits}</div>
            </div>
            <div class="lq-box">
                <div class="lq-lbl">STOP LOSS HITS</div>
                <div class="lq-val c-red">{sl_hits}</div>
            </div>
            <div class="lq-box">
                <div class="lq-lbl">ACTIVE / OPEN</div>
                <div class="lq-val c-amber">{active_open}</div>
            </div>
            <div class="lq-box">
                <div class="lq-lbl">NET P&amp;L</div>
                <div class="lq-val {pnl_color}">{pnl_str}</div>
            </div>
            <div class="lq-box">
                <div class="lq-lbl">WIN RATE</div>
                <div class="lq-val c-purp">{win_rate:.1f}%</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="lq-sec-hdr">🎯 STRIKE SCANNER (REAL NSE DATA)</div>', unsafe_allow_html=True)
    if not df_sum.empty:
        st.dataframe(df_sum, use_container_width=True, hide_index=True)
    elif cur_conn and scan_date.weekday() < 5:
        if fetched_count > 0 and filter_only_range:
            st.info(f"{fetched_count} {index_choice} strikes found, but none had a 9:15 price between ₹{price_min} and ₹{price_max}. Uncheck **Filter Only Price Range** to see all strikes.")
        else:
            st.info(f"No {index_choice} strike data returned for {scan_date.strftime('%Y-%m-%d')}. Try a recent weekday or check your Dhan token/scrip data.")

    st.markdown('<div class="lq-sec-hdr">📜 TRADE LOG</div>', unsafe_allow_html=True)
    if not df_trades.empty:
        st.dataframe(df_trades, use_container_width=True, hide_index=True)
    else:
        st.info("No trades generated.")


live_panel()
