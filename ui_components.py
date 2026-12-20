import pandas as pd
import streamlit as st


def inject_theme():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap');
        :root { --bg-primary: #060B16; --border-subtle: rgba(148, 163, 184, 0.14); --text-primary: #F1F5F9; }
        html, body, [class*="css"] { font-family: 'Inter', sans-serif; background-color: var(--bg-primary); color: var(--text-primary); }
        .stApp { background: linear-gradient(180deg, #060B16 0%, #09101E 100%); }
        #MainMenu, footer, .stDeployButton, [data-testid="stDeployButton"], [data-testid="stAppDeployButton"], [data-testid="stToolbarActions"], [data-testid="stMainMenu"], [data-testid="stDecoration"] { visibility: hidden !important; display: none !important; }
        header[data-testid="stHeader"] { background: transparent !important; border-bottom: none !important; height: 1.8rem !important; }
        .block-container { padding-top: 0.9rem; padding-bottom: 2rem; max-width: 100%; }
        section[data-testid="stSidebar"] { background: #070C17; border-right: 1px solid var(--border-subtle); }
        .sidebar-brand { padding: 12px 14px; border-radius: 12px; text-align: center; margin-bottom: 14px; background: #0F1A30; border: 1px solid rgba(56, 189, 248, 0.25); }
        .sidebar-brand-title { font-size: 1.15rem; font-weight: 800; letter-spacing: 0.08em; color: #F8FAFC; }
        .sidebar-brand-sub { font-size: 0.68rem; color: #38BDF8; letter-spacing: 0.14em; text-transform: uppercase; font-weight: 600; }
        .lq-header { background: linear-gradient(135deg, #0D162B 0%, #111D38 60%, #161436 100%); border: 1px solid rgba(56, 189, 248, 0.22); border-radius: 14px; padding: 14px 20px; margin-bottom: 12px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; }
        .lq-title { font-size: 1.6rem; font-weight: 800; color: #F8FAFC; margin: 0; }
        .lq-subtitle { font-size: 0.7rem; font-weight: 600; letter-spacing: 0.16em; color: #38BDF8; text-transform: uppercase; margin: 0; }
        .lq-pill { display: inline-flex; align-items: center; gap: 6px; padding: 5px 11px; border-radius: 999px; font-size: 0.72rem; font-weight: 600; font-family: 'JetBrains Mono', monospace; background: rgba(6, 11, 22, 0.75); border: 1px solid rgba(148, 163, 184, 0.2); color: #E2E8F0; margin-left: 6px; }
        .lq-pill.green { border-color: rgba(16, 185, 129, 0.45); color: #34D399; background: rgba(16, 185, 129, 0.1); }
        .lq-pill.red   { border-color: rgba(239, 68, 68, 0.45); color: #F87171; background: rgba(239, 68, 68, 0.1); }
        .lq-pill.blue  { border-color: rgba(56, 189, 248, 0.45); color: #38BDF8; background: rgba(56, 189, 248, 0.1); }
        .lq-pill.yellow{ border-color: rgba(245, 158, 11, 0.45); color: #FBBF24; background: rgba(245, 158, 11, 0.1); }
        .mode-card { border-radius: 12px; padding: 12px 16px; border: 1px solid var(--border-subtle); background: rgba(16, 26, 48, 0.7); margin-bottom: 6px; }
        .mode-card.paper-active { border-color: rgba(56, 189, 248, 0.75); background: rgba(2, 132, 199, 0.18); }
        .mode-card.real-active  { border-color: rgba(16, 185, 129, 0.75); background: rgba(5, 150, 105, 0.2); }
        .cap-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin: 10px 0 14px 0; }
        .cap-card { border-radius: 12px; padding: 11px 15px; background: #0D1B33; border: 1px solid rgba(56, 189, 248, 0.22); }
        .cap-label { font-size: 0.66rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: #94A3B8; }
        .cap-value { font-size: 1.35rem; font-weight: 800; font-family: 'JetBrains Mono', monospace; color: #34D399; margin-top: 3px; }
        .kpi-grid { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 10px; margin-bottom: 14px; }
        @media (max-width: 1100px) { .kpi-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
        .kpi-card { border-radius: 12px; padding: 12px 14px; border: 1px solid var(--border-subtle); background: #0D1B33; }
        .kpi-label { font-size: 0.66rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: #94A3B8; margin-bottom: 5px; }
        .kpi-value { font-size: 1.35rem; font-weight: 800; font-family: 'JetBrains Mono', monospace; }
        .val-green { color: #34D399; } .val-red { color: #F87171; } .val-blue { color: #38BDF8; } .val-yellow { color: #FBBF24; } .val-purple { color: #C084FC; }
        .lq-section-header { display: flex; align-items: center; gap: 10px; margin: 16px 0 8px 0; padding-bottom: 6px; border-bottom: 1px solid var(--border-subtle); }
        .lq-section-title { font-size: 0.96rem; font-weight: 700; letter-spacing: 0.04em; color: #F1F5F9; text-transform: uppercase; }
        .lq-section-badge { font-size: 0.65rem; font-weight: 700; padding: 2px 8px; border-radius: 999px; letter-spacing: 0.08em; text-transform: uppercase; }
        .badge-blue { background: rgba(56, 189, 248, 0.14); color: #38BDF8; border: 1px solid rgba(56, 189, 248, 0.35); }
        .badge-green { background: rgba(16, 185, 129, 0.14); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.35); }
        .badge-purple { background: rgba(168, 85, 247, 0.14); color: #C084FC; border: 1px solid rgba(168, 85, 247, 0.35); }
        .lq-table-wrap { overflow-x: auto; border-radius: 10px; border: 1px solid var(--border-subtle); background: #0B1222; margin-bottom: 12px; }
        table.lq-table { width: 100%; border-collapse: collapse; font-size: 0.79rem; font-family: 'JetBrains Mono', monospace; }
        table.lq-table thead tr { background: #131F3A; border-bottom: 1px solid rgba(56, 189, 248, 0.25); }
        table.lq-table th { padding: 9px 10px; text-align: left; color: #94A3B8; font-family: 'Inter', sans-serif; font-size: 0.68rem; font-weight: 700; text-transform: uppercase; }
        table.lq-table td { padding: 8px 10px; border-bottom: 1px solid rgba(148, 163, 184, 0.08); color: #E2E8F0; white-space: nowrap; }
        table.lq-table tbody tr.row-target { background: rgba(16, 185, 129, 0.08); }
        table.lq-table tbody tr.row-sl { background: rgba(239, 68, 68, 0.08); }
        table.lq-table tbody tr.row-open { background: rgba(245, 158, 11, 0.07); }
        .chip { display: inline-block; padding: 2px 7px; border-radius: 6px; font-size: 0.66rem; font-weight: 700; }
        .chip-ce { background: rgba(16, 185, 129, 0.16); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.38); }
        .chip-pe { background: rgba(239, 68, 68, 0.16); color: #F87171; border: 1px solid rgba(239, 68, 68, 0.38); }
        .chip-atm { background: rgba(56, 189, 248, 0.18); color: #38BDF8; border: 1px solid rgba(56, 189, 248, 0.4); }
        .chip-itm { background: rgba(168, 85, 247, 0.18); color: #C084FC; border: 1px solid rgba(168, 85, 247, 0.4); }
        .chip-otm { background: rgba(148, 163, 184, 0.15); color: #CBD5E1; border: 1px solid rgba(148, 163, 184, 0.3); }
        .chip-target { background: rgba(16, 185, 129, 0.22); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.45); }
        .chip-sl { background: rgba(239, 68, 68, 0.22); color: #F87171; border: 1px solid rgba(239, 68, 68, 0.45); }
        .chip-open { background: rgba(245, 158, 11, 0.22); color: #FBBF24; border: 1px solid rgba(245, 158, 11, 0.45); }
        .pnl-pos { color: #34D399; font-weight: 700; } .pnl-neg { color: #F87171; font-weight: 700; } .pnl-neu { color: #94A3B8; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_strike_table_html(df: pd.DataFrame, price_min, price_max):
    range_col = f"In ₹{price_min}-{price_max}?"
    rows = []
    for _, r in df.iterrows():
        tag, opt_type = str(r.get("Tag", "")), str(r.get("Type", ""))
        pnl = float(r.get("Net P&L (₹)", 0))
        tag_cls = "chip-atm" if tag == "ATM" else ("chip-itm" if tag.startswith("ITM") else "chip-otm")
        type_cls = "chip-ce" if opt_type == "CE" else "chip-pe"
        pnl_cls = "pnl-pos" if pnl > 0 else ("pnl-neg" if pnl < 0 else "pnl-neu")
        pnl_str = f"+₹{pnl:,.0f}" if pnl > 0 else (f"-₹{abs(pnl):,.0f}" if pnl < 0 else "₹0")
        rows.append(
            f"<tr><td><b>{r.get('Strike','')}</b></td><td><span class='chip {type_cls}'>{opt_type}</span></td>"
            f"<td><span class='chip {tag_cls}'>{tag}</span></td><td>₹{float(r.get('9:15 Price (₹)',0)):,.2f}</td>"
            f"<td>{r.get(range_col,'—')}</td><td>{int(r.get('Entries',0))}</td>"
            f"<td class='val-green'><b>{int(r.get('Target Hit',0))}</b></td>"
            f"<td class='val-red'><b>{int(r.get('SL Hit',0))}</b></td>"
            f"<td class='{pnl_cls}'>{pnl_str}</td></tr>"
        )
    st.markdown(
        f"<div class='lq-table-wrap'><table class='lq-table'><thead><tr>"
        f"<th>Strike</th><th>Type</th><th>Tag</th><th>9:15 Price</th><th>{range_col}</th>"
        f"<th>Entries</th><th>Target</th><th>SL</th><th>Net P&amp;L</th></tr></thead><tbody>"
        + "".join(rows) + "</tbody></table></div>",
        unsafe_allow_html=True,
    )


def render_trade_log_html(df: pd.DataFrame):
    rows = []
    for _, r in df.iterrows():
        status, opt_type = str(r.get("Status", "")), str(r.get("Type", ""))
        pnl = float(r.get("P&L (₹)", 0))
        row_cls, st_cls = (
            ("row-target", "chip-target") if status == "TARGET HIT"
            else (("row-sl", "chip-sl") if status == "SL HIT" else ("row-open", "chip-open"))
        )
        type_cls = "chip-ce" if opt_type == "CE" else "chip-pe"
        pnl_cls = "pnl-pos" if pnl > 0 else ("pnl-neg" if pnl < 0 else "pnl-neu")
        pnl_str = f"+₹{pnl:,.0f}" if pnl > 0 else (f"-₹{abs(pnl):,.0f}" if pnl < 0 else "₹0")
        rows.append(
            f"<tr class='{row_cls}'><td><b>{r.get('Strike','')}</b></td><td><span class='chip {type_cls}'>{opt_type}</span></td>"
            f"<td>{r.get('Mode','')}</td><td>{r.get('Entry Time','')}</td><td>{r.get('Exit Time','')}</td>"
            f"<td>₹{float(r.get('Entry',0)):,.2f}</td><td class='val-red'>₹{float(r.get('SL',0)):,.2f}</td>"
            f"<td class='val-green'>₹{float(r.get('Target',0)):,.2f}</td><td>{int(r.get('Lots',0))}</td>"
            f"<td>{int(r.get('Qty',0))}</td><td><span class='chip {st_cls}'>{status}</span></td>"
            f"<td class='{pnl_cls}'>{pnl_str}</td></tr>"
        )
    st.markdown(
        "<div class='lq-table-wrap'><table class='lq-table'><thead><tr>"
        "<th>Strike</th><th>Opt</th><th>Mode</th><th>Entry Time</th><th>Exit Time</th>"
        "<th>Entry</th><th>SL</th><th>Target</th><th>Lots</th><th>Qty</th><th>Status</th><th>P&amp;L</th>"
        "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>",
        unsafe_allow_html=True,
    )
