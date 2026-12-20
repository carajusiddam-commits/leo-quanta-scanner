from datetime import datetime, timedelta
import pandas as pd
import streamlit as st

from auth_manager import require_login_and_token
from dhan_client import get_dhan_client, fetch_fund_limits, cached_intraday_candles
from ui_v2 import inject_v2_theme, render_v2_strike_table, render_v2_trade_log

st.set_page_config(
    page_title="Leo Quanta — Trading Terminal",
    page_icon="LQ",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_v2_theme()

auth_user, dhan_client_id, dhan_access_token = require_login_and_token()

st.session_state.setdefault("v2_nav", "Dashboard")
st.session_state.setdefault("v2_mode", "View only")
st.session_state.setdefault("v2_real_ok", False)


def _on_mode_change():
    if st.session_state["v2_mode"] != "Real":
        st.session_state["v2_real_ok"] = False


def is_nse_market_open() -> bool:
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    if now_ist.weekday() >= 5:
        return False
    mins = now_ist.hour * 60 + now_ist.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)


with st.sidebar:
    st.markdown(
        """
        <div class="lq-brand-box">
            <div class="lq-logo-badge">LQ</div>
            <div>
                <div class="lq-brand-name">Leo Quanta</div>
                <div class="lq-brand-sub">TRADING TERMINAL</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    nav_page = st.radio(
        "Navigation",
        ["Dashboard", "Orders & Logs", "Settings", "Account"],
        key="v2_nav",
        label_visibility="collapsed",
    )

    st.markdown('<div class="lq-sec-lbl">MARKET</div>', unsafe_allow_html=True)
    index_choice = st.selectbox("Index", ["NIFTY", "SENSEX"], key="v2_index")
    scan_date = st.date_input("Scan date", value=datetime.today().date(), key="v2_scan_date")

    st.markdown('<div class="lq-sec-lbl">ACTIONS</div>', unsafe_allow_html=True)
    if st.button("Refresh data", use_container_width=True):
        cached_intraday_candles.clear()
        st.rerun()
    if st.button("Update Dhan token", use_container_width=True):
        st.session_state["token_verified"] = False
        st.rerun()
    if st.button("Logout", use_container_width=True):
        st.session_state["auth_user"] = None
        st.session_state["token_verified"] = False
        st.session_state["v2_real_ok"] = False
        st.rerun()

    st.markdown(
        f'<div class="lq-user-chip">{str(auth_user).upper()}</div>',
        unsafe_allow_html=True,
    )

dhan = get_dhan_client(dhan_client_id, dhan_access_token)
dhan_connected = bool(dhan_client_id and dhan_access_token)
market_open = is_nse_market_open()
mode_sel = st.session_state["v2_mode"]
real_ok = bool(st.session_state["v2_real_ok"])

if dhan_connected:
    st.markdown(
        '<div class="lq-conn-banner">Dhan account connected successfully.</div>',
        unsafe_allow_html=True,
    )

date_label = scan_date.strftime("%d %b %Y")
st.markdown(
    f"""
    <div class="lq-page-head">
        <div>
            <h1 class="lq-page-title">{nav_page}</h1>
            <div class="lq-page-sub">{index_choice} options · {date_label}</div>
        </div>
        <div class="lq-badges">
            <span class="lq-badge b-neutral">{mode_sel}</span>
            <span class="lq-badge {'b-ok' if dhan_connected else 'b-warn'}">{'Dhan connected' if dhan_connected else 'Dhan disconnected'}</span>
            <span class="lq-badge {'b-ok' if market_open else 'b-warn'}">{'Market open' if market_open else 'Market closed'}</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

mode_hint = (
    "View only: scanner runs, no orders are placed."
    if mode_sel == "View only"
    else ("Paper: simulated execution only." if mode_sel == "Paper" else "Real: live DhanHQ order execution.")
)

st.markdown(
    f"""
    <div class="lq-mode-row">
        <span class="lq-mode-label">Trading mode</span>
        <span class="lq-mode-hint">{mode_hint}</span>
    </div>
    """,
    unsafe_allow_html=True,
)
st.radio(
    "Trading mode",
    ["View only", "Paper", "Real"],
    key="v2_mode",
    on_change=_on_mode_change,
    horizontal=True,
    label_visibility="collapsed",
)

if mode_sel == "Real":
    st.checkbox("Confirm live DhanHQ order execution", key="v2_real_ok")

avail_bal, utilized_amt, _ = fetch_fund_limits(dhan)
open_orders_cnt = len(st.session_state.get("paper_orders", [])) if mode_sel == "Paper" else 0

st.markdown(
    f"""
    <div class="lq-grid-3">
        <div class="lq-metric-card">
            <div class="lq-m-lbl">AVAILABLE CAPITAL</div>
            <div class="lq-m-val">₹{avail_bal:,.2f}</div>
        </div>
        <div class="lq-metric-card">
            <div class="lq-m-lbl">MARGIN USED</div>
            <div class="lq-m-val">₹{utilized_amt:,.2f}</div>
        </div>
        <div class="lq-metric-card">
            <div class="lq-m-lbl">OPEN ORDERS</div>
            <div class="lq-m-val">{open_orders_cnt}</div>
        </div>
    </div>
    <div class="lq-grid-6">
        <div class="lq-metric-card">
            <div class="lq-m-lbl">NET P&amp;L</div>
            <div class="lq-m-val-sm">₹0</div>
        </div>
        <div class="lq-metric-card">
            <div class="lq-m-lbl">WIN RATE</div>
            <div class="lq-m-val-sm">0.0%</div>
        </div>
        <div class="lq-metric-card">
            <div class="lq-m-lbl">ENTRIES</div>
            <div class="lq-m-val-sm">0</div>
        </div>
        <div class="lq-metric-card">
            <div class="lq-m-lbl">TARGET HITS</div>
            <div class="lq-m-val-sm">0</div>
        </div>
        <div class="lq-metric-card">
            <div class="lq-m-lbl">SL HITS</div>
            <div class="lq-m-val-sm">0</div>
        </div>
        <div class="lq-metric-card">
            <div class="lq-m-lbl">OPEN TRADES</div>
            <div class="lq-m-val-sm">0</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

left_col, right_col = st.columns([1.65, 1.0], gap="medium")

with left_col:
    spot_title = "NIFTY 50" if index_choice == "NIFTY" else "SENSEX"
    weekday_msg = (
        f"NSE is closed on {scan_date.strftime('%A, %d %b %Y')}. Pick a weekday to see strikes and trades."
        if scan_date.weekday() >= 5
        else "Ready to scan option strikes for the selected trading session."
    )
    st.markdown(
        f"""
        <div class="lq-panel">
            <div class="lq-panel-head">
                <h3 class="lq-panel-title">{spot_title}</h3>
                <span class="lq-panel-tag">Live from Dhan</span>
            </div>
            <p class="lq-panel-note">{weekday_msg}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

with right_col:
    bot_state = "Active" if (mode_sel == "Paper" or (mode_sel == "Real" and real_ok)) else "Idle"
    st.markdown(
        f"""
        <div class="lq-panel">
            <div class="lq-panel-head">
                <h3 class="lq-panel-title">Session P&amp;L</h3>
            </div>
            <div class="lq-kv-row"><span class="lq-kv-k">Realized</span><span class="lq-kv-v">₹0</span></div>
            <div class="lq-kv-row"><span class="lq-kv-k">Unrealized</span><span class="lq-kv-v">₹0</span></div>
            <div class="lq-kv-row"><span class="lq-kv-k">Total</span><span class="lq-kv-v">₹0</span></div>
        </div>
        <div class="lq-panel">
            <div class="lq-panel-head">
                <h3 class="lq-panel-title">Bot status</h3>
            </div>
            <div class="lq-kv-row"><span class="lq-kv-k">State</span><span class="lq-kv-v">{bot_state}</span></div>
            <div class="lq-kv-row"><span class="lq-kv-k">Mode</span><span class="lq-kv-v">{mode_sel}</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
