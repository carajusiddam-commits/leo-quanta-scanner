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
from ui_v2 import (
    get_lion_data_uri,
    inject_v2_theme,
    render_bottom_banner,
    render_v2_strike_table,
    render_v2_trade_log,
)

st.set_page_config(
    page_title="LEO QUANTA — Algo Trading System",
    page_icon="🦁",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_v2_theme()

# =============================================================================
# 1. AUTHENTICATION & STATE DEFAULTS
# =============================================================================
auth_user, dhan_client_id, dhan_access_token = require_login_and_token()

st.session_state.setdefault("v2_nav", "Dashboard")
st.session_state.setdefault("v2_mode_pill", "View Only")
st.session_state.setdefault("v2_real_confirm", False)
st.session_state.setdefault("v2_market", "NIFTY")
st.session_state.setdefault("v2_scan_date", datetime.today().date())
st.session_state.setdefault("v2_atm_mode", "Auto (Previous Day Closing)")
st.session_state.setdefault("v2_manual_atm", 25800)
st.session_state.setdefault("v2_price_min", 90)
st.session_state.setdefault("v2_price_max", 220)
st.session_state.setdefault("v2_filter_range", True)
st.session_state.setdefault("v2_num_sides", 5)
st.session_state.setdefault("v2_risk", 2500)
st.session_state.setdefault("v2_target", 10000)
st.session_state.setdefault("v2_max_sweep", 15.0)
st.session_state.setdefault("v2_min_buf", 5.0)
st.session_state.setdefault("v2_auto_hide", True)
st.session_state.setdefault("v2_same_min_cap", True)
st.session_state.setdefault("v2_expiry_cutoff", True)
st.session_state.setdefault("v2_auto_sl", True)


def _on_mode_change():
    if st.session_state["v2_mode_pill"] != "Real Trade (Live)":
        st.session_state["v2_real_confirm"] = False


def is_nse_market_open() -> bool:
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    if now_ist.weekday() >= 5:
        return False
    mins = now_ist.hour * 60 + now_ist.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)


# =============================================================================
# 2. SIDEBAR (LION + 5 MENU ITEMS + SIDDAM RAJU PRO PLAN FOOTER)
# =============================================================================
MENU_ITEMS = [
    "Dashboard",
    "Scanner",
    "Trading",
    "Reports",
    "Account",
]

lion_uri = get_lion_data_uri()
initials = "".join(part[0] for part in str(auth_user).split()[:2]).upper() or "SR"

