from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
import inspect
import pandas as pd
import streamlit as st

import dhan_client as dc
import strategy as strat

try:
    from auth_manager import require_login_and_token
except Exception:
    require_login_and_token = None

IST = timezone(timedelta(hours=5, minutes=30))

st.set_page_config(
    page_title="LEO QUANTA — Live DhanHQ / NSE Scanner",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# =============================================================================
# SESSION STATE DEFAULTS
# =============================================================================
st.session_state.setdefault("dhan_client_id", "")
st.session_state.setdefault("dhan_access_token", "")
st.session_state.setdefault("lq_paper_on", False)
st.session_state.setdefault("lq_real_on", False)
st.session_state.setdefault("lq_real_confirm", False)
st.session_state.setdefault("lq_sample_mode", False)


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


def _call_compat(fn, *args, **kwargs):
    if not callable(fn):
        return None
    sig = inspect.signature(fn)
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()):
        return fn(*args, **kwargs)
    filtered = {k: v for k, v in kwargs.items() if k in sig.parameters}
    return fn(*args, **filtered)


@st.cache_data(ttl=30, show_spinner=False)
def cached_funds_check(client_id: str, access_token: str) -> tuple[float, float, float, bool]:
    cid = (client_id or "").strip()
    tok = (access_token or "").strip()
    if not (cid and tok):
        return 0.0, 0.0, 0.0, False
    get_client = getattr(dc, "get_dhan_client", None)
    fetch_funds = getattr(dc, "fetch_fund_limits", None)
    if not callable(get_client):
        return 0.0, 0.0, 0.0, False
    try:
        client = _call_compat(get_client, cid, tok)
        if client is None:
            return 0.0, 0.0, 0.0, False
        if not callable(fetch_funds):
            return 0.0, 0.0, 0.0, True
        res = _call_compat(fetch_funds, client)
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


def build_sample_data(index_name: str, atm: int, step: int, lot: int, price_min: int, price_max: int, filter_only: bool):
    rows = []
    trades = []
    base_price = 142.0 if index_name == "NIFTY" else 185.0
    for idx, offset in enumerate(range(-3, 4)):
        strike_val = atm + offset * step
        for opt_type in ("CE", "PE"):
            open_915 = round(base_price + (idx * 14.5) + (18.0 if opt_type == "CE" else -9.0), 2)
            in_range = price_min <= open_915 <= price_max
            if filter_only and not in_range:
                continue
            label = f"{index_name} {strike_val} {opt_type}"
            has_entry = opt_type == "CE" and offset in (-1, 0, 1)
            pnl = (lot * 22.0) if offset == 0 else (-(lot * 8.0) if offset == 1 else (lot * 14.0 if has_entry else 0.0))
            status = "TARGET HIT" if pnl > 0 else ("SL HIT" if pnl < 0 else "NO SIGNAL")
            rows.append({
                "Strike": label,
                "Type": opt_type,
                "9:15 Price": open_915,
                "In Range": "YES" if in_range else "NO",
                "Entries": 1 if has_entry else 0,
                "Target": 1 if pnl > 0 else 0,
                "SL": 1 if pnl < 0 else 0,
                "Net P&L": round(pnl, 2),
            })
            if has_entry:
                trades.append({
                    "Entry Time": f"09:{22 + idx * 7:02d}",
                    "Strike": label,
                    "Type": opt_type,
                    "Entry Price": open_915,
                    "Stop Loss": round(open_915 - 12.0, 2),
                    "Target": round(open_915 + 24.0, 2),
                    "Qty": lot,
                    "Status": status,
                    "P&L (₹)": round(pnl, 2),
                })
    return pd.DataFrame(rows), pd.DataFrame(trades)


