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
    page_title="LEO QUANTA — Trading Dashboard",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "v2_theme" not in st.session_state:
    st.session_state["v2_theme"] = "Day Mode"
if "v2_paper_on" not in st.session_state:
    st.session_state["v2_paper_on"] = False
if "v2_real_on" not in st.session_state:
    st.session_state["v2_real_on"] = False


def apply_base_theme(theme_mode: str) -> None:
    is_dark = str(theme_mode).lower().startswith("night")
    bg_main = "#0b1220" if is_dark else "#f4f6fb"
    card_bg = "#111b2e" if is_dark else "#ffffff"
    text_main = "#e2e8f0" if is_dark else "#0f172a"
    text_muted = "#94a3b8" if is_dark else "#64748b"
    border_col = "#1e293b" if is_dark else "#e2e8f0"

    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {bg_main};
            color: {text_main};
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}

        /* Deep Navy Sidebar */
        section[data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #071937 0%, #0b244e 60%, #071630 100%) !important;
            border-right: 1px solid rgba(212, 175, 55, 0.25);
        }}
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] .stMarkdown p,
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label span {{
            color: #e2e8f0 !important;
        }}

        /* Fix Sidebar Selectbox & Date Input Contrast */
        section[data-testid="stSidebar"] div[data-baseweb="select"] > div {{
            background-color: #102a56 !important;
            border: 1px solid rgba(255, 255, 255, 0.22) !important;
            border-radius: 8px !important;
        }}
        section[data-testid="stSidebar"] div[data-baseweb="select"] span,
        section[data-testid="stSidebar"] div[data-baseweb="select"] input,
        section[data-testid="stSidebar"] div[data-baseweb="select"] svg {{
            color: #ffffff !important;
            fill: #ffffff !important;
        }}
        section[data-testid="stSidebar"] div[data-baseweb="input"] > div,
        section[data-testid="stSidebar"] div[data-baseweb="input"] input {{
            background-color: #102a56 !important;
            color: #ffffff !important;
            border-color: rgba(255, 255, 255, 0.22) !important;
            border-radius: 8px !important;
        }}
        ul[data-baseweb="menu"] li {{
            color: #0f172a !important;
            background-color: #ffffff !important;
        }}
        ul[data-baseweb="menu"] li:hover {{
            background-color: #e0e7ff !important;
        }}

        section[data-testid="stSidebar"] .stButton > button {{
            background: rgba(255, 255, 255, 0.09) !important;
            border: 1px solid rgba(255, 255, 255, 0.22) !important;
            color: #ffffff !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
        }}
        section[data-testid="stSidebar"] .stButton > button:hover {{
            background: #1d4ed8 !important;
            border-color: #e6c15c !important;
        }}

        .v3-sb-brand {{
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(212, 175, 55, 0.35);
            border-radius: 14px;
            padding: 14px;
            margin-bottom: 14px;
            display: flex;
            align-items: center;
            gap: 12px;
        }}
        .v3-sb-lion {{
            font-size: 26px;
            width: 42px;
            height: 42px;
            border-radius: 11px;
            background: linear-gradient(135deg, #d4af37 0%, #f3d27a 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }}
        .v3-sb-title {{
            font-size: 16px;
            font-weight: 800;
            color: #ffffff !important;
            line-height: 1.15;
        }}
        .v3-sb-sub {{
            font-size: 10.5px;
            color: #f3d27a !important;
            font-weight: 600;
            letter-spacing: 0.06em;
        }}
        .v3-sb-profile {{
            margin-top: 18px;
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(255, 255, 255, 0.14);
            border-radius: 14px;
            padding: 12px 14px;
        }}
        .v3-sb-prof-name {{
            font-size: 13.5px;
            font-weight: 700;
            color: #ffffff !important;
        }}
        .v3-sb-prof-plan {{
            font-size: 11px;
            color: #f3d27a !important;
            margin-top: 2px;
        }}
        .v3-header {{
            background: {card_bg};
            border: 1px solid {border_col};
            border-radius: 18px;
            padding: 20px 24px;
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.05);
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 14px;
            margin-bottom: 14px;
        }}
        .v3-title {{
            font-size: 26px;
            font-weight: 800;
            color: {text_main};
            margin: 0;
        }}
        .v3-subtitle {{
            font-size: 12px;
            font-weight: 700;
            color: #1d4ed8;
            letter-spacing: 0.08em;
            margin: 3px 0 0 0;
        }}
        .v3-pills {{
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            align-items: center;
        }}
        .v3-pill {{
            padding: 6px 12px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 0.05em;
            border: 1px solid transparent;
        }}
        .v3-pill.green {{ background: #dcfce7; color: #166534; border-color: #86efac; }}
        .v3-pill.red {{ background: #fee2e2; color: #991b1b; border-color: #fca5a5; }}
        .v3-pill.orange {{ background: #ffedd5; color: #9a3412; border-color: #fdba74; }}
        .v3-pill.blue {{ background: #dbeafe; color: #1e40af; border-color: #93c5fd; }}
        .v3-pill.navy {{ background: #0a2558; color: #f3d27a; border-color: #d4af37; }}
        .v3-banner {{
            background: linear-gradient(90deg, #071937 0%, #123c82 65%, #1d4ed8 100%);
            border-radius: 14px;
            padding: 13px 20px;
            color: #ffffff;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 16px;
            border-left: 5px solid #e6c15c;
        }}
        .v3-motto {{
            font-size: 12.5px;
            font-weight: 800;
            letter-spacing: 0.08em;
            color: #f3d27a;
        }}
        .v3-quote {{
            font-size: 12.5px;
            font-style: italic;
            color: #e2e8f0;
        }}
        .v3-kpi-grid-3 {{
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 14px;
            margin-bottom: 14px;
        }}
        .v3-kpi-grid-6 {{
            display: grid;
            grid-template-columns: repeat(6, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 18px;
        }}
        .v3-kpi-card {{
            background: {card_bg};
            border: 1px solid {border_col};
            border-radius: 16px;
            padding: 15px 16px;
            box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);
        }}
        .v3-kpi-card.accent-blue {{ border-top: 4px solid #2563eb; }}
        .v3-kpi-card.accent-green {{ border-top: 4px solid #16a34a; }}
        .v3-kpi-card.accent-red {{ border-top: 4px solid #dc2626; }}
        .v3-kpi-card.accent-orange {{ border-top: 4px solid #ea580c; }}
        .v3-kpi-card.accent-purple {{ border-top: 4px solid #7c3aed; }}
        .v3-kpi-top {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 6px;
        }}
        .v3-kpi-label {{
            font-size: 11.5px;
            font-weight: 700;
            color: {text_muted};
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }}
        .v3-kpi-val {{
            font-size: 22px;
            font-weight: 800;
        }}
        .c-blue {{ color: #1d4ed8; }}
        .c-green {{ color: #15803d; }}
        .c-red {{ color: #b91c1c; }}
        .c-orange {{ color: #c2410c; }}
        .c-purple {{ color: #6d28d9; }}
        .v3-section {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin: 18px 0 10px 0;
            padding-bottom: 6px;
            border-bottom: 1px solid {border_col};
        }}
        .v3-section-title {{
            font-size: 16px;
            font-weight: 800;
            color: {text_main};
        }}
        .v3-badge {{
            background: #dcfce7;
            color: #166534;
            border: 1px solid #86efac;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 10.5px;
            font-weight: 800;
            letter-spacing: 0.05em;
        }}
        .v3-badge-blue {{
            background: #dbeafe;
            color: #1e40af;
            border: 1px solid #93c5fd;
        }}
        .v3-card {{
            background: {card_bg};
            border: 1px solid {border_col};
            border-radius: 16px;
            padding: 18px 20px;
            box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);
            margin-bottom: 14px;
        }}
        .v3-strategy-only {{
            background: linear-gradient(135deg, #ecfdf5 0%, #ffffff 100%);
            border: 1px solid #86efac;
            border-left: 5px solid #16a34a;
            border-radius: 14px;
            padding: 16px 18px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .v3-strat-name {{
            font-size: 16px;
            font-weight: 800;
            color: #064e3b;
        }}
        .v3-strat-dot {{
            display: inline-block;
            width: 9px;
            height: 9px;
            border-radius: 50%;
            background: #16a34a;
            margin-right: 8px;
        }}
        @media (max-width: 1100px) {{
            .v3-kpi-grid-6 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
        }}
        @media (max-width: 768px) {{
            .v3-kpi-grid-3 {{ grid-template-columns: 1fr; }}
            .v3-kpi-grid-6 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


apply_base_theme(st.session_state["v2_theme"])

# =============================================================================
# 1. STEP 1: LEO QUANTA USER LOGIN & REGISTRATION
# =============================================================================
active_user = require_user_id_password_login()

# =============================================================================
# 2. STEP 2: POST-LOGIN DHAN CONNECTION PAGE (NO SIDEBAR CREDENTIALS)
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
    st.success("DHAN ACCOUNT CONNECTED SUCCESSFULLY")


def _on_v2_paper():
    if st.session_state["v2_paper_on"]:
        st.session_state["v2_real_on"] = False


def _on_v2_real():
    if st.session_state["v2_real_on"]:
        st.session_state["v2_paper_on"] = False


def is_nse_market_open() -> bool:
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    if now_ist.weekday() >= 5:
        return False
    mins = now_ist.hour * 60 + now_ist.minute
    return (9 * 60 + 15) <= mins <= (15 * 60 + 30)


def _fetch_nifty_spot_card(dhan_id: str, dhan_tok: str, date_str: str) -> dict:
    info = {
        "ltp": None,
        "chg": None,
        "pct": None,
        "high": None,
        "low": None,
        "df": pd.DataFrame(),
    }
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
# 3. DEEP NAVY LEFT SIDEBAR (10 NAVIGATION SECTIONS + USER PROFILE)
# =============================================================================
with st.sidebar:
    st.markdown(
        """
        <div class="v3-sb-brand">
            <div class="v3-sb-lion">🦁</div>
            <div>
                <div class="v3-sb-title">LEO QUANTA ⚡</div>
                <div class="v3-sb-sub">TRADING TERMINAL</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    nav_section = st.radio(
        "Navigation",
        [
            "📊 Dashboard",
            "🔗 Session & Connection",
            "⚙️ Scanner & ATM Settings",
            "🎯 Strike Price Filter",
            "📐 Trade Rules",
            "📝 Paper Trade (Simulation)",
            "💸 Real Trade (Live Orders)",
            "🛡️ Safety Settings",
            "📑 Reports & Logs",
            "👤 Account & Plan",
        ],
        label_visibility="collapsed",
    )

    st.markdown("---")
    st.session_state["v2_theme"] = st.radio(
        "Theme",
        ["Day Mode", "Night Mode"],
        index=0 if st.session_state["v2_theme"] == "Day Mode" else 1,
        horizontal=True,
    )

    index_choice = st.selectbox("Index", ["NIFTY", "SENSEX"], key="v3_index_choice")
    lot_size = 65 if index_choice == "NIFTY" else 20
    strike_step = 50 if index_choice == "NIFTY" else 100
    scan_date = st.date_input("Scan Date", value=datetime.today().date(), key="v3_scan_date")

    if "v3_atm_mode" not in st.session_state:
        st.session_state["v3_atm_mode"] = "Auto (Previous Day Closing)"
    if "v3_manual_atm" not in st.session_state:
        st.session_state["v3_manual_atm"] = 25800 if index_choice == "NIFTY" else 84500
    if "v3_price_min" not in st.session_state:
        st.session_state["v3_price_min"] = 100
    if "v3_price_max" not in st.session_state:
        st.session_state["v3_price_max"] = 200
    if "v3_filter_range" not in st.session_state:
        st.session_state["v3_filter_range"] = True
    if "v3_num_sides" not in st.session_state:
        st.session_state["v3_num_sides"] = 5
    if "v3_risk" not in st.session_state:
        st.session_state["v3_risk"] = 2500
    if "v3_target" not in st.session_state:
        st.session_state["v3_target"] = 10000
    if "v3_max_sweep" not in st.session_state:
        st.session_state["v3_max_sweep"] = 15.0
    if "v3_min_buf" not in st.session_state:
        st.session_state["v3_min_buf"] = 5.0
    if "v3_auto_hide" not in st.session_state:
        st.session_state["v3_auto_hide"] = True
    if "v3_same_min_cap" not in st.session_state:
        st.session_state["v3_same_min_cap"] = True
    if "v3_expiry_cutoff" not in st.session_state:
        st.session_state["v3_expiry_cutoff"] = True
    if "v3_auto_sl" not in st.session_state:
        st.session_state["v3_auto_sl"] = True

    if st.button("🔗 Update Dhan / Token", use_container_width=True):
        st.session_state["lq_force_dhan_page"] = True
        st.rerun()
    if st.button("🔄 Refresh Live Data", use_container_width=True):
        cached_intraday_candles.clear()
        st.rerun()
    if st.button("🚪 Logout", use_container_width=True):
        clear_all_session_and_disk_credentials()
        st.rerun()

    st.markdown(
        f"""
        <div class="v3-sb-profile">
            <div class="v3-sb-prof-name">👤 {active_user.upper()}</div>
            <div class="v3-sb-prof-plan">LEO QUANTA • ACTIVE</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

apply_base_theme(st.session_state["v2_theme"])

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
# 4. HEADER & TRADING DISCIPLINE BANNER
# =============================================================================
market_open = is_nse_market_open()
active_mode = "REAL" if st.session_state["v2_real_on"] else ("PAPER" if st.session_state["v2_paper_on"] else "OFF")
bot_running = active_mode in ("PAPER", "REAL")

st.markdown(
    f"""
    <div class="v3-header">
        <div>
            <p class="v3-title">LEO QUANTA ⚡</p>
            <p class="v3-subtitle">LIVE DHANHQ / NSE AUTO-TRADING BOT</p>
        </div>
        <div class="v3-pills">
            <span class="v3-pill navy">{active_user.upper()}</span>
            <span class="v3-pill {'green' if bot_running else 'orange'}">{'BOT RUNNING' if bot_running else 'BOT PAUSED'}</span>
            <span class="v3-pill green">● DHAN CONNECTED</span>
            <span class="v3-pill {'green' if market_open else 'red'}">{'MARKET OPEN' if market_open else 'MARKET CLOSED'}</span>
            <span class="v3-pill blue">{index_choice}</span>
        </div>
    </div>
    <div class="v3-banner">
        <span class="v3-motto">TRADE LESS • WAIT MORE • PROTECT CAPITAL.</span>
        <span class="v3-quote">"Let the algorithm handle the execution. You focus on the discipline."</span>
    </div>
    """,
    unsafe_allow_html=True,
)

t_col1, t_col2 = st.columns(2)
with t_col1:
    st.toggle("📝 Paper Trade Mode (Safe Simulation)", key="v2_paper_on", on_change=_on_v2_paper)
with t_col2:
    st.toggle("💸 Real Trade Mode (DhanHQ Live Orders)", key="v2_real_on", on_change=_on_v2_real)

# =============================================================================
# 5. DEDICATED SIDEBAR SECTION VIEWS (WHEN NOT ON DASHBOARD)
# =============================================================================
if nav_section == "🔗 Session & Connection":
    st.markdown('<div class="v3-section"><span class="v3-section-title">🔗 Session &amp; Connection</span></div>', unsafe_allow_html=True)
    st.info(f"Logged-in User: **{active_user}** | Dhan Client ID: **`{dhan_client_id}`** | Proxy: `{proxy_url or 'Direct / None'}`")
    if st.button("Open Dhan Connection Page", type="primary"):
        st.session_state["lq_force_dhan_page"] = True
        st.rerun()

elif nav_section == "⚙️ Scanner & ATM Settings":
    st.markdown('<div class="v3-section"><span class="v3-section-title">⚙️ Scanner &amp; ATM Settings</span></div>', unsafe_allow_html=True)
    st.session_state["v3_atm_mode"] = st.radio(
        "ATM Selection",
        ["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"],
        index=["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"].index(st.session_state["v3_atm_mode"]),
    )
    st.session_state["v3_manual_atm"] = st.number_input("Manual ATM Strike", value=int(st.session_state["v3_manual_atm"]), step=strike_step)

elif nav_section == "🎯 Strike Price Filter":
    st.markdown('<div class="v3-section"><span class="v3-section-title">🎯 Strike Price Filter</span></div>', unsafe_allow_html=True)
    st.session_state["v3_price_min"] = st.number_input("Min 9:15 Price (₹)", value=int(st.session_state["v3_price_min"]), step=10)
    st.session_state["v3_price_max"] = st.number_input("Max 9:15 Price (₹)", value=int(st.session_state["v3_price_max"]), step=10)
    st.session_state["v3_filter_range"] = st.checkbox("Filter ONLY Selected Range", value=bool(st.session_state["v3_filter_range"]))
    st.session_state["v3_num_sides"] = st.slider("Strikes Each Side (ATM ± N)", 1, 10, int(st.session_state["v3_num_sides"]))

elif nav_section == "📐 Trade Rules":
    st.markdown('<div class="v3-section"><span class="v3-section-title">📐 Trade Rules</span></div>', unsafe_allow_html=True)
    st.session_state["v3_risk"] = st.number_input("Risk Per Trade (₹)", value=int(st.session_state["v3_risk"]), step=500)
    st.session_state["v3_target"] = st.number_input("Target Profit (₹)", value=int(st.session_state["v3_target"]), step=500)
    st.session_state["v3_max_sweep"] = st.number_input("Max Sweep Depth (pts)", value=float(st.session_state["v3_max_sweep"]), step=1.0)
    st.session_state["v3_min_buf"] = st.number_input("Min Buffer Above Pivot (pts)", value=float(st.session_state["v3_min_buf"]), step=0.5)
    st.session_state["v3_auto_hide"] = st.checkbox("Auto-hide weak entries (<1%)", value=bool(st.session_state["v3_auto_hide"]))
    st.session_state["v3_same_min_cap"] = st.checkbox("1 Entry Per Minute Cap", value=bool(st.session_state["v3_same_min_cap"]))
    st.session_state["v3_expiry_cutoff"] = st.checkbox("Expiry Day: Block after 3:00 PM", value=bool(st.session_state["v3_expiry_cutoff"]))

elif nav_section == "🛡️ Safety Settings":
    st.markdown('<div class="v3-section"><span class="v3-section-title">🛡️ Safety Settings</span></div>', unsafe_allow_html=True)
    st.session_state["v3_auto_sl"] = st.checkbox("Auto-place SL order on Real Trade", value=bool(st.session_state["v3_auto_sl"]))

elif nav_section == "👤 Account & Plan":
    st.markdown('<div class="v3-section"><span class="v3-section-title">👤 Account &amp; Plan</span></div>', unsafe_allow_html=True)
    st.write(f"**User ID:** {active_user}")
    st.write("**Plan:** LEO QUANTA")
    st.write(f"**Dhan Client ID:** `{dhan_client_id}`")

# =============================================================================
# 6. LIVE DASHBOARD PANEL (10s AUTO-REFRESH DURING MARKET HOURS)
# =============================================================================
auto_interval = "10s" if market_open else None


@st.fragment(run_every=auto_interval)
def live_v3_panel():
    now_ist_str = (datetime.utcnow() + timedelta(hours=5, minutes=30)).strftime("%d %b %Y, %I:%M:%S %p IST")
    dhan = get_dhan_client(dhan_client_id, dhan_access_token)

    try:
        avail_bal, utilized_amt, raw_funds = fetch_fund_limits(dhan)
        if isinstance(raw_funds, dict) and str(raw_funds.get("status", "")).lower() == "failure":
            mark_user_token_expired(active_user)
            st.rerun()
    except Exception:
        mark_user_token_expired(active_user)
        st.rerun()

    is_live_now = is_nse_market_open()
    date_str = scan_date.strftime("%Y-%m-%d")

    df_sum = pd.DataFrame()
    df_trades = pd.DataFrame()
    spot_info = _fetch_nifty_spot_card(dhan_client_id, dhan_access_token, date_str)

    if scan_date.weekday() >= 5:
        st.info(
            f"NSE is CLOSED today (**{scan_date.strftime('%d %b %Y, %A')}**). "
            "Your **real DhanHQ account capital** is shown below. Select a weekday (Mon–Fri) to view strikes and trades."
        )
    else:
        next_day = (scan_date + timedelta(days=1)).strftime("%Y-%m-%d")
        scrip_df = load_dhan_scrip_master()
        opt_df, nearest_expiry, exch_seg = get_option_chain_instruments(scrip_df, index_choice, scan_date)
        is_expiry_day = (scan_date == nearest_expiry)

        if is_expiry_day and enable_expiry_cutoff:
            st.warning(f"⚠️ **EXPIRY DAY ({nearest_expiry})** — New entries after **3:00 PM IST (15:00)** are automatically blocked.")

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

        fetched_results.sort(key=lambda x: x[1])

        all_trades, strike_summary = [], []
        for sec_id, label, s, opt_type, df_intraday in fetched_results:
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
                "Strike": label, "Type": opt_type, "Tag": tag, "9:15 Price (₹)": round(open_915, 2),
                f"In ₹{price_min}-{price_max}?": "✅ YES" if in_range else "—",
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

    open_orders_count = len(live_dhan_orders) if active_mode == "REAL" else (len(paper_orders) if active_mode == "PAPER" else 0)
    total_entries = len(df_trades)
    target_hits = int((df_trades["Status"] == "TARGET HIT").sum()) if not df_trades.empty else 0
    sl_hits = int((df_trades["Status"] == "SL HIT").sum()) if not df_trades.empty else 0
    open_trades = int((df_trades["Status"] == "OPEN AT EOD").sum()) if not df_trades.empty else 0

    realized_pnl = float(df_trades[df_trades["Status"] != "OPEN AT EOD"]["P&L (₹)"].sum()) if not df_trades.empty else 0.0
    unrealized_pnl = float(df_trades[df_trades["Status"] == "OPEN AT EOD"]["P&L (₹)"].sum()) if not df_trades.empty else 0.0
    total_pnl = realized_pnl + unrealized_pnl
    win_rate = (target_hits / (target_hits + sl_hits) * 100.0) if (target_hits + sl_hits) > 0 else 0.0

    pnl_cls = "c-green" if total_pnl >= 0 else "c-red"
    pnl_acc = "accent-green" if total_pnl >= 0 else "accent-red"
    fmt_pnl = lambda v: f"+₹{v:,.0f}" if v > 0 else (f"-₹{abs(v):,.0f}" if v < 0 else "₹0")

    st.markdown(
        f"""
        <div class="v3-kpi-grid-3">
            <div class="v3-kpi-card accent-blue">
                <div class="v3-kpi-top"><span class="v3-kpi-label">Available Capital (Dhan)</span><span>💰</span></div>
                <div class="v3-kpi-val c-blue">₹{avail_bal:,.2f}</div>
            </div>
            <div class="v3-kpi-card accent-orange">
                <div class="v3-kpi-top"><span class="v3-kpi-label">Margin Utilized</span><span>📊</span></div>
                <div class="v3-kpi-val c-orange">₹{utilized_amt:,.2f}</div>
            </div>
            <div class="v3-kpi-card accent-purple">
                <div class="v3-kpi-top"><span class="v3-kpi-label">Open Orders</span><span>📋</span></div>
                <div class="v3-kpi-val c-purple">{open_orders_count}</div>
            </div>
        </div>
        <div class="v3-kpi-grid-6">
            <div class="v3-kpi-card accent-blue">
                <div class="v3-kpi-top"><span class="v3-kpi-label">Total Entries</span><span>⚡</span></div>
                <div class="v3-kpi-val c-blue">{total_entries}</div>
            </div>
            <div class="v3-kpi-card accent-green">
                <div class="v3-kpi-top"><span class="v3-kpi-label">Target Hits</span><span>🎯</span></div>
                <div class="v3-kpi-val c-green">{target_hits}</div>
            </div>
            <div class="v3-kpi-card accent-red">
                <div class="v3-kpi-top"><span class="v3-kpi-label">Stop Loss Hits</span><span>🛡️</span></div>
                <div class="v3-kpi-val c-red">{sl_hits}</div>
            </div>
            <div class="v3-kpi-card accent-orange">
                <div class="v3-kpi-top"><span class="v3-kpi-label">Active / Open</span><span>⏳</span></div>
                <div class="v3-kpi-val c-orange">{open_trades}</div>
            </div>
            <div class="v3-kpi-card {pnl_acc}">
                <div class="v3-kpi-top"><span class="v3-kpi-label">Net P&amp;L</span><span>📈</span></div>
                <div class="v3-kpi-val {pnl_cls}">{fmt_pnl(total_pnl)}</div>
            </div>
            <div class="v3-kpi-card accent-purple">
                <div class="v3-kpi-top"><span class="v3-kpi-label">Win Rate</span><span>🏆</span></div>
                <div class="v3-kpi-val c-purple">{win_rate:.1f}%</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    left_m, right_m = st.columns([1.45, 1.0], gap="medium")
    with left_m:
        st.markdown('<div class="v3-section"><span class="v3-section-title">📈 NIFTY 50 Market Card</span><span class="v3-badge v3-badge-blue">LIVE DHAN DATA</span></div>', unsafe_allow_html=True)
        if spot_info["ltp"] is not None:
            mc1, mc2, mc3 = st.columns(3)
            mc1.metric("NIFTY 50", f"{spot_info['ltp']:,.2f}", f"{spot_info['chg']:+.2f} ({spot_info['pct']:+.2f}%)")
            mc2.metric("Day High", f"{spot_info['high']:,.2f}")
            mc3.metric("Day Low", f"{spot_info['low']:,.2f}")
            if not spot_info["df"].empty and "close" in spot_info["df"].columns:
                chart_df = spot_info["df"][["timestamp", "close"]].copy().set_index("timestamp")
                st.line_chart(chart_df, height=190, use_container_width=True)
        else:
            st.info("NIFTY 50 intraday feed is currently unavailable (market closed or outside selected trading day).")

    with right_m:
        st.markdown('<div class="v3-section"><span class="v3-section-title">💼 Today\'s Performance</span><span class="v3-badge">SESSION P&amp;L</span></div>', unsafe_allow_html=True)
        st.markdown(
            f"""
            <div class="v3-card">
                <div style="display:flex;justify-content:space-between;margin-bottom:10px;">
                    <span style="color:#64748b;font-weight:700;">Realized P&amp;L</span>
                    <span class="{'c-green' if realized_pnl >= 0 else 'c-red'}" style="font-weight:800;">{fmt_pnl(realized_pnl)}</span>
                </div>
                <div style="display:flex;justify-content:space-between;margin-bottom:10px;">
                    <span style="color:#64748b;font-weight:700;">Unrealized P&amp;L</span>
                    <span class="{'c-green' if unrealized_pnl >= 0 else 'c-red'}" style="font-weight:800;">{fmt_pnl(unrealized_pnl)}</span>
                </div>
                <div style="border-top:1px solid #e2e8f0;padding-top:10px;display:flex;justify-content:space-between;">
                    <span style="font-weight:800;">Total P&amp;L</span>
                    <span class="{pnl_cls}" style="font-size:18px;font-weight:900;">{fmt_pnl(total_pnl)}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="v3-section"><span class="v3-section-title">⚡ Strategy Status</span><span class="v3-badge">SINGLE ENGINE</span></div>', unsafe_allow_html=True)
        st.markdown(
            """
            <div class="v3-strategy-only">
                <div class="v3-strat-name"><span class="v3-strat-dot"></span>LEO QUANTA – ACTIVE</div>
                <span class="v3-badge">RUNNING</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if active_mode == "PAPER":
        st.markdown('<div class="v3-section"><span class="v3-section-title">📝 Paper Orders &amp; Positions</span><span class="v3-badge v3-badge-blue">SIMULATION</span></div>', unsafe_allow_html=True)
        if paper_orders:
            st.dataframe(pd.DataFrame(paper_orders), use_container_width=True, hide_index=True)
        else:
            st.info("Paper Trade Mode is ON — waiting for valid NSE scanner Buy/Sell entries.")
    elif active_mode == "REAL":
        st.markdown('<div class="v3-section"><span class="v3-section-title">💸 Real Orders &amp; Positions (DhanHQ)</span><span class="v3-badge">LIVE ORDERS</span></div>', unsafe_allow_html=True)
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

    st.markdown(
        f'<div class="v3-section"><span class="v3-section-title">🎯 Strike Scanner</span>'
        f'<span class="v3-badge">● AUTO SCAN LIVE • {now_ist_str}</span></div>',
        unsafe_allow_html=True,
    )
    if df_sum.empty:
        st.info("No strikes matched the current filter.")
    else:
        st.dataframe(df_sum, use_container_width=True, hide_index=True)

    if not df_trades.empty:
        st.markdown('<div class="v3-section"><span class="v3-section-title">📜 Trade Log</span><span class="v3-badge v3-badge-blue">LEO QUANTA ENGINE</span></div>', unsafe_allow_html=True)
        st.dataframe(df_trades, use_container_width=True, hide_index=True)


if nav_section in ("📊 Dashboard", "📝 Paper Trade (Simulation)", "💸 Real Trade (Live Orders)", "📑 Reports & Logs"):
    live_v3_panel()