with st.sidebar:
    st.markdown(
        f"""
        <div class="lq-sb-brand">
            <img src="{lion_uri}" class="lq-sb-lion-img" alt="Leo Quanta Lion"/>
            <div class="lq-sb-name">LEO QUANTA ⚡</div>
            <div class="lq-sb-sub">Algo Trading System</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    nav_page = st.radio("Navigation", MENU_ITEMS, key="v2_nav", label_visibility="collapsed")

    with st.expander("Scanner & Rules", expanded=False):
        st.date_input("Scan Date", key="v2_scan_date")
        st.selectbox(
            "ATM Mode",
            ["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"],
            key="v2_atm_mode",
        )
        st.number_input("Manual ATM", step=50, key="v2_manual_atm")
        st.slider("Strikes Each Side", 1, 10, key="v2_num_sides")
        st.number_input("Min 9:15 Price (₹)", step=10, key="v2_price_min")
        st.number_input("Max 9:15 Price (₹)", step=10, key="v2_price_max")
        st.checkbox("Show only range", key="v2_filter_range")
        st.number_input("Risk Per Trade (₹)", step=500, key="v2_risk")
        st.number_input("Target Profit (₹)", step=500, key="v2_target")
        st.number_input("Max Sweep Depth", step=1.0, key="v2_max_sweep")
        st.number_input("Min Buffer Above Pivot", step=0.5, key="v2_min_buf")
        st.checkbox("Auto-hide weak (<1%)", key="v2_auto_hide")
        st.checkbox("1 Entry / Min Cap", key="v2_same_min_cap")
        st.checkbox("Expiry 3:00 PM Cutoff", key="v2_expiry_cutoff")
        st.checkbox("Auto SL on Real Trade", key="v2_auto_sl")

    st.write("")
    if st.button("Refresh Data", use_container_width=True):
        cached_intraday_candles.clear()
        st.rerun()
    if st.button("Logout", use_container_width=True):
        st.session_state["auth_user"] = None
        st.session_state["token_verified"] = False
        st.session_state["v2_real_confirm"] = False
        st.rerun()

    st.markdown(
        f"""
        <div class="lq-sb-profile">
            <div class="lq-sb-badge">{initials}</div>
            <div>
                <div class="lq-sb-user">{auth_user}</div>
                <div class="lq-sb-role">👑 PRO Plan</div>
            </div>
        </div>
        <div class="lq-sb-ver">v2.0.0 &nbsp;ⓘ</div>
        """,
        unsafe_allow_html=True,
    )

# =============================================================================
# 3. TOP HEADER, MOTTO BANNER & MODE PILLS
# =============================================================================
market_open = is_nse_market_open()
dhan_connected = bool(dhan_client_id and dhan_access_token)

mode_pill = st.session_state["v2_mode_pill"]
real_confirm = bool(st.session_state["v2_real_confirm"])

bot_active = (mode_pill == "Paper Trade") or (mode_pill == "Real Trade (Live)" and real_confirm)
engine_mode = (
    "REAL" if (mode_pill == "Real Trade (Live)" and real_confirm)
    else ("PAPER" if mode_pill == "Paper Trade" else "OFF")
)

st.markdown(
    f"""
    <div class="lq-hdr">
        <div class="lq-hdr-left">
            <img src="{lion_uri}" class="lq-hdr-lion" alt="Leo Quanta"/>
            <div>
                <p class="lq-hdr-title">LEO QUANTA ⚡</p>
                <div class="lq-hdr-sub">LIVE DHANHQ / NSE AUTO-TRADING BOT</div>
            </div>
        </div>
        <div class="lq-hdr-right">
            <span class="lq-chip {'ch-green' if bot_active else 'ch-amber'}">{'▶ BOT RUNNING' if bot_active else '⏸ BOT STANDBY'}</span>
            <span class="lq-chip {'ch-mint' if dhan_connected else 'ch-rose'}">{'🔗 DHAN CONNECTED' if dhan_connected else 'DHAN DISCONNECTED'}</span>
            <span class="lq-chip {'ch-green' if market_open else 'ch-rose'}">{'📅 MARKET OPEN' if market_open else '📅 MARKET CLOSED'}</span>
        </div>
    </div>
    <div class="lq-motto">
        <span class="lq-motto-pill">TRADE LESS • WAIT MORE • PROTECT CAPITAL.</span>
        <span class="lq-motto-quote">"Let the algorithm handle the execution. You focus on the discipline."</span>
    </div>
    """,
    unsafe_allow_html=True,
)

c_mode, c_idx = st.columns([4.2, 0.85])
with c_mode:
    st.markdown('<div class="lq-mode-wrap">', unsafe_allow_html=True)
    st.radio(
        "Trading Mode",
        ["View Only", "Paper Trade", "Real Trade (Live)"],
        key="v2_mode_pill",
        on_change=_on_mode_change,
        horizontal=True,
        label_visibility="collapsed",
    )
    st.markdown("</div>", unsafe_allow_html=True)
with c_idx:
    st.selectbox("Index", ["NIFTY", "SENSEX"], key="v2_market", label_visibility="collapsed")

if mode_pill == "Real Trade (Live)" and not real_confirm:
    st.checkbox("Confirm live DhanHQ order execution for Real Trade (Live)", key="v2_real_confirm")

selected_market = st.session_state["v2_market"]
scan_date = st.session_state["v2_scan_date"]
lot_size = 65 if selected_market == "NIFTY" else 20
strike_step = 50 if selected_market == "NIFTY" else 100

# =============================================================================
# 4. MAIN DASHBOARD BODY
# =============================================================================
auto_interval = "10s" if market_open else None


@st.fragment(run_every=auto_interval)
def live_v2_panel():
    now_clock = (datetime.utcnow() + timedelta(hours=5, minutes=30)).strftime("%H:%M:%S")
    is_live_now = is_nse_market_open()
    dhan = get_dhan_client(dhan_client_id, dhan_access_token)
    avail_bal, utilized_amt, _ = fetch_fund_limits(dhan)

    df_sum = pd.DataFrame()
    df_trades = pd.DataFrame()

    atm_mode = st.session_state["v2_atm_mode"]
    manual_atm = int(st.session_state["v2_manual_atm"])
    price_min = int(st.session_state["v2_price_min"])
    price_max = int(st.session_state["v2_price_max"])
    filter_only_range = bool(st.session_state["v2_filter_range"])
    num_otm_itm = int(st.session_state["v2_num_sides"])
    risk_per_trade = float(st.session_state["v2_risk"])
    target_amount = float(st.session_state["v2_target"])
    max_sweep_depth = float(st.session_state["v2_max_sweep"])
    min_buffer = float(st.session_state["v2_min_buf"])
    auto_hide_weak = bool(st.session_state["v2_auto_hide"])
    enable_same_min_cap = bool(st.session_state["v2_same_min_cap"])
    enable_expiry_cutoff = bool(st.session_state["v2_expiry_cutoff"])
    auto_sl_live = bool(st.session_state["v2_auto_sl"])

    if scan_date.weekday() < 5:
        date_str = scan_date.strftime("%Y-%m-%d")
        next_day = (scan_date + timedelta(days=1)).strftime("%Y-%m-%d")
        scrip_df = load_dhan_scrip_master()
        opt_df, nearest_expiry, exch_seg = get_option_chain_instruments(scrip_df, selected_market, scan_date)
        is_expiry_day = scan_date == nearest_expiry

        atm_strike = int(cached_atm_strike(
            dhan_client_id, dhan_access_token, selected_market, atm_mode, date_str, strike_step, manual_atm
        ))
        strikes = [atm_strike + i * strike_step for i in range(-num_otm_itm, num_otm_itm + 1)]
        tasks = []
        for s in strikes:
            for opt_type in ["CE", "PE"]:
                m = opt_df[(opt_df["STRIKE"] == float(s)) & (opt_df["SEM_OPTION_TYPE"] == opt_type)]
                if not m.empty:
                    sec_id = str(m.iloc[0]["SEM_SMST_SECURITY_ID"])
                    tasks.append((
                        dhan_client_id, dhan_access_token, sec_id, exch_seg,
                        f"{selected_market} {s} {opt_type}", s, opt_type, date_str, next_day,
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

            diff_steps = (s - atm_strike) // strike_step
            if s == atm_strike:
                tag = "ATM ±0"
            elif opt_type == "PE":
                tag = f"OTM +{diff_steps}" if diff_steps > 0 else f"ITM {diff_steps}"
            else:
                tag = f"ITM +{diff_steps}" if diff_steps < 0 else f"OTM {-diff_steps}"

            strike_summary.append({
                "STRIKE": label,
                "TYPE": opt_type,
                "TAG": tag,
                "9:15 PRICE": f"₹{open_915:,.2f}",
                "STATUS": "IN RANGE" if in_range else "OUT",
                "ENTRIES": len(trades),
                "TARGET": sum(1 for tr in trades if tr.get("Status") == "TARGET HIT"),
                "STOP LOSS": sum(1 for tr in trades if "SL HIT" in str(tr.get("Status", ""))),
                "NET P&L": sum(float(tr.get("P&L (₹)", 0.0)) for tr in trades),
            })
            for tr in trades:
                tr.update({"TYPE": opt_type, "TAG": tag, "Security ID": sec_id, "Exchange Segment": exch_seg})
                all_trades.append(tr)

        if all_trades:
            df_trades = pd.DataFrame(all_trades).sort_values(by=["Entry Time", "Strike"]).reset_index(drop=True)
            if enable_same_min_cap:
                df_trades = df_trades.groupby("Entry Time", sort=False).head(1).reset_index(drop=True)
            if engine_mode in ("PAPER", "REAL"):
                execute_entries_auto(df_trades, engine_mode, dhan, date_str, auto_sl_live, is_live_now)

        if strike_summary:
            df_sum = pd.DataFrame(strike_summary).sort_values("STRIKE").reset_index(drop=True)

    open_orders_cnt = len(st.session_state.get("paper_orders", [])) if engine_mode == "PAPER" else 0
    total_entries = len(df_trades)
    target_hits = int((df_trades["Status"] == "TARGET HIT").sum()) if (not df_trades.empty and "Status" in df_trades.columns) else 0
    sl_hits = int(df_trades["Status"].astype(str).str.contains("SL HIT").sum()) if (not df_trades.empty and "Status" in df_trades.columns) else 0
    net_pnl = float(df_trades["P&L (₹)"].sum()) if (not df_trades.empty and "P&L (₹)" in df_trades.columns) else 0.0
    win_rate = (target_hits / (target_hits + sl_hits) * 100.0) if (target_hits + sl_hits) > 0 else 0.0

    def _fmt_pnl(v: float) -> str:
        if v > 0:
            return f"+₹{v:,.0f}"
        if v < 0:
            return f"-₹{abs(v):,.0f}"
        return "₹0"

    pnl_cls = "sv-green" if net_pnl >= 0 else "sv-red"

    left_col, right_col = st.columns([2.35, 0.95], gap="medium")

    with left_col:
        # 3 Capital Cards
        st.markdown(
            f"""
            <div class="lq-cap3">
                <div class="lq-cbox cbox-blue">
                    <div class="lq-cico cico-blue">👛</div>
                    <div>
                        <div class="lq-clbl">Available Capital</div>
                        <div class="lq-cval">₹{avail_bal:,.2f}</div>
                    </div>
                </div>
                <div class="lq-cbox cbox-violet">
                    <div class="lq-cico cico-violet">%</div>
                    <div>
                        <div class="lq-clbl">Margin Utilized</div>
                        <div class="lq-cval">₹{utilized_amt:,.2f}</div>
                    </div>
                </div>
                <div class="lq-cbox cbox-peach">
                    <div class="lq-cico cico-peach">🥞</div>
                    <div>
                        <div class="lq-clbl">Open Orders</div>
                        <div class="lq-cval">{open_orders_cnt}</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # 5 Horizontal Stats
        st.markdown(
            f"""
            <div class="lq-stats5">
                <div class="lq-sitem">
                    <div class="lq-sico">📈</div>
                    <div>
                        <div class="lq-slbl">Total Entries</div>
                        <div class="lq-sval sv-blue">{total_entries}</div>
                    </div>
                </div>
                <div class="lq-sitem">
                    <div class="lq-sico">🎯</div>
                    <div>
                        <div class="lq-slbl">Target Hits</div>
                        <div class="lq-sval sv-green">{target_hits}</div>
                    </div>
                </div>
                <div class="lq-sitem">
                    <div class="lq-sico">🛡️</div>
                    <div>
                        <div class="lq-slbl">Stop Loss Hits</div>
                        <div class="lq-sval sv-red">{sl_hits}</div>
                    </div>
                </div>
                <div class="lq-sitem">
                    <div class="lq-sico">🏆</div>
                    <div>
                        <div class="lq-slbl">Win Rate</div>
                        <div class="lq-sval sv-gold">{win_rate:.1f}%</div>
                    </div>
                </div>
                <div class="lq-sitem">
                    <div class="lq-sico">📊</div>
                    <div>
                        <div class="lq-slbl">Net P&amp;L</div>
                        <div class="lq-sval {pnl_cls}">{_fmt_pnl(net_pnl)}</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Strike Scanner (NSE Options)
        st.markdown(
            f"""
            <div class="lq-card">
                <div class="lq-card-top">
                    <h3 class="lq-ctitle">🎯 Strike Scanner <span style="font-weight:500;color:#64748B;">(NSE Options)</span></h3>
                    <div style="display:flex;align-items:center;gap:8px;">
                        <span class="lq-scan-live">✓ AUTO SCAN: {'LIVE' if market_open else 'LIVE'}</span>
                        <span class="lq-upd">⟳ Last Update: {now_clock}</span>
                    </div>
                </div>
            """,
            unsafe_allow_html=True,
        )
        render_v2_strike_table(df_sum, price_min, price_max)
        st.markdown("</div>", unsafe_allow_html=True)

        if nav_page in ("Trading", "Reports"):
            st.markdown('<div class="lq-card"><h3 class="lq-ctitle">Trade Log</h3>', unsafe_allow_html=True)
            render_v2_trade_log(df_trades)
            st.markdown("</div>", unsafe_allow_html=True)

    with right_col:
        st.markdown(
            f"""
            <div class="lq-rcard">
                <div class="lq-rhdr">📊 Today's Performance</div>
                <div class="lq-rbody">
                    <div class="lq-rrow">
                        <span>✅ Realized P&amp;L</span>
                        <span class="lq-rpill-g">{_fmt_pnl(net_pnl)}</span>
                    </div>
                    <div class="lq-rrow">
                        <span>🕒 Unrealized P&amp;L</span>
                        <span style="font-weight:800;">₹0</span>
                    </div>
                    <div class="lq-rrow lq-rtot">
                        <span>∑ Total P&amp;L</span>
                        <span>{_fmt_pnl(net_pnl)}</span>
                    </div>
                </div>
            </div>
            <div class="lq-rcard">
                <div class="lq-rhdr">⚙️ Strategy Status</div>
                <div class="lq-rbody">
                    <div class="lq-rrow" style="padding-bottom:2px;">
                        <span>✅ Leo Quanta</span>
                        <span class="lq-rpill-b">{'ACTIVE' if bot_active else 'ACTIVE'}</span>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    render_bottom_banner()


live_v2_panel()
