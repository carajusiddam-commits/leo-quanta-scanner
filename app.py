import time
from datetime import datetime, timedelta
import pandas as pd
import streamlit as st
from dhanhq import DhanContext, dhanhq

try:
    import plotly.graph_objects as go
    import plotly.express as px
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

st.set_page_config(
    page_title="LEO QUANTA — Live DhanHQ Multi-Strike Scanner",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# =============================================================================
# 0. INSTITUTIONAL DARK-NAVY TERMINAL THEME (CSS)
# =============================================================================
def inject_terminal_css():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

        :root {
            --bg-primary: #060B16;
            --bg-secondary: #0B1222;
            --bg-card: #101A30;
            --bg-card-hover: #14223D;
            --border-subtle: rgba(148, 163, 184, 0.14);
            --border-strong: rgba(56, 189, 248, 0.35);
            --text-primary: #F1F5F9;
            --text-secondary: #94A3B8;
            --text-muted: #64748B;
            --accent-green: #10B981;
            --accent-red: #EF4444;
            --accent-blue: #38BDF8;
            --accent-yellow: #F59E0B;
            --accent-purple: #A855F7;
        }

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background-color: var(--bg-primary);
            color: var(--text-primary);
        }

        .stApp {
            background: radial-gradient(circle at 15% 10%, rgba(56, 189, 248, 0.08), transparent 38%),
                        radial-gradient(circle at 85% 15%, rgba(168, 85, 247, 0.07), transparent 40%),
                        linear-gradient(180deg, #060B16 0%, #09101E 100%);
        }

        #MainMenu {visibility: hidden; display: none;}
        footer {visibility: hidden; display: none;}
        .stDeployButton,
        [data-testid="stDeployButton"],
        [data-testid="stAppDeployButton"],
        [data-testid="stToolbarActions"],
        [data-testid="stMainMenu"],
        [data-testid="stDecoration"] {
            visibility: hidden !important;
            display: none !important;
        }
        header[data-testid="stHeader"] {
            background: transparent !important;
            border-bottom: none !important;
            height: 2.2rem !important;
        }

        .block-container {
            padding-top: 1.2rem;
            padding-bottom: 2.5rem;
            max-width: 100%;
        }

        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0A1120 0%, #070C17 100%);
            border-right: 1px solid var(--border-subtle);
        }
        section[data-testid="stSidebar"] .stMarkdown h2,
        section[data-testid="stSidebar"] .stMarkdown h3 {
            color: #E2E8F0;
            font-size: 0.9rem;
            font-weight: 700;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            margin-top: 0.6rem;
        }
        .sidebar-brand {
            padding: 12px 14px;
            border-radius: 12px;
            background: linear-gradient(135deg, rgba(16, 26, 48, 0.95), rgba(11, 18, 34, 0.95));
            border: 1px solid rgba(56, 189, 248, 0.25);
            margin-bottom: 14px;
            text-align: center;
        }
        .sidebar-brand-title {
            font-size: 1.15rem;
            font-weight: 800;
            letter-spacing: 0.08em;
            color: #F8FAFC;
        }
        .sidebar-brand-sub {
            font-size: 0.68rem;
            color: #38BDF8;
            letter-spacing: 0.14em;
            text-transform: uppercase;
            font-weight: 600;
        }

        div.stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #0284C7 0%, #2563EB 50%, #7C3AED 100%);
            color: #FFFFFF;
            border: 1px solid rgba(255,255,255,0.18);
            border-radius: 10px;
            padding: 0.65rem 1.4rem;
            font-weight: 700;
            letter-spacing: 0.03em;
            box-shadow: 0 6px 20px rgba(37, 99, 235, 0.35);
            transition: all 0.2s ease;
        }
        div.stButton > button[kind="primary"]:hover {
            transform: translateY(-1px);
            box-shadow: 0 8px 26px rgba(56, 189, 248, 0.45);
        }

        div.stDownloadButton > button {
            background: rgba(16, 26, 48, 0.9);
            color: #E2E8F0;
            border: 1px solid rgba(56, 189, 248, 0.35);
            border-radius: 8px;
            font-weight: 600;
            font-size: 0.82rem;
        }
        div.stDownloadButton > button:hover {
            background: rgba(56, 189, 248, 0.15);
            border-color: #38BDF8;
        }

        .lq-header {
            background: linear-gradient(135deg, #0D162B 0%, #111D38 60%, #161436 100%);
            border: 1px solid rgba(56, 189, 248, 0.22);
            border-radius: 16px;
            padding: 20px 24px;
            margin-bottom: 18px;
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 16px;
        }
        .lq-title-group {
            display: flex;
            flex-direction: column;
            gap: 4px;
        }
        .lq-title {
            font-size: 1.85rem;
            font-weight: 800;
            letter-spacing: 0.04em;
            color: #F8FAFC;
            line-height: 1.1;
            margin: 0;
        }
        .lq-title span.bolt {
            color: #F59E0B;
            text-shadow: 0 0 14px rgba(245, 158, 11, 0.6);
        }
        .lq-subtitle {
            font-size: 0.78rem;
            font-weight: 600;
            letter-spacing: 0.18em;
            color: #38BDF8;
            text-transform: uppercase;
            margin: 0;
        }
        .lq-status-grid {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            align-items: center;
        }
        .lq-pill {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 7px 12px;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
            font-family: 'JetBrains Mono', monospace;
            background: rgba(6, 11, 22, 0.72);
            border: 1px solid rgba(148, 163, 184, 0.2);
            color: #E2E8F0;
            white-space: nowrap;
        }
        .lq-pill.green { border-color: rgba(16, 185, 129, 0.45); color: #34D399; background: rgba(16, 185, 129, 0.1); }
        .lq-pill.red   { border-color: rgba(239, 68, 68, 0.45); color: #F87171; background: rgba(239, 68, 68, 0.1); }
        .lq-pill.blue  { border-color: rgba(56, 189, 248, 0.45); color: #38BDF8; background: rgba(56, 189, 248, 0.1); }
        .lq-pill.yellow{ border-color: rgba(245, 158, 11, 0.45); color: #FBBF24; background: rgba(245, 158, 11, 0.1); }
        .lq-pill.purple{ border-color: rgba(168, 85, 247, 0.45); color: #C084FC; background: rgba(168, 85, 247, 0.1); }

        .pulse-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            display: inline-block;
        }
        .dot-green { background: #10B981; box-shadow: 0 0 8px #10B981; }
        .dot-red   { background: #EF4444; box-shadow: 0 0 8px #EF4444; }
        .dot-yellow{ background: #F59E0B; box-shadow: 0 0 8px #F59E0B; }

        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(6, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 20px;
        }
        @media (max-width: 1200px) {
            .kpi-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
        }
        @media (max-width: 700px) {
            .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }
        .kpi-card {
            border-radius: 14px;
            padding: 16px 18px;
            position: relative;
            overflow: hidden;
            border: 1px solid var(--border-subtle);
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
            transition: transform 0.18s ease, border-color 0.18s ease;
        }
        .kpi-card:hover { transform: translateY(-2px); }
        .kpi-card::before {
            content: "";
            position: absolute;
            top: 0; left: 0; right: 0;
            height: 3px;
        }
        .kpi-blue   { background: linear-gradient(145deg, #0D1B33 0%, #0B1528 100%); border-color: rgba(56, 189, 248, 0.25); }
        .kpi-blue::before { background: linear-gradient(90deg, #0284C7, #38BDF8); }
        .kpi-green  { background: linear-gradient(145deg, #0A2220 0%, #09191A 100%); border-color: rgba(16, 185, 129, 0.28); }
        .kpi-green::before { background: linear-gradient(90deg, #059669, #34D399); }
        .kpi-red    { background: linear-gradient(145deg, #241019 0%, #190C14 100%); border-color: rgba(239, 68, 68, 0.28); }
        .kpi-red::before { background: linear-gradient(90deg, #DC2626, #F87171); }
        .kpi-yellow { background: linear-gradient(145deg, #241B0B 0%, #191409 100%); border-color: rgba(245, 158, 11, 0.28); }
        .kpi-yellow::before { background: linear-gradient(90deg, #D97706, #FBBF24); }
        .kpi-purple { background: linear-gradient(145deg, #1B1230 0%, #120D23 100%); border-color: rgba(168, 85, 247, 0.28); }
        .kpi-purple::before { background: linear-gradient(90deg, #7C3AED, #C084FC); }

        .kpi-label {
            font-size: 0.7rem;
            font-weight: 700;
            letter-spacing: 0.1em;
            text-transform: uppercase;
            color: #94A3B8;
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 8px;
        }
        .kpi-value {
            font-size: 1.65rem;
            font-weight: 800;
            font-family: 'JetBrains Mono', monospace;
            color: #F8FAFC;
            line-height: 1.1;
        }
        .kpi-sub {
            font-size: 0.72rem;
            color: #64748B;
            margin-top: 6px;
            font-weight: 500;
        }
        .val-green { color: #34D399; }
        .val-red   { color: #F87171; }
        .val-blue  { color: #38BDF8; }
        .val-yellow{ color: #FBBF24; }
        .val-purple{ color: #C084FC; }

        .lq-section-header {
            display: flex;
            align-items: center;
            gap: 10px;
            margin: 22px 0 12px 0;
            padding-bottom: 8px;
            border-bottom: 1px solid var(--border-subtle);
        }
        .lq-section-title {
            font-size: 1.05rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            color: #F1F5F9;
            text-transform: uppercase;
        }
        .lq-section-badge {
            font-size: 0.68rem;
            font-weight: 700;
            padding: 3px 9px;
            border-radius: 999px;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }
        .badge-blue   { background: rgba(56, 189, 248, 0.14); color: #38BDF8; border: 1px solid rgba(56, 189, 248, 0.35); }
        .badge-purple { background: rgba(168, 85, 247, 0.14); color: #C084FC; border: 1px solid rgba(168, 85, 247, 0.35); }
        .badge-green  { background: rgba(16, 185, 129, 0.14); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.35); }
        .badge-red    { background: rgba(239, 68, 68, 0.14); color: #F87171; border: 1px solid rgba(239, 68, 68, 0.35); }

        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
            background: rgba(11, 18, 34, 0.75);
            padding: 6px;
            border-radius: 12px;
            border: 1px solid var(--border-subtle);
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 8px;
            padding: 8px 18px;
            font-weight: 600;
            font-size: 0.84rem;
            color: #94A3B8;
            border: none;
            background: transparent;
        }
        .stTabs [aria-selected="true"] {
            background: linear-gradient(135deg, #172544 0%, #1E2E54 100%) !important;
            color: #F8FAFC !important;
            border: 1px solid rgba(56, 189, 248, 0.35) !important;
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
        }

        .lq-notice {
            background: linear-gradient(90deg, rgba(245, 158, 11, 0.12), rgba(16, 26, 48, 0.7));
            border-left: 3px solid #F59E0B;
            border-radius: 8px;
            padding: 10px 14px;
            font-size: 0.82rem;
            color: #FDE68A;
            margin: 8px 0 14px 0;
        }

        .lq-table-wrap {
            overflow-x: auto;
            border-radius: 12px;
            border: 1px solid var(--border-subtle);
            background: #0B1222;
            box-shadow: 0 8px 24px rgba(0,0,0,0.35);
            margin-bottom: 12px;
        }
        table.lq-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 0.82rem;
            font-family: 'JetBrains Mono', monospace;
        }
        table.lq-table thead tr {
            background: linear-gradient(180deg, #131F3A 0%, #0F1930 100%);
            border-bottom: 1px solid rgba(56, 189, 248, 0.25);
        }
        table.lq-table th {
            padding: 11px 12px;
            text-align: left;
            color: #94A3B8;
            font-family: 'Inter', sans-serif;
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            white-space: nowrap;
        }
        table.lq-table td {
            padding: 10px 12px;
            border-bottom: 1px solid rgba(148, 163, 184, 0.08);
            color: #E2E8F0;
            white-space: nowrap;
        }
        table.lq-table tbody tr:hover { background: rgba(56, 189, 248, 0.06); }
        table.lq-table tbody tr.row-target { background: rgba(16, 185, 129, 0.07); }
        table.lq-table tbody tr.row-sl { background: rgba(239, 68, 68, 0.07); }
        table.lq-table tbody tr.row-open { background: rgba(245, 158, 11, 0.06); }
        table.lq-table tbody tr.row-atm { background: rgba(56, 189, 248, 0.08); }

        .chip {
            display: inline-block;
            padding: 2px 8px;
            border-radius: 6px;
            font-size: 0.7rem;
            font-weight: 700;
            font-family: 'Inter', sans-serif;
            letter-spacing: 0.04em;
        }
        .chip-atm    { background: rgba(56, 189, 248, 0.18); color: #38BDF8; border: 1px solid rgba(56, 189, 248, 0.4); }
        .chip-itm    { background: rgba(168, 85, 247, 0.18); color: #C084FC; border: 1px solid rgba(168, 85, 247, 0.4); }
        .chip-otm    { background: rgba(148, 163, 184, 0.15); color: #CBD5E1; border: 1px solid rgba(148, 163, 184, 0.3); }
        .chip-ce     { background: rgba(16, 185, 129, 0.16); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.38); }
        .chip-pe     { background: rgba(239, 68, 68, 0.16); color: #F87171; border: 1px solid rgba(239, 68, 68, 0.38); }
        .chip-target { background: rgba(16, 185, 129, 0.22); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.45); }
        .chip-sl     { background: rgba(239, 68, 68, 0.22); color: #F87171; border: 1px solid rgba(239, 68, 68, 0.45); }
        .chip-open   { background: rgba(245, 158, 11, 0.22); color: #FBBF24; border: 1px solid rgba(245, 158, 11, 0.45); }
        .chip-mode   { background: rgba(56, 189, 248, 0.12); color: #7DD3FC; border: 1px solid rgba(56, 189, 248, 0.28); }
        .pnl-pos { color: #34D399; font-weight: 700; }
        .pnl-neg { color: #F87171; font-weight: 700; }
        .pnl-neu { color: #94A3B8; font-weight: 600; }

        .lq-welcome {
            background: linear-gradient(145deg, rgba(16, 26, 48, 0.85), rgba(9, 16, 30, 0.92));
            border: 1px solid rgba(56, 189, 248, 0.2);
            border-radius: 16px;
            padding: 36px 28px;
            text-align: center;
            margin-top: 20px;
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.4);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def get_market_status_ist() -> tuple[str, str, str]:
    now_ist = datetime.utcnow() + timedelta(hours=5, minutes=30)
    is_weekday = now_ist.weekday() < 5
    mins = now_ist.hour * 60 + now_ist.minute
    if is_weekday and (9 * 60 + 15) <= mins <= (15 * 60 + 30):
        return "MARKET LIVE", "green", "dot-green"
    if is_weekday and (9 * 60) <= mins < (9 * 60 + 15):
        return "PRE-OPEN", "yellow", "dot-yellow"
    return "MARKET CLOSED", "red", "dot-red"


def render_header(broker_connected: bool, index_choice: str, expiry_str: str, atm_str: str, atm_note: str, refresh_str: str):
    mkt_label, mkt_color, mkt_dot = get_market_status_ist()
    brk_label = "DHAN CONNECTED" if broker_connected else "CREDENTIALS READY"
    brk_color = "green" if broker_connected else "yellow"
    brk_dot = "dot-green" if broker_connected else "dot-yellow"

    st.markdown(
        f"""
        <div class="lq-header">
            <div class="lq-title-group">
                <p class="lq-title">LEO QUANTA <span class="bolt">⚡</span></p>
                <p class="lq-subtitle">LIVE DHANHQ MULTI-STRIKE SCANNER</p>
            </div>
            <div class="lq-status-grid">
                <span class="lq-pill {brk_color}"><span class="pulse-dot {brk_dot}"></span> {brk_label}</span>
                <span class="lq-pill {mkt_color}"><span class="pulse-dot {mkt_dot}"></span> {mkt_label}</span>
                <span class="lq-pill blue">INDEX: {index_choice}</span>
                <span class="lq-pill purple">EXP: {expiry_str}</span>
                <span class="lq-pill yellow">ATM: {atm_str}{atm_note}</span>
                <span class="lq-pill blue">UPD: {refresh_str}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_cards(total_entries: int, target_hits: int, sl_hits: int, active_trades: int, net_pnl: float, win_rate: float):
    pnl_cls = "kpi-green" if net_pnl >= 0 else "kpi-red"
    pnl_val_cls = "val-green" if net_pnl >= 0 else "val-red"
    pnl_sign = "+" if net_pnl > 0 else ""
    wr_cls = "val-purple" if win_rate >= 50 else "val-yellow"

    st.markdown(
        f"""
        <div class="kpi-grid">
            <div class="kpi-card kpi-blue">
                <div class="kpi-label"><span>Total Entries</span><span>📊</span></div>
                <div class="kpi-value val-blue">{total_entries}</div>
                <div class="kpi-sub">Filtered signals</div>
            </div>
            <div class="kpi-card kpi-green">
                <div class="kpi-label"><span>Target Hits</span><span>🎯</span></div>
                <div class="kpi-value val-green">{target_hits}</div>
                <div class="kpi-sub">Profit targets reached</div>
            </div>
            <div class="kpi-card kpi-red">
                <div class="kpi-label"><span>Stop Loss Hits</span><span>🛑</span></div>
                <div class="kpi-value val-red">{sl_hits}</div>
                <div class="kpi-sub">Protected exits</div>
            </div>
            <div class="kpi-card kpi-yellow">
                <div class="kpi-label"><span>Active Trades</span><span>⏳</span></div>
                <div class="kpi-value val-yellow">{active_trades}</div>
                <div class="kpi-sub">Open / EOD positions</div>
            </div>
            <div class="kpi-card {pnl_cls}">
                <div class="kpi-label"><span>Net P&amp;L</span><span>💰</span></div>
                <div class="kpi-value {pnl_val_cls}">{pnl_sign}₹{net_pnl:,.0f}</div>
                <div class="kpi-sub">Realized strategy P&amp;L</div>
            </div>
            <div class="kpi-card kpi-purple">
                <div class="kpi-label"><span>Win Rate</span><span>🏆</span></div>
                <div class="kpi-value {wr_cls}">{win_rate:.1f}%</div>
                <div class="kpi-sub">Target / (Target + SL)</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_strike_table_html(df: pd.DataFrame, price_min, price_max):
    range_col = f"In ₹{price_min}-{price_max}?"
    rows_html = []
    for _, r in df.iterrows():
        tag = str(r.get("Tag", ""))
        opt_type = str(r.get("Type", ""))
        in_rng = str(r.get(range_col, "—"))
        net_pnl = float(r.get("Net P&L (₹)", 0))
        row_cls = "row-atm" if tag == "ATM" else ("row-target" if net_pnl > 0 else ("row-sl" if net_pnl < 0 else ""))
        tag_cls = "chip-atm" if tag == "ATM" else ("chip-itm" if tag.startswith("ITM") else "chip-otm")
        type_cls = "chip-ce" if opt_type == "CE" else "chip-pe"
        pnl_cls = "pnl-pos" if net_pnl > 0 else ("pnl-neg" if net_pnl < 0 else "pnl-neu")
        pnl_str = f"+₹{net_pnl:,.0f}" if net_pnl > 0 else (f"-₹{abs(net_pnl):,.0f}" if net_pnl < 0 else "₹0")
        rows_html.append(
            f"<tr class='{row_cls}'>"
            f"<td><b>{r.get('Strike','')}</b></td>"
            f"<td><span class='chip {type_cls}'>{opt_type}</span></td>"
            f"<td><span class='chip {tag_cls}'>{tag}</span></td>"
            f"<td>₹{float(r.get('9:15 Price (₹)',0)):,.2f}</td>"
            f"<td>{in_rng}</td>"
            f"<td>{int(r.get('Entries',0))}</td>"
            f"<td class='val-green'><b>{int(r.get('Target Hit',0))}</b></td>"
            f"<td class='val-red'><b>{int(r.get('SL Hit',0))}</b></td>"
            f"<td class='{pnl_cls}'>{pnl_str}</td>"
            f"</tr>"
        )
    html = (
        "<div class='lq-table-wrap'><table class='lq-table'><thead><tr>"
        "<th>Strike</th><th>Type</th><th>Tag</th><th>9:15 Premium</th>"
        f"<th>{range_col}</th><th>Entries</th><th>Target Hits</th><th>SL Hits</th><th>Net P&amp;L</th>"
        "</tr></thead><tbody>" + "".join(rows_html) + "</tbody></table></div>"
    )
    st.markdown(html, unsafe_allow_html=True)


def render_trade_log_html(df: pd.DataFrame):
    rows_html = []
    for _, r in df.iterrows():
        status = str(r.get("Status", ""))
        opt_type = str(r.get("Type", ""))
        pnl = float(r.get("P&L (₹)", 0))
        if status == "TARGET HIT":
            row_cls, st_cls = "row-target", "chip-target"
        elif status == "SL HIT":
            row_cls, st_cls = "row-sl", "chip-sl"
        else:
            row_cls, st_cls = "row-open", "chip-open"
        type_cls = "chip-ce" if opt_type == "CE" else "chip-pe"
        pnl_cls = "pnl-pos" if pnl > 0 else ("pnl-neg" if pnl < 0 else "pnl-neu")
        pnl_str = f"+₹{pnl:,.0f}" if pnl > 0 else (f"-₹{abs(pnl):,.0f}" if pnl < 0 else "₹0")

        rows_html.append(
            f"<tr class='{row_cls}'>"
            f"<td><b>{r.get('Strike','')}</b></td>"
            f"<td><span class='chip {type_cls}'>{opt_type}</span></td>"
            f"<td><span class='chip chip-mode'>{r.get('Mode','')}</span></td>"
            f"<td>{r.get('Entry Time','')}</td>"
            f"<td>{r.get('Exit Time','')}</td>"
            f"<td>₹{float(r.get('Entry',0)):,.2f}</td>"
            f"<td class='val-red'>₹{float(r.get('SL',0)):,.2f}</td>"
            f"<td class='val-green'>₹{float(r.get('Target',0)):,.2f}</td>"
            f"<td>{int(r.get('Lots',0))}</td>"
            f"<td>{int(r.get('Qty',0))}</td>"
            f"<td><span class='chip {st_cls}'>{status}</span></td>"
            f"<td class='{pnl_cls}'>{pnl_str}</td>"
            f"</tr>"
        )
    html = (
        "<div class='lq-table-wrap'><table class='lq-table'><thead><tr>"
        "<th>Strike</th><th>Option</th><th>Strategy Mode</th><th>Entry Time</th><th>Exit Time</th>"
        "<th>Entry Price</th><th>Stop Loss</th><th>Target</th><th>Lots</th><th>Qty</th><th>Status</th><th>P&amp;L</th>"
        "</tr></thead><tbody>" + "".join(rows_html) + "</tbody></table></div>"
    )
    st.markdown(html, unsafe_allow_html=True)


def render_analytics_section(df_trades: pd.DataFrame, df_sum: pd.DataFrame):
    st.markdown(
        '<div class="lq-section-header">'
        '<span class="lq-section-title">📈 Analytics &amp; Performance Intelligence</span>'
        '<span class="lq-section-badge badge-purple">REAL DATA ONLY</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    if df_trades.empty and df_sum.empty:
        st.info("No trade or strike data available to chart for the current scan.")
        return

    if not HAS_PLOTLY:
        st.caption("Install `plotly` (`python -m pip install plotly`) for interactive charts. Showing built-in charts.")
        if not df_trades.empty:
            c1, c2 = st.columns(2)
            with c1:
                st.write("**Cumulative P&L**")
                st.line_chart(df_trades["P&L (₹)"].cumsum())
            with c2:
                st.write("**Strike-wise P&L**")
                st.bar_chart(df_sum.set_index("Strike")["Net P&L (₹)"])
        return

    dark_layout = dict(
        paper_bgcolor="rgba(11, 18, 34, 0.85)",
        plot_bgcolor="rgba(11, 18, 34, 0.85)",
        font=dict(color="#E2E8F0", family="Inter, sans-serif", size=12),
        margin=dict(l=40, r=20, t=42, b=36),
        xaxis=dict(gridcolor="rgba(148,163,184,0.1)", zerolinecolor="rgba(148,163,184,0.2)"),
        yaxis=dict(gridcolor="rgba(148,163,184,0.1)", zerolinecolor="rgba(148,163,184,0.2)"),
    )

    row1_c1, row1_c2, row1_c3 = st.columns(3)

    with row1_c1:
        ce_pnl = float(df_trades[df_trades["Type"] == "CE"]["P&L (₹)"].sum()) if not df_trades.empty else 0.0
        pe_pnl = float(df_trades[df_trades["Type"] == "PE"]["P&L (₹)"].sum()) if not df_trades.empty else 0.0
        fig1 = go.Figure(data=[
            go.Bar(
                x=["CALL (CE)", "PUT (PE)"],
                y=[ce_pnl, pe_pnl],
                marker_color=["#10B981", "#EF4444"],
                text=[f"₹{ce_pnl:,.0f}", f"₹{pe_pnl:,.0f}"],
                textposition="outside",
            )
        ])
        fig1.update_layout(title="CE vs PE Performance (₹)", height=290, showlegend=False, **dark_layout)
        st.plotly_chart(fig1, use_container_width=True)

    with row1_c2:
        t_cnt = int((df_trades["Status"] == "TARGET HIT").sum()) if not df_trades.empty else 0
        s_cnt = int((df_trades["Status"] == "SL HIT").sum()) if not df_trades.empty else 0
        o_cnt = int((df_trades["Status"] == "OPEN AT EOD").sum()) if not df_trades.empty else 0
        fig2 = go.Figure(data=[
            go.Pie(
                labels=["Target Hit", "SL Hit", "Active/Open"],
                values=[t_cnt, s_cnt, o_cnt],
                hole=0.58,
                marker=dict(colors=["#10B981", "#EF4444", "#F59E0B"]),
                textinfo="label+value",
            )
        ])
        fig2.update_layout(title="Target vs SL Distribution", height=290, showlegend=False, **dark_layout)
        st.plotly_chart(fig2, use_container_width=True)

    with row1_c3:
        if not df_sum.empty:
            s_colors = ["#10B981" if v >= 0 else "#EF4444" for v in df_sum["Net P&L (₹)"]]
            fig3 = go.Figure(data=[
                go.Bar(
                    x=df_sum["Strike"].str.replace("NIFTY ", "").str.replace("SENSEX ", ""),
                    y=df_sum["Net P&L (₹)"],
                    marker_color=s_colors,
                )
            ])
            fig3.update_layout(title="Strike-wise P&L (₹)", height=290, showlegend=False, **dark_layout)
            st.plotly_chart(fig3, use_container_width=True)

    if not df_trades.empty:
        row2_c1, row2_c2 = st.columns(2)
        with row2_c1:
            t_labels = [f"{i+1}. {r['Entry Time']}" for i, r in df_trades.iterrows()]
            t_colors = ["#10B981" if v > 0 else ("#EF4444" if v < 0 else "#F59E0B") for v in df_trades["P&L (₹)"]]
            fig4 = go.Figure(data=[
                go.Bar(
                    x=t_labels,
                    y=df_trades["P&L (₹)"],
                    marker_color=t_colors,
                    hovertext=df_trades["Strike"] + " (" + df_trades["Status"] + ")",
                )
            ])
            fig4.update_layout(title="Daily Trade-by-Trade Performance (₹)", height=300, showlegend=False, **dark_layout)
            st.plotly_chart(fig4, use_container_width=True)

        with row2_c2:
            cum_pnl = df_trades["P&L (₹)"].cumsum()
            line_color = "#10B981" if float(cum_pnl.iloc[-1]) >= 0 else "#EF4444"
            fill_color = "rgba(16, 185, 129, 0.16)" if float(cum_pnl.iloc[-1]) >= 0 else "rgba(239, 68, 68, 0.16)"
            fig5 = go.Figure(data=[
                go.Scatter(
                    x=df_trades["Entry Time"],
                    y=cum_pnl,
                    mode="lines+markers",
                    line=dict(color=line_color, width=3),
                    marker=dict(size=7, color="#38BDF8"),
                    fill="tozeroy",
                    fillcolor=fill_color,
                )
            ])
            fig5.update_layout(title="Cumulative P&L Curve (₹)", height=300, showlegend=False, **dark_layout)
            st.plotly_chart(fig5, use_container_width=True)


inject_terminal_css()

# =============================================================================
# 1. LEO QUANTA ENGINE (Exact Port of Your Pine Script v6 Rules)
# =============================================================================
def compute_pivots(prev_high: float, prev_low: float, prev_close: float) -> list[float]:
    p = (prev_high + prev_low + prev_close) / 3.0
    r1 = 2 * p - prev_low
    r2 = p + (prev_high - prev_low)
    s1 = 2 * p - prev_high
    s2 = p - (prev_high - prev_low)
    s3 = prev_low - 2 * (prev_high - p)
    mid_pdc = prev_close / 2.0
    return [p, r1, r2, s1, s2, s3, prev_close, mid_pdc]


def find_swept_pivot_above_low(low_val: float, pivots: list[float], max_sweep_depth: float):
    found = None
    best_dist = max_sweep_depth + 1.0
    for lvl in pivots:
        if lvl is not None and low_val < lvl:
            dist = lvl - low_val
            if dist <= max_sweep_depth and dist < best_dist:
                best_dist = dist
                found = lvl
    return found


def has_clean_clearance_above_pivot(low_val: float, pivots: list[float], min_buffer: float) -> bool:
    nearest_below = None
    for lvl in pivots:
        if lvl is not None and lvl <= low_val:
            nearest_below = lvl if nearest_below is None else max(nearest_below, lvl)
    return nearest_below is None or (low_val - nearest_below) >= min_buffer


def run_leo_quanta_on_strike(
    df: pd.DataFrame,
    strike_label: str,
    prev_high: float,
    prev_low: float,
    prev_close: float,
    lot_size: int = 65,
    risk_per_trade: float = 2500.0,
    target_amount: float = 10000.0,
    max_sl_pct: float = 10.0,
    max_sweep_depth: float = 15.0,
    pivot_reclaim_window: int = 8,
    min_buffer_above_pivot: float = 5.0,
    max_wait_candles: int = 4,
    cooldown_period: int = 5,
    sl_cooldown_pct: float = 5.0,
    enforce_cooldown_move_pct: float = 1.0,
    auto_hide_weak: bool = True,
    require_green: bool = True,
) -> list[dict]:
    pivots = compute_pivots(prev_high, prev_low, prev_close)

    day_low = None
    low_bar_high = None
    low_bar = None
    swept_pivot = None
    confirmed = False

    trade_active = False
    entry_count = 0
    cooldown_counter = 0
    sl_cooldown_level = None

    entry_level = None
    effective_sl = None
    target_price = None
    calc_lots = 0
    calc_qty = 0
    exact_risk = 0.0
    potential_profit = 0.0
    max_active_high = None
    entry_time = None
    entry_mode = ""
    trades = []

    for i, row in df.reset_index(drop=True).iterrows():
        o, h, l, c = float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"])
        ts = row["timestamp"]

        if entry_count > 0 and cooldown_counter > 0:
            cooldown_counter -= 1
        elif entry_count == 0:
            cooldown_counter = 0
            sl_cooldown_level = None

        if trade_active:
            max_active_high = max(max_active_high, h)
            if h >= target_price:
                trades.append({
                    "Strike": strike_label,
                    "Mode": entry_mode,
                    "Entry Time": entry_time,
                    "Exit Time": ts,
                    "Entry": round(entry_level, 2),
                    "SL": round(effective_sl, 2),
                    "Target": round(target_price, 2),
                    "Lots": calc_lots,
                    "Qty": calc_qty,
                    "Status": "TARGET HIT",
                    "P&L (₹)": round(potential_profit, 0),
                })
                trade_active = False
                cooldown_counter = cooldown_period
                max_active_high = None
            elif l < effective_sl:
                trade_active = False
                highest_move_pct = ((max_active_high - entry_level) / entry_level) * 100.0
                is_weak_hidden = auto_hide_weak and highest_move_pct < enforce_cooldown_move_pct
                if highest_move_pct >= enforce_cooldown_move_pct:
                    sl_cooldown_level = effective_sl * (1.0 - sl_cooldown_pct / 100.0)
                else:
                    sl_cooldown_level = None
                cooldown_counter = 0

                if is_weak_hidden:
                    entry_count = max(0, entry_count - 1)
                else:
                    trades.append({
                        "Strike": strike_label,
                        "Mode": entry_mode,
                        "Entry Time": entry_time,
                        "Exit Time": ts,
                        "Entry": round(entry_level, 2),
                        "SL": round(effective_sl, 2),
                        "Target": round(target_price, 2),
                        "Lots": calc_lots,
                        "Qty": calc_qty,
                        "Status": "SL HIT",
                        "P&L (₹)": -round(exact_risk, 0),
                    })

                if day_low is None or l < day_low:
                    day_low = l
                    low_bar_high = h
                    swept_pivot = find_swept_pivot_above_low(l, pivots, max_sweep_depth)
                    low_bar = i
                    confirmed = False
                else:
                    confirmed = True
                    low_bar_high = None

                entry_level = effective_sl = target_price = max_active_high = None

        if entry_count > 0 and sl_cooldown_level is not None and l <= sl_cooldown_level:
            sl_cooldown_level = None

        if not trade_active and (day_low is None or l < day_low):
            day_low = l
            low_bar_high = h
            swept_pivot = find_swept_pivot_above_low(l, pivots, max_sweep_depth)
            low_bar = i
            confirmed = False

        bars_since_low = (i - low_bar) if low_bar is not None else 0
        is_sweep = swept_pivot is not None
        active_wait_max = pivot_reclaim_window if is_sweep else max_wait_candles
        candle_color_ok = (not require_green) or (c > o)
        no_cooldown = (entry_count == 0) or (cooldown_counter == 0 and sl_cooldown_level is None)

        mode_a = is_sweep and (c > swept_pivot) and (h > swept_pivot)
        mode_b = (
            (not is_sweep)
            and has_clean_clearance_above_pivot(day_low, pivots, min_buffer_above_pivot)
            and (h > low_bar_high)
            if (day_low is not None and low_bar_high is not None)
            else False
        )

        if (
            not trade_active
            and not confirmed
            and day_low is not None
            and low_bar_high is not None
            and 1 <= bars_since_low <= active_wait_max
            and no_cooldown
            and l >= day_low
            and (mode_a or mode_b)
            and candle_color_ok
        ):
            confirmed = True
            trade_active = True
            entry_count += 1
            max_active_high = h
            entry_level = h
            entry_time = ts
            entry_mode = "Pivot Sweep (A)" if mode_a else "Direct Breakout (B)"

            pot_sl_pct = ((entry_level - day_low) / entry_level) * 100.0
            effective_sl = entry_level * (1.0 - max_sl_pct / 100.0) if pot_sl_pct > max_sl_pct else day_low
            risk_pts = entry_level - effective_sl

            if risk_pts > 0:
                calc_lots = max(1, int(round((risk_per_trade / risk_pts) / lot_size)))
                calc_qty = calc_lots * lot_size
                exact_risk = risk_pts * calc_qty
                target_price = entry_level + (target_amount / calc_qty)
                potential_profit = (target_price - entry_level) * calc_qty

        if not trade_active and not confirmed and day_low is not None and bars_since_low >= active_wait_max:
            confirmed = True
            low_bar_high = None
            if entry_count == 0:
                cooldown_counter = 0
                sl_cooldown_level = None

    if trade_active:
        trades.append({
            "Strike": strike_label,
            "Mode": entry_mode,
            "Entry Time": entry_time,
            "Exit Time": "EOD Open",
            "Entry": round(entry_level, 2),
            "SL": round(effective_sl, 2),
            "Target": round(target_price, 2),
            "Lots": calc_lots,
            "Qty": calc_qty,
            "Status": "OPEN AT EOD",
            "P&L (₹)": 0.0,
        })

    return trades


# =============================================================================
# 2. DHANHQ LIVE DATA & ORDER EXECUTION HELPERS
# =============================================================================
@st.cache_data(ttl=3600)
def load_dhan_scrip_master() -> pd.DataFrame:
    url = "https://images.dhan.co/api-data/api-scrip-master.csv"
    return pd.read_csv(url, low_memory=False)


def get_option_chain_instruments(scrip_df: pd.DataFrame, index_choice: str, scan_date):
    if index_choice == "NIFTY":
        sub = scrip_df[
            (scrip_df["SEM_EXM_EXCH_ID"] == "NSE")
            & (scrip_df["SEM_INSTRUMENT_NAME"] == "OPTIDX")
            & (scrip_df["SEM_TRADING_SYMBOL"].str.startswith("NIFTY-"))
        ].copy()
        exch_seg = "NSE_FNO"
    else:
        sub = scrip_df[
            (scrip_df["SEM_EXM_EXCH_ID"] == "BSE")
            & (scrip_df["SEM_INSTRUMENT_NAME"] == "OPTIDX")
            & (scrip_df["SEM_TRADING_SYMBOL"].str.startswith("SENSEX-"))
        ].copy()
        exch_seg = "BSE_FNO"

    sub["EXPIRY_DT"] = pd.to_datetime(sub["SEM_EXPIRY_DATE"], errors="coerce").dt.date
    sub = sub[sub["EXPIRY_DT"] >= scan_date]
    nearest_expiry = sub["EXPIRY_DT"].min()
    sub = sub[sub["EXPIRY_DT"] == nearest_expiry].copy()
    sub["STRIKE"] = pd.to_numeric(sub["SEM_STRIKE_PRICE"], errors="coerce")
    return sub, nearest_expiry, exch_seg


def fetch_intraday_1m(dhan: dhanhq, security_id: str, exch_seg: str, date_str: str) -> pd.DataFrame:
    next_day = (datetime.strptime(date_str, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
    time.sleep(0.25)
    res = dhan.intraday_minute_data(
        security_id=str(security_id),
        exchange_segment=exch_seg,
        instrument_type="OPTIDX",
        from_date=date_str,
        to_date=next_day,
    )
    if not res or res.get("status") != "success" or not res.get("data"):
        st.session_state["last_dhan_error"] = str(res)
        return pd.DataFrame()
    d = res["data"]
    if not d.get("open"):
        st.session_state["last_dhan_error"] = str(res)
        return pd.DataFrame()
    df = pd.DataFrame({
        "epoch": d["timestamp"],
        "open": d["open"],
        "high": d["high"],
        "low": d["low"],
        "close": d["close"],
    })
    df["dt"] = pd.to_datetime(df["epoch"], unit="s", utc=True).dt.tz_convert("Asia/Kolkata")
    df["timestamp"] = df["dt"].dt.strftime("%H:%M")
    return df[["timestamp", "open", "high", "low", "close"]]


def fetch_prev_day_ohlc(dhan: dhanhq, security_id: str, exch_seg: str, scan_date):
    from_d = (scan_date - timedelta(days=7)).strftime("%Y-%m-%d")
    to_d = (scan_date - timedelta(days=1)).strftime("%Y-%m-%d")
    time.sleep(0.2)
    res = dhan.historical_daily_data(
        security_id=str(security_id),
        exchange_segment=exch_seg,
        instrument_type="OPTIDX",
        from_date=from_d,
        to_date=to_d,
    )
    if not res or res.get("status") != "success" or not res.get("data"):
        return None
    d = res["data"]
    if not d.get("close"):
        return None
    return float(d["high"][-1]), float(d["low"][-1]), float(d["close"][-1])


def execute_scanner_entries(
    trades_df: pd.DataFrame,
    trading_mode: str,
    dhan: dhanhq | None,
    date_str: str,
    auto_sl_live: bool = True,
):
    if "paper_orders" not in st.session_state:
        st.session_state["paper_orders"] = []
    if "real_orders" not in st.session_state:
        st.session_state["real_orders"] = []
    if "executed_entry_keys" not in st.session_state:
        st.session_state["executed_entry_keys"] = set()

    placed_now = 0
    for _, row in trades_df.iterrows():
        key = f"{trading_mode}|{date_str}|{row['Strike']}|{row['Entry Time']}"
        if key in st.session_state["executed_entry_keys"]:
            continue

        order_time = datetime.now().strftime("%H:%M:%S")
        if trading_mode == "PAPER":
            st.session_state["paper_orders"].append({
                "Order ID": f"PPR-{len(st.session_state['paper_orders']) + 1:03d}",
                "Order Time": order_time,
                "Strike": row["Strike"],
                "Type": row["Type"],
                "Entry Time": row["Entry Time"],
                "Qty": int(row["Qty"]),
                "Entry": float(row["Entry"]),
                "SL": float(row["SL"]),
                "Target": float(row["Target"]),
                "Status": row["Status"],
                "P&L (₹)": float(row["P&L (₹)"]),
            })
            st.session_state["executed_entry_keys"].add(key)
            placed_now += 1
        elif trading_mode == "REAL" and dhan is not None:
            sec_id = str(row.get("Security ID", ""))
            exch_seg = str(row.get("Exchange Segment", "NSE_FNO"))
            qty = int(row["Qty"])
            corr_id = f"lq_{date_str.replace('-', '')}_{sec_id}_{row['Entry Time'].replace(':', '')}"[-30:]
            try:
                buy_resp = dhan.place_order(
                    security_id=sec_id,
                    exchange_segment=exch_seg,
                    transaction_type="BUY",
                    quantity=qty,
                    order_type="MARKET",
                    product_type="INTRADAY",
                    validity="DAY",
                    correlation_id=corr_id,
                )
                ok = isinstance(buy_resp, dict) and buy_resp.get("status") == "success"
                oid = (buy_resp.get("data") or {}).get("orderId", "-") if isinstance(buy_resp, dict) else "-"
                sl_oid = "-"
                if ok and auto_sl_live and oid != "-":
                    sl_trig = round(float(row["SL"]), 1)
                    sl_lim = round(max(0.05, sl_trig - 1.0), 1)
                    sl_resp = dhan.place_order(
                        security_id=sec_id,
                        exchange_segment=exch_seg,
                        transaction_type="SELL",
                        quantity=qty,
                        order_type="STOP_LOSS",
                        product_type="INTRADAY",
                        validity="DAY",
                        price=sl_lim,
                        trigger_price=sl_trig,
                        correlation_id=f"{corr_id[:26]}_sl",
                    )
                    if isinstance(sl_resp, dict) and sl_resp.get("status") == "success":
                        sl_oid = (sl_resp.get("data") or {}).get("orderId", "-")
                st.session_state["real_orders"].append({
                    "Order ID": oid,
                    "SL Order ID": sl_oid,
                    "Order Time": order_time,
                    "Strike": row["Strike"],
                    "Type": row["Type"],
                    "Qty": qty,
                    "Entry": float(row["Entry"]),
                    "SL": float(row["SL"]),
                    "Target": float(row["Target"]),
                    "Broker Status": "PLACED" if ok else f"REJECTED ({buy_resp})",
                    "Signal Status": row["Status"],
                    "P&L (₹)": float(row["P&L (₹)"]),
                })
                if ok:
                    st.session_state["executed_entry_keys"].add(key)
                placed_now += 1
            except Exception as e:
                st.session_state["real_orders"].append({
                    "Order ID": "-",
                    "SL Order ID": "-",
                    "Order Time": order_time,
                    "Strike": row["Strike"],
                    "Type": row["Type"],
                    "Qty": qty,
                    "Entry": float(row["Entry"]),
                    "SL": float(row["SL"]),
                    "Target": float(row["Target"]),
                    "Broker Status": f"ERROR ({e})",
                    "Signal Status": row["Status"],
                    "P&L (₹)": float(row["P&L (₹)"]),
                })
    return placed_now


# =============================================================================
# 3. COMPACT, COLLAPSIBLE SIDEBAR CONTROLS
# =============================================================================
with st.sidebar:
    st.markdown(
        """
        <div class="sidebar-brand">
            <div class="sidebar-brand-title">LEO QUANTA ⚡</div>
            <div class="sidebar-brand-sub">Institutional Terminal</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("🔑 DhanHQ Credentials", expanded=True):
        dhan_client_id = st.text_input("Dhan Client ID", type="password")
        dhan_access_token = st.text_input("Dhan Access Token", type="password")

    with st.expander("⚙️ Scanner & ATM Settings", expanded=True):
        index_choice = st.selectbox("Index", ["NIFTY", "SENSEX"])
        lot_size = 65 if index_choice == "NIFTY" else 20
        strike_step = 50 if index_choice == "NIFTY" else 100

        scan_date = st.date_input("Scan Date", value=datetime.today().date())
        atm_mode = st.radio(
            "ATM Strike Selection",
            ["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"],
            index=0,
        )
        manual_atm = st.number_input(
            "Manual ATM Strike (used only if Manual selected)",
            value=25700 if index_choice == "NIFTY" else 84500,
            step=strike_step,
        )

    with st.expander("🎯 9:15 AM Strike Price Filter", expanded=True):
        price_min = st.number_input("Min 9:15 Price (₹)", value=100, step=10)
        price_max = st.number_input("Max 9:15 Price (₹)", value=200, step=10)
        filter_only_range = st.checkbox(
            f"Show ONLY ₹{price_min}–₹{price_max} Strikes",
            value=True,
            help="When checked, all summary counts, CE/PE tables, and CSV downloads include only strikes whose 9:15 AM opening price is between Min and Max.",
        )
        num_otm_itm = st.slider("Strikes Each Side (ATM ± N)", 1, 10, 5)

    with st.expander("📐 LEO Quanta Rules", expanded=False):
        risk_per_trade = st.number_input("Risk Per Trade (₹)", value=2500, step=500)
        target_amount = st.number_input("Target Profit (₹)", value=10000, step=500)
        max_sweep_depth = st.number_input("Max Sweep Depth (pts)", value=15.0, step=1.0)
        min_buffer = st.number_input("Min Buffer Above Pivot (pts)", value=5.0, step=0.5)
        auto_hide_weak = st.checkbox("Auto-hide weak entries (<1% move)", value=True)

    with st.expander("⏱️ Same-Minute Entry Cap", expanded=False):
        enable_same_min_cap = st.checkbox(
            "Limit entries at the same minute (First-Come, First-Shown)",
            value=True,
            help="If multiple strikes trigger in the exact same minute (e.g. 09:25), only show the first N entries and hide the rest.",
        )
        max_entries_per_min = st.number_input(
            "Max Entries Per Same Minute",
            min_value=1,
            max_value=20,
            value=2,
            step=1,
        )

    with st.expander("🔄 Live Auto-Update", expanded=False):
        auto_refresh = st.checkbox("Auto-Update Every 1 Min", value=False, help="Automatically re-scans live DhanHQ data every 60 seconds.")
        refresh_interval_sec = st.number_input("Refresh Interval (seconds)", min_value=30, max_value=300, value=60, step=15)


# =============================================================================
# 4. MAIN TERMINAL DASHBOARD
# =============================================================================
now_ist_str = (datetime.utcnow() + timedelta(hours=5, minutes=30)).strftime("%H:%M:%S IST")
creds_ok = bool(dhan_client_id and dhan_access_token)

header_placeholder = st.empty()
with header_placeholder.container():
    render_header(
        broker_connected=creds_ok,
        index_choice=index_choice,
        expiry_str="PENDING",
        atm_str=str(int(manual_atm)) if atm_mode == "Manual" else "AUTO",
        atm_note="",
        refresh_str=now_ist_str,
    )

col_btn, col_info = st.columns([1.6, 3.4])
with col_btn:
    run_scan = st.button("🚀 Fetch Real Data & Scan Strikes", type="primary", use_container_width=True) or auto_refresh
with col_info:
    range_note = (
        f"FILTER ACTIVE: Only ₹{price_min}–₹{price_max} strikes at 9:15 AM"
        if filter_only_range
        else f"Showing all ATM ± {num_otm_itm} strikes (highlighting ₹{price_min}–₹{price_max})"
    )
    st.markdown(
        f"<div style='padding:10px 14px; border-radius:10px; background:rgba(16,26,48,0.65); "
        f"border:1px solid rgba(148,163,184,0.14); font-size:0.82rem; color:#CBD5E1;'>"
        f"Real intraday 1-min candles from DhanHQ &bull; <b>{index_choice}</b> (Lot: {lot_size}) &bull; "
        f"<b>ATM ± {num_otm_itm}</b> &bull; <span style='color:#38BDF8;font-weight:600;'>{range_note}</span>"
        f"</div>",
        unsafe_allow_html=True,
    )

if run_scan:
    if not dhan_client_id or not dhan_access_token:
        st.error("Please enter your **Dhan Client ID** and **Dhan Access Token** in the left sidebar.")
        st.stop()

    dhan_context = DhanContext(dhan_client_id.strip(), dhan_access_token.strip())
    dhan = dhanhq(dhan_context)
    date_str = scan_date.strftime("%Y-%m-%d")

    with st.spinner("Loading Dhan scrip master..."):
        scrip_df = load_dhan_scrip_master()
        opt_df, nearest_expiry, exch_seg = get_option_chain_instruments(scrip_df, index_choice, scan_date)

    spot_id = "13" if index_choice == "NIFTY" else "51"
    atm_source = "Manual"
    ref_price = None

    if atm_mode == "Auto (Previous Day Closing)":
        prev_from = (scan_date - timedelta(days=10)).strftime("%Y-%m-%d")
        prev_to = (scan_date - timedelta(days=1)).strftime("%Y-%m-%d")
        prev_spot_res = dhan.historical_daily_data(
            security_id=spot_id,
            exchange_segment="IDX_I",
            instrument_type="INDEX",
            from_date=prev_from,
            to_date=prev_to,
        )
        if prev_spot_res.get("status") == "success" and prev_spot_res.get("data", {}).get("close"):
            ref_price = float(prev_spot_res["data"]["close"][-1])
            atm_strike = int(round(ref_price / strike_step) * strike_step)
            atm_source = f"Prev Close {ref_price:.2f}"
        else:
            st.warning(
                f"Could not auto-fetch previous day closing price for {index_choice} "
                f"(weekend/holiday or DH-907). Using Manual ATM Strike ({int(manual_atm)}) from sidebar."
            )
            atm_strike = int(manual_atm)
            atm_source = "Manual Fallback"
    elif atm_mode == "Auto (9:15 AM Spot Open)":
        next_day = (scan_date + timedelta(days=1)).strftime("%Y-%m-%d")
        spot_res = dhan.intraday_minute_data(
            security_id=spot_id,
            exchange_segment="IDX_I",
            instrument_type="INDEX",
            from_date=date_str,
            to_date=next_day,
        )
        if spot_res.get("status") == "success" and spot_res.get("data", {}).get("open"):
            ref_price = float(spot_res["data"]["open"][0])
            atm_strike = int(round(ref_price / strike_step) * strike_step)
            atm_source = f"9:15 Open {ref_price:.2f}"
        else:
            st.warning(
                f"Could not auto-fetch 9:15 AM spot open for {index_choice} "
                f"(weekend/holiday or no intraday data). Using Manual ATM Strike ({int(manual_atm)}) from sidebar."
            )
            atm_strike = int(manual_atm)
            atm_source = "Manual Fallback"
    else:
        atm_strike = int(manual_atm)
        atm_source = "Manual"

    now_ist_str = (datetime.utcnow() + timedelta(hours=5, minutes=30)).strftime("%H:%M:%S IST")
    with header_placeholder.container():
        render_header(
            broker_connected=True,
            index_choice=index_choice,
            expiry_str=str(nearest_expiry),
            atm_str=str(atm_strike),
            atm_note=f" ({atm_source})",
            refresh_str=now_ist_str,
        )

    strikes = [atm_strike + i * strike_step for i in range(-num_otm_itm, num_otm_itm + 1)]
    all_trades = []
    strike_summary = []

    progress = st.progress(0)
    total_steps = len(strikes) * 2
    step = 0

    for s in strikes:
        for opt_type in ["CE", "PE"]:
            step += 1
            progress.progress(step / total_steps)

            row_match = opt_df[(opt_df["STRIKE"] == float(s)) & (opt_df["SEM_OPTION_TYPE"] == opt_type)]
            if row_match.empty:
                continue

            sec_id = str(row_match.iloc[0]["SEM_SMST_SECURITY_ID"])
            label = f"{index_choice} {s} {opt_type}"

            df_intraday = fetch_intraday_1m(dhan, sec_id, exch_seg, date_str)
            if df_intraday.empty:
                continue

            open_915 = float(df_intraday.iloc[0]["open"])
            in_range = price_min <= open_915 <= price_max

            if filter_only_range and not in_range:
                continue

            prev_ohlc = fetch_prev_day_ohlc(dhan, sec_id, exch_seg, scan_date)
            if prev_ohlc is None:
                p_high = float(df_intraday.iloc[0]["high"])
                p_low = float(df_intraday.iloc[0]["low"])
                p_close = open_915
            else:
                p_high, p_low, p_close = prev_ohlc

            trades = run_leo_quanta_on_strike(
                df=df_intraday,
                strike_label=label,
                prev_high=p_high,
                prev_low=p_low,
                prev_close=p_close,
                lot_size=lot_size,
                risk_per_trade=risk_per_trade,
                target_amount=target_amount,
                max_sweep_depth=max_sweep_depth,
                min_buffer_above_pivot=min_buffer,
                auto_hide_weak=auto_hide_weak,
            )

            t_hits = sum(1 for t in trades if t["Status"] == "TARGET HIT")
            sl_hits = sum(1 for t in trades if t["Status"] == "SL HIT")
            strike_pnl = sum(t["P&L (₹)"] for t in trades)

            moneyness = (s - atm_strike) if opt_type == "CE" else (atm_strike - s)
            tag = "ATM" if s == atm_strike else (f"ITM {abs(s-atm_strike)//strike_step}" if moneyness < 0 else f"OTM {abs(s-atm_strike)//strike_step}")

            strike_summary.append({
                "Strike": label,
                "Type": opt_type,
                "Tag": tag,
                "9:15 Price (₹)": round(open_915, 2),
                f"In ₹{price_min}-{price_max}?": "✅ YES" if in_range else "—",
                "Entries": len(trades),
                "Target Hit": t_hits,
                "SL Hit": sl_hits,
                "Net P&L (₹)": strike_pnl,
            })
            for t in trades:
                t["Type"] = opt_type
                t["Tag"] = tag
                t["Security ID"] = sec_id
                t["Exchange Segment"] = exch_seg
                t["9:15 Price (₹)"] = round(open_915, 2)
                t["In Range"] = "YES" if in_range else "NO"
                all_trades.append(t)

    progress.empty()

    if strike_summary:
        df_sum = pd.DataFrame(strike_summary)
        df_trades = pd.DataFrame(all_trades)

        hidden_same_min = 0
        if not df_trades.empty:
            df_trades = df_trades.sort_values(by=["Entry Time", "Strike"], ascending=[True, True]).reset_index(drop=True)
            if enable_same_min_cap:
                before_cnt = len(df_trades)
                df_trades = df_trades.groupby("Entry Time", sort=False).head(int(max_entries_per_min)).reset_index(drop=True)
                hidden_same_min = before_cnt - len(df_trades)
            df_ce_trades = df_trades[df_trades["Type"] == "CE"].sort_values(by=["Entry Time", "Strike"]).reset_index(drop=True)
            df_pe_trades = df_trades[df_trades["Type"] == "PE"].sort_values(by=["Entry Time", "Strike"]).reset_index(drop=True)
        else:
            df_ce_trades = pd.DataFrame()
            df_pe_trades = pd.DataFrame()

        df_ce_sum = df_sum[df_sum["Type"] == "CE"].reset_index(drop=True)
        df_pe_sum = df_sum[df_sum["Type"] == "PE"].reset_index(drop=True)

        shown_entries = len(df_trades)
        shown_t_hits = int((df_trades["Status"] == "TARGET HIT").sum()) if not df_trades.empty else 0
        shown_sl_hits = int((df_trades["Status"] == "SL HIT").sum()) if not df_trades.empty else 0
        shown_active = int((df_trades["Status"] == "OPEN AT EOD").sum()) if not df_trades.empty else 0
        shown_pnl = float(df_trades["P&L (₹)"].sum()) if not df_trades.empty else 0.0
        closed_cnt = shown_t_hits + shown_sl_hits
        win_rate = (shown_t_hits / closed_cnt * 100.0) if closed_cnt > 0 else 0.0

        render_kpi_cards(shown_entries, shown_t_hits, shown_sl_hits, shown_active, shown_pnl, win_rate)

        if enable_same_min_cap and hidden_same_min > 0:
            st.markdown(
                f"<div class='lq-notice'>⏱️ <b>Same-Minute Cap Active:</b> Kept first <b>{int(max_entries_per_min)}</b> "
                f"entries per minute (<b>{hidden_same_min}</b> extra same-minute entries hidden).</div>",
                unsafe_allow_html=True,
            )

        # 1. Strike-by-Strike Scanner (CE / PE / ALL STRIKES)
        st.markdown(
            '<div class="lq-section-header">'
            '<span class="lq-section-title">🎯 Strike Scanner</span>'
            '<span class="lq-section-badge badge-blue">STRIKE-BY-STRIKE</span>'
            '</div>',
            unsafe_allow_html=True,
        )
        sum_tab_ce, sum_tab_pe, sum_tab_all = st.tabs([
            f"🟢 CALL (CE) ({len(df_ce_sum)})",
            f"🔴 PUT (PE) ({len(df_pe_sum)})",
            f"📊 ALL STRIKES ({len(df_sum)})",
        ])
        with sum_tab_ce:
            if not df_ce_sum.empty:
                render_strike_table_html(df_ce_sum, price_min, price_max)
            else:
                st.info(f"No CE strikes matched the ₹{price_min}–₹{price_max} range at 9:15 AM.")
        with sum_tab_pe:
            if not df_pe_sum.empty:
                render_strike_table_html(df_pe_sum, price_min, price_max)
            else:
                st.info(f"No PE strikes matched the ₹{price_min}–₹{price_max} range at 9:15 AM.")
        with sum_tab_all:
            if not df_sum.empty:
                render_strike_table_html(df_sum, price_min, price_max)
            else:
                st.info(f"No strikes matched the ₹{price_min}–₹{price_max} range at 9:15 AM.")

        # 2. Execution & Order Book (Paper & Real)
        st.markdown(
            '<div class="lq-section-header">'
            '<span class="lq-section-title">⚡ Execution &amp; Order Book (All Scanner Entries)</span>'
            '<span class="lq-section-badge badge-green">PAPER &amp; REAL</span>'
            '</div>',
            unsafe_allow_html=True,
        )

        exec_c1, exec_c2, exec_c3 = st.columns([1.6, 1.6, 2.0])
        with exec_c1:
            paper_btn = st.button("📝 PAPER TRADING: Buy Every Entry", use_container_width=True)
        with exec_c2:
            real_btn = st.button("💰 REAL TRADING: Buy Every Entry", use_container_width=True)
        with exec_c3:
            auto_sl_live = st.checkbox("Auto-place SL order on Real Trading", value=True)

        if paper_btn and not df_trades.empty:
            cnt = execute_scanner_entries(df_trades, "PAPER", dhan, date_str, auto_sl_live)
            st.success(f"Paper Trading: Recorded **{cnt}** new scanner entries (waiting for SL/Target).")
        elif real_btn and not df_trades.empty:
            cnt = execute_scanner_entries(df_trades, "REAL", dhan, date_str, auto_sl_live)
            st.warning(f"Real Trading: Sent **{cnt}** new live order(s) to DhanHQ. Check Broker Order Book below.")

        ob_tab_paper, ob_tab_real, ob_tab_broker = st.tabs([
            "📝 Paper Order Book & Day P&L",
            "💰 Real Execution Log & Day P&L",
            "📘 Live Dhan Order Book",
        ])

        with ob_tab_paper:
            p_orders = st.session_state.get("paper_orders", [])
            if p_orders:
                p_df = pd.DataFrame(p_orders)
                day_pnl = float(p_df["P&L (₹)"].sum())
                pm1, pm2, pm3, pm4 = st.columns(4)
                pm1.metric("Paper Orders", len(p_df))
                pm2.metric("Target Hits", int((p_df["Status"] == "TARGET HIT").sum()))
                pm3.metric("SL Hits", int((p_df["Status"] == "SL HIT").sum()))
                pm4.metric("Paper Day P&L", f"₹{day_pnl:,.0f}")
                st.dataframe(p_df, use_container_width=True, hide_index=True)
            else:
                st.info("Click **PAPER TRADING: Buy Every Entry** above to simulate every entry given by the scanner.")

        with ob_tab_real:
            r_orders = st.session_state.get("real_orders", [])
            if r_orders:
                r_df = pd.DataFrame(r_orders)
                r_day_pnl = float(r_df["P&L (₹)"].sum())
                rm1, rm2, rm3 = st.columns(3)
                rm1.metric("Real Orders Attempted", len(r_df))
                rm2.metric("Signal Hits (Tgt / SL)", f"{int((r_df['Signal Status']=='TARGET HIT').sum())} / {int((r_df['Signal Status']=='SL HIT').sum())}")
                rm3.metric("Signal Day P&L", f"₹{r_day_pnl:,.0f}")
                st.dataframe(r_df, use_container_width=True, hide_index=True)
            else:
                st.info("Click **REAL TRADING: Buy Every Entry** above to place live BUY orders on DhanHQ.")

        with ob_tab_broker:
            try:
                live_ob = dhan.get_order_list()
                if isinstance(live_ob, dict) and live_ob.get("status") == "success" and live_ob.get("data"):
                    st.dataframe(pd.DataFrame(live_ob["data"]), use_container_width=True, hide_index=True)
                else:
                    st.info("No live orders found in DhanHQ Order Book for today.")
            except Exception as e:
                st.warning(f"Could not fetch live DhanHQ Order Book: {e}")

        # 3. Trade Log
        st.markdown(
            '<div class="lq-section-header">'
            '<span class="lq-section-title">📜 LEO Quanta Trade Log</span>'
            '<span class="lq-section-badge badge-green">CHRONOLOGICAL ORDER</span>'
            '</div>',
            unsafe_allow_html=True,
        )
        tab_ce, tab_pe, tab_all = st.tabs([
            f"🟢 CE Entries ({len(df_ce_trades)})",
            f"🔴 PE Entries ({len(df_pe_trades)})",
            f"📊 All Combined ({len(df_trades)})",
        ])

        with tab_ce:
            if not df_ce_trades.empty:
                render_trade_log_html(df_ce_trades)
                st.download_button(
                    "📥 Download CE Trade Log (CSV)",
                    df_ce_trades.to_csv(index=False).encode("utf-8"),
                    f"leo_quanta_CE_{index_choice}_{price_min}-{price_max}_{date_str}.csv",
                    "text/csv",
                )
            else:
                st.info("No CE entries triggered in this strike range.")

        with tab_pe:
            if not df_pe_trades.empty:
                render_trade_log_html(df_pe_trades)
                st.download_button(
                    "📥 Download PE Trade Log (CSV)",
                    df_pe_trades.to_csv(index=False).encode("utf-8"),
                    f"leo_quanta_PE_{index_choice}_{price_min}-{price_max}_{date_str}.csv",
                    "text/csv",
                )
            else:
                st.info("No PE entries triggered in this strike range.")

        with tab_all:
            if not df_trades.empty:
                render_trade_log_html(df_trades)
                st.download_button(
                    "📥 Download All Trades (CSV)",
                    df_trades.to_csv(index=False).encode("utf-8"),
                    f"leo_quanta_ALL_{index_choice}_{price_min}-{price_max}_{date_str}.csv",
                    "text/csv",
                )
            else:
                st.info("No LEO Quanta entries triggered across the filtered strikes for this date.")

        # 4. Analytics Section
        render_analytics_section(df_trades, df_sum)

    else:
        err_msg = st.session_state.get("last_dhan_error", "")
        if err_msg:
            st.warning(f"No intraday data returned from DhanHQ.\n\nExact API response: `{err_msg}`")
        else:
            st.info(f"No strikes had a 9:15 AM opening price between ₹{price_min} and ₹{price_max}. Try widening the Min/Max price range or increasing ATM ± N strikes.")

    if auto_refresh:
        now_ist = (datetime.utcnow() + timedelta(hours=5, minutes=30)).strftime("%H:%M:%S")
        st.caption(f"🟢 Live Auto-Update ON — Last scan: **{now_ist} IST** | Next refresh in **{int(refresh_interval_sec)}s**...")
        time.sleep(int(refresh_interval_sec))
        st.rerun()
else:
    st.markdown(
        """
        <div class="lq-welcome">
            <h3 style="color:#F8FAFC; margin:0 0 8px 0; font-weight:700;">Institutional Terminal Ready</h3>
            <p style="color:#94A3B8; font-size:0.9rem; max-width:560px; margin:0 auto;">
                Enter your <b>Dhan Client ID</b> and <b>Access Token</b> in the left sidebar, confirm your strike range and ATM mode, then click
                <b style="color:#38BDF8;">🚀 Fetch Real Data &amp; Scan Strikes</b> to load live multi-strike signals, Paper/Real Trading order execution, and analytics.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