# =============================================================================
# STYLES
# =============================================================================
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
        padding-top: 1rem !important;
        padding-bottom: 2rem !important;
    }

    .lq-banner {
        background: #0D1528;
        border: 1px solid #1E2E52;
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

    .lq-panel {
        background: #0D1528;
        border: 1px solid #1C2A4A;
        border-radius: 14px;
        padding: 16px 18px;
        margin-bottom: 14px;
    }
    .lq-panel-title {
        font-size: 13px;
        font-weight: 800;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        color: #E2E8F0;
        margin-bottom: 10px;
    }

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
        background: #0D1528;
        border: 1px solid #1C2A4A;
        border-radius: 14px;
        padding: 15px 18px;
        font-variant-numeric: tabular-nums;
    }
    .lq-lbl {
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color: #94A3B8;
    }
    .lq-val {
        font-size: 22px;
        font-weight: 800;
        margin-top: 8px;
    }
    .c-green { color: #10B981; }
    .c-amber { color: #F59E0B; }
    .c-blue  { color: #38BDF8; }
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
        margin: 12px 0 8px 0;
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

# =============================================================================
# 1. CREDENTIALS SYNC (NON-BLOCKING)
# =============================================================================
if callable(require_login_and_token) and not st.session_state.get("dhan_access_token"):
    try:
        res_auth = require_login_and_token()
        if isinstance(res_auth, (tuple, list)) and len(res_auth) >= 3:
            if res_auth[1] and not st.session_state["dhan_client_id"]:
                st.session_state["dhan_client_id"] = str(res_auth[1]).strip()
            if res_auth[2] and not st.session_state["dhan_access_token"]:
                st.session_state["dhan_access_token"] = str(res_auth[2]).strip()
    except Exception:
        pass

# =============================================================================
# 2. DHANHQ CONNECTION & SCANNER CONTROLS (ALWAYS VISIBLE)
# =============================================================================
st.markdown('<div class="lq-panel"><div class="lq-panel-title">🔌 DhanHQ Connection &amp; Strike Search</div>', unsafe_allow_html=True)

c_cid, c_tok, c_btn, c_sample = st.columns([2, 3, 1.3, 1.5])
with c_cid:
    cid_val = st.text_input("Dhan Client ID", value=st.session_state["dhan_client_id"], placeholder="Enter Client ID")
with c_tok:
    tok_val = st.text_input("Dhan Access Token (24h)", value=st.session_state["dhan_access_token"], type="password", placeholder="Paste DhanHQ JWT Token")
with c_btn:
    st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
    if st.button("Connect DhanHQ", use_container_width=True):
        st.session_state["dhan_client_id"] = cid_val.strip()
        st.session_state["dhan_access_token"] = tok_val.strip()
        cached_funds_check.clear()
        clear_c = getattr(getattr(dc, "cached_intraday_candles", None), "clear", None)
        if callable(clear_c):
            clear_c()
        st.rerun()
with c_sample:
    st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
    st.toggle("Sample Strikes", key="lq_sample_mode")

f1, f2, f3, f4, f5, f6 = st.columns([1.2, 1.4, 1.4, 1.1, 1.1, 1.5])
with f1:
    index_choice = st.selectbox("Index", ["NIFTY", "SENSEX"])
with f2:
    scan_date = st.date_input("Scan Date", value=date(2026, 12, 18) if datetime.now(IST).weekday() >= 5 else datetime.now(IST).date())
with f3:
    manual_atm = st.number_input("ATM Strike", value=25800 if index_choice == "NIFTY" else 84500, step=50 if index_choice == "NIFTY" else 100)
with f4:
    price_min = st.number_input("Min 9:15 ₹", value=100, step=10)
with f5:
    price_max = st.number_input("Max 9:15 ₹", value=250, step=10)
with f6:
    st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
    filter_only_range = st.checkbox("Filter Price Range", value=False)

s1, s2, s3, s4, s5 = st.columns([1.4, 1.3, 1.3, 1.3, 1.3])
with s1:
    atm_mode = st.selectbox("ATM Mode", ["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"])
with s2:
    num_otm_itm = st.slider("Strikes ±", 1, 8, 4)
with s3:
    risk_per_trade = st.number_input("Risk / Trade ₹", value=2500, step=500)
with s4:
    target_amount = st.number_input("Target ₹", value=10000, step=500)
with s5:
    st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
    run_scan_clicked = st.button("Scan Strikes Now", use_container_width=True)

st.markdown("</div>", unsafe_allow_html=True)

lot_size = 65 if index_choice == "NIFTY" else 20
strike_step = 50 if index_choice == "NIFTY" else 100
active_cid = st.session_state["dhan_client_id"]
active_tok = st.session_state["dhan_access_token"]

if run_scan_clicked:
    clear_c = getattr(getattr(dc, "cached_intraday_candles", None), "clear", None)
    if callable(clear_c):
        clear_c()
    cached_funds_check.clear()

# =============================================================================
# 3. HEADER & PAPER / REAL TOGGLES
# =============================================================================
avail_bal, utilized_amt, sod_limit, dhan_connected = cached_funds_check(active_cid, active_tok)
market_open = is_nse_market_open()

paper_on = bool(st.session_state["lq_paper_on"])
real_on = bool(st.session_state["lq_real_on"])
real_confirm = bool(st.session_state["lq_real_confirm"])

bot_running = paper_on or (real_on and real_confirm)
active_mode = "REAL" if (real_on and real_confirm) else ("PAPER" if paper_on else "OFF")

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
    st.markdown('<div class="lq-panel"><span class="lq-panel-title">📄 PAPER TRADE</span> — Turning ON auto-turns Real OFF', unsafe_allow_html=True)
    st.toggle("ON PAPER TRADE", key="lq_paper_on", on_change=_on_paper_toggle)
    st.markdown("</div>", unsafe_allow_html=True)
with t2:
    st.markdown('<div class="lq-panel"><span class="lq-panel-title">💸 REAL TRADE (DhanHQ NSE)</span> — Turning ON auto-turns Paper OFF', unsafe_allow_html=True)
    st.toggle("ON REAL TRADE", key="lq_real_on", on_change=_on_real_toggle)
    st.markdown("</div>", unsafe_allow_html=True)

if real_on and not real_confirm:
    st.warning("Real Trade is ON. Confirm below to allow live DhanHQ order execution.")
    st.checkbox("Confirm live DhanHQ order execution", key="lq_real_confirm")

# =============================================================================
# 4. SCANNER & METRICS
# =============================================================================
df_sum = pd.DataFrame()
df_trades = pd.DataFrame()

if st.session_state["lq_sample_mode"]:
    df_sum, df_trades = build_sample_data(
        index_choice, int(manual_atm), strike_step, lot_size, int(price_min), int(price_max), filter_only_range
    )
elif dhan_connected and scan_date.weekday() < 5:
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
        try:
            scrip_df = _call_compat(scrip_fn)
            opt_df, nearest_expiry, exch_seg = _call_compat(opt_fn, scrip_df, index_choice, scan_date)
            atm_strike = int(manual_atm)
            if callable(atm_fn):
                val = _call_compat(atm_fn, active_cid, active_tok, index_choice, atm_mode, date_str, strike_step, int(manual_atm))
                if val:
                    atm_strike = int(val)

            strikes = [atm_strike + i * strike_step for i in range(-num_otm_itm, num_otm_itm + 1)]
            tasks = []
            for s in strikes:
                for opt_type in ("CE", "PE"):
                    m = opt_df[(opt_df["STRIKE"] == float(s)) & (opt_df["SEM_OPTION_TYPE"] == opt_type)]
                    if not m.empty:
                        sec_id = str(m.iloc[0]["SEM_SMST_SECURITY_ID"])
                        tasks.append((active_cid, active_tok, sec_id, exch_seg, f"{index_choice} {s} {opt_type}", s, opt_type, date_str, next_day))

            fetched = []
            with ThreadPoolExecutor(max_workers=3) as pool:
                for fut in as_completed([pool.submit(_call_compat, strike_fn, t) for t in tasks]):
                    r = fut.result()
                    if r is not None and len(r) >= 5 and r[4] is not None and not r[4].empty:
                        fetched.append(r)
            fetched.sort(key=lambda x: x[1])

            summary_rows, trade_rows = [], []
            for sec_id, label, s, opt_type, df_intra in fetched:
                open_915 = float(df_intra.iloc[0]["open"])
                in_range = price_min <= open_915 <= price_max
                if filter_only_range and not in_range:
                    continue

                prev_ohlc = _call_compat(prev_fn, active_cid, active_tok, sec_id, exch_seg, date_str) if callable(prev_fn) else None
                ph, pl, pc = prev_ohlc if prev_ohlc else (float(df_intra.iloc[0]["high"]), float(df_intra.iloc[0]["low"]), open_915)
                state = _call_compat(init_fn, ph, pl, pc) if callable(init_fn) else {}

                trades = []
                if callable(proc_fn):
                    out = _call_compat(
                        proc_fn,
                        df=df_intra,
                        strike_label=label,
                        state=state,
                        lot_size=lot_size,
                        risk_per_trade=risk_per_trade,
                        target_amount=target_amount,
                    )
                    trades = out[0] if isinstance(out, tuple) else (out or [])

                if scan_date == nearest_expiry:
                    trades = [tr for tr in trades if str(tr.get("Entry Time", "00:00")) < "15:00"]

                summary_rows.append({
                    "Strike": label,
                    "Type": opt_type,
                    "9:15 Price": round(open_915, 2),
                    "In Range": "YES" if in_range else "NO",
                    "Entries": len(trades),
                    "Target": sum(1 for tr in trades if tr.get("Status") == "TARGET HIT"),
                    "SL": sum(1 for tr in trades if "SL HIT" in str(tr.get("Status", ""))),
                    "Net P&L": sum(float(tr.get("P&L (₹)", 0.0)) for tr in trades),
                })
                for tr in trades:
                    tr.update({"Type": opt_type, "Security ID": sec_id, "Exchange Segment": exch_seg})
                    trade_rows.append(tr)

            if summary_rows:
                df_sum = pd.DataFrame(summary_rows).sort_values("Strike").reset_index(drop=True)
            if trade_rows:
                df_trades = pd.DataFrame(trade_rows).sort_values(by=["Entry Time", "Strike"]).reset_index(drop=True)
                if active_mode in ("PAPER", "REAL") and callable(exec_fn):
                    dhan_obj = _call_compat(getattr(dc, "get_dhan_client", None), active_cid, active_tok)
                    _call_compat(exec_fn, df_trades, active_mode, dhan_obj, date_str, True, market_open)
        except Exception as err:
            st.error(f"Scanner error: {err}")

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
            <div class="lq-val c-green">₹{avail_bal:,.2f}</div>
        </div>
        <div class="lq-box">
            <div class="lq-lbl">MARGIN UTILIZED</div>
            <div class="lq-val c-amber">₹{utilized_amt:,.2f}</div>
        </div>
        <div class="lq-box">
            <div class="lq-lbl">START-OF-DAY LIMIT</div>
            <div class="lq-val c-blue">₹{sod_limit:,.2f}</div>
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
else:
    st.info("Enter Dhan Client ID & Token and click Connect DhanHQ, or toggle Sample Strikes above to test the scanner.")

st.markdown('<div class="lq-sec-hdr">📜 TRADE LOG</div>', unsafe_allow_html=True)
if not df_trades.empty:
    st.dataframe(df_trades, use_container_width=True, hide_index=True)
else:
    st.info("No trades generated.")
