import pandas as pd
import streamlit as st


def inject_v2_theme(theme_mode: str = "Day Mode"):
    """Injects institutional fintech CSS with Day Mode (#F4F7FC) as default and Night Mode toggle."""
    is_day = theme_mode == "Day Mode"

    if is_day:
        bg_app = "#F4F7FC"
        bg_card = "#FFFFFF"
        bg_sidebar = "#FFFFFF"
        bg_table_head = "#F1F5F9"
        bg_row_hover = "#F8FAFC"
        text_primary = "#0F172A"      # Dark navy
        text_secondary = "#475569"
        text_muted = "#64748B"
        border_color = "#E2E8F0"      # Light grey
        shadow_card = "0 2px 10px rgba(15, 23, 42, 0.05)"
        header_bg = "linear-gradient(135deg, #FFFFFF 0%, #EEF4FF 100%)"
        pill_bg = "#F1F5F9"
    else:
        bg_app = "#0B1120"
        bg_card = "#111A2E"
        bg_sidebar = "#0D1526"
        bg_table_head = "#16223A"
        bg_row_hover = "#1A2945"
        text_primary = "#F1F5F9"
        text_secondary = "#CBD5E1"
        text_muted = "#94A3B8"
        border_color = "rgba(148, 163, 184, 0.16)"
        shadow_card = "0 4px 16px rgba(0, 0, 0, 0.28)"
        header_bg = "linear-gradient(135deg, #0F1A30 0%, #162340 100%)"
        pill_bg = "rgba(15, 23, 42, 0.7)"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600;700&display=swap');

        :root {{
            --bg-app: {bg_app};
            --bg-card: {bg_card};
            --bg-sidebar: {bg_sidebar};
            --bg-table-head: {bg_table_head};
            --bg-row-hover: {bg_row_hover};
            --text-primary: {text_primary};
            --text-secondary: {text_secondary};
            --text-muted: {text_muted};
            --border-color: {border_color};
            --shadow-card: {shadow_card};
            --blue: #2563EB;
            --green: #059669;
            --red: #DC2626;
            --orange: #D97706;
            --purple: #7C3AED;
        }}

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background-color: var(--bg-app) !important;
            color: var(--text-primary) !important;
        }}
        .stApp {{ background-color: var(--bg-app) !important; }}

        #MainMenu, footer, .stDeployButton, [data-testid="stDeployButton"],
        [data-testid="stToolbarActions"], [data-testid="stDecoration"] {{
            visibility: hidden !important;
            display: none !important;
        }}
        header[data-testid="stHeader"] {{
            background: transparent !important;
            border-bottom: none !important;
            height: 1.5rem !important;
        }}
        .block-container {{
            padding-top: 1rem;
            padding-bottom: 2.2rem;
            max-width: 1440px;
        }}

        section[data-testid="stSidebar"] {{
            background-color: var(--bg-sidebar) !important;
            border-right: 1px solid var(--border-color);
        }}

        /* Sidebar Brand */
        .v2-brand {{
            background: linear-gradient(135deg, #1D4ED8 0%, #2563EB 100%);
            border-radius: 14px;
            padding: 14px 16px;
            text-align: center;
            margin-bottom: 14px;
            color: #FFFFFF;
            box-shadow: 0 4px 12px rgba(37, 99, 235, 0.22);
        }}
        .v2-brand-title {{ font-size: 1.15rem; font-weight: 800; letter-spacing: 0.06em; color: #FFFFFF; }}
        .v2-brand-sub {{ font-size: 0.68rem; font-weight: 600; letter-spacing: 0.14em; color: #DBEAFE; text-transform: uppercase; margin-top: 2px; }}

        /* Main Header */
        .v2-header {{
            background: {header_bg};
            border: 1px solid var(--border-color);
            border-radius: 16px;
            padding: 16px 22px;
            margin-bottom: 14px;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
            box-shadow: var(--shadow-card);
        }}
        .v2-title {{ font-size: 1.55rem; font-weight: 800; color: var(--text-primary); margin: 0; line-height: 1.15; }}
        .v2-subtitle {{ font-size: 0.72rem; font-weight: 700; letter-spacing: 0.14em; color: var(--blue); text-transform: uppercase; margin: 2px 0 0 0; }}
        .v2-pills {{ display: flex; flex-wrap: wrap; gap: 7px; align-items: center; }}
        .v2-pill {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 5px 12px;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 700;
            font-family: 'JetBrains Mono', monospace;
            background: {pill_bg};
            border: 1px solid var(--border-color);
            color: var(--text-secondary);
        }}
        .v2-pill.green  {{ background: rgba(5, 150, 105, 0.12); color: #059669; border-color: rgba(5, 150, 105, 0.32); }}
        .v2-pill.red    {{ background: rgba(220, 38, 38, 0.12); color: #DC2626; border-color: rgba(220, 38, 38, 0.32); }}
        .v2-pill.blue   {{ background: rgba(37, 99, 235, 0.12); color: #2563EB; border-color: rgba(37, 99, 235, 0.32); }}
        .v2-pill.orange {{ background: rgba(217, 119, 6, 0.12); color: #D97706; border-color: rgba(217, 119, 6, 0.32); }}

        /* Brand Philosophy Strip */
        .v2-philosophy {{
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-left: 4px solid var(--blue);
            border-radius: 10px;
            padding: 9px 16px;
            margin-bottom: 14px;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
            box-shadow: var(--shadow-card);
        }}
        .v2-motto {{ font-size: 0.72rem; font-weight: 800; letter-spacing: 0.1em; color: var(--blue); text-transform: uppercase; }}
        .v2-quote {{ font-size: 0.76rem; color: var(--text-muted); font-style: italic; }}

        /* KPI Cards */
        .v2-kpi-grid-3 {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-bottom: 12px; }}
        .v2-kpi-grid-6 {{ display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 12px; margin-bottom: 16px; }}
        @media (max-width: 1100px) {{
            .v2-kpi-grid-6 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
        }}
        @media (max-width: 640px) {{
            .v2-kpi-grid-3, .v2-kpi-grid-6 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        }}
        .v2-kpi-card {{
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 14px;
            padding: 14px 16px;
            box-shadow: var(--shadow-card);
            position: relative;
            overflow: hidden;
        }}
        .v2-kpi-card::before {{
            content: "";
            position: absolute;
            top: 0; left: 0; right: 0;
            height: 3.5px;
        }}
        .accent-blue::before   {{ background: #2563EB; }}
        .accent-green::before  {{ background: #059669; }}
        .accent-red::before    {{ background: #DC2626; }}
        .accent-orange::before {{ background: #D97706; }}
        .accent-purple::before {{ background: #7C3AED; }}
        .v2-kpi-top {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }}
        .v2-kpi-label {{ font-size: 0.69rem; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; color: var(--text-muted); }}
        .v2-kpi-icon {{ font-size: 1rem; }}
        .v2-kpi-val {{ font-size: 1.4rem; font-weight: 800; font-family: 'JetBrains Mono', monospace; color: var(--text-primary); line-height: 1.2; }}
        .c-blue {{ color: #2563EB; }}
        .c-green {{ color: #059669; }}
        .c-red {{ color: #DC2626; }}
        .c-orange {{ color: #D97706; }}
        .c-purple {{ color: #7C3AED; }}

        /* Section Header */
        .v2-section {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin: 18px 0 8px 0;
        }}
        .v2-section-title {{ font-size: 0.96rem; font-weight: 800; color: var(--text-primary); letter-spacing: 0.01em; }}
        .v2-section-badge {{
            font-size: 0.65rem; font-weight: 700; padding: 3px 9px; border-radius: 999px;
            letter-spacing: 0.06em; text-transform: uppercase;
            background: rgba(37, 99, 235, 0.1); color: #2563EB; border: 1px solid rgba(37, 99, 235, 0.25);
        }}

        /* Tables */
        .v2-table-wrap {{
            overflow-x: auto;
            border-radius: 14px;
            border: 1px solid var(--border-color);
            background: var(--bg-card);
            box-shadow: var(--shadow-card);
            margin-bottom: 16px;
        }}
        table.v2-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.8rem;
            font-family: 'JetBrains Mono', monospace;
        }}
        table.v2-table thead tr {{
            background: var(--bg-table-head);
            border-bottom: 1px solid var(--border-color);
        }}
        table.v2-table th {{
            padding: 11px 12px;
            text-align: left;
            color: var(--text-secondary);
            font-family: 'Inter', sans-serif;
            font-size: 0.69rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            white-space: nowrap;
        }}
        table.v2-table td {{
            padding: 10px 12px;
            border-bottom: 1px solid var(--border-color);
            color: var(--text-primary);
            white-space: nowrap;
        }}
        table.v2-table tbody tr:last-child td {{ border-bottom: none; }}
        table.v2-table tbody tr:hover {{ background: var(--bg-row-hover); }}

        /* Chips */
        .v2-chip {{ display: inline-block; padding: 3px 8px; border-radius: 6px; font-size: 0.67rem; font-weight: 700; }}
        .ch-ce     {{ background: rgba(5, 150, 105, 0.12);  color: #059669; border: 1px solid rgba(5, 150, 105, 0.3); }}
        .ch-pe     {{ background: rgba(220, 38, 38, 0.12);  color: #DC2626; border: 1px solid rgba(220, 38, 38, 0.3); }}
        .ch-atm    {{ background: rgba(37, 99, 235, 0.12);  color: #2563EB; border: 1px solid rgba(37, 99, 235, 0.3); }}
        .ch-itm    {{ background: rgba(124, 58, 237, 0.12); color: #7C3AED; border: 1px solid rgba(124, 58, 237, 0.3); }}
        .ch-otm    {{ background: rgba(217, 119, 6, 0.12);  color: #D97706; border: 1px solid rgba(217, 119, 6, 0.3); }}
        .ch-target {{ background: rgba(5, 150, 105, 0.15);  color: #059669; border: 1px solid rgba(5, 150, 105, 0.35); }}
        .ch-sl     {{ background: rgba(220, 38, 38, 0.15);  color: #DC2626; border: 1px solid rgba(220, 38, 38, 0.35); }}
        .ch-open   {{ background: rgba(217, 119, 6, 0.15);  color: #D97706; border: 1px solid rgba(217, 119, 6, 0.35); }}
        .ch-pass   {{ background: rgba(5, 150, 105, 0.1);   color: #059669; }}
        .ch-mute   {{ background: rgba(100, 116, 139, 0.1); color: #64748B; }}
        .pnl-pos {{ color: #059669; font-weight: 700; }}
        .pnl-neg {{ color: #DC2626; font-weight: 700; }}
        .pnl-neu {{ color: var(--text-muted); font-weight: 600; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_v2_strike_table(df: pd.DataFrame, price_min: int, price_max: int):
    range_col = f"In ₹{price_min}-{price_max}?"
    rows = []
    for _, r in df.iterrows():
        opt_type = str(r.get("Type", ""))
        tag = str(r.get("Tag", ""))
        pnl = float(r.get("Net P&L (₹)", 0))
        prem_ok = "YES" in str(r.get(range_col, ""))

        type_cls = "ch-ce" if opt_type == "CE" else "ch-pe"
        tag_cls = "ch-atm" if tag == "ATM" else ("ch-itm" if tag.startswith("ITM") else "ch-otm")
        prem_cls = "ch-pass" if prem_ok else "ch-mute"
        prem_txt = "✅ IN RANGE" if prem_ok else "—"
        pnl_cls = "pnl-pos" if pnl > 0 else ("pnl-neg" if pnl < 0 else "pnl-neu")
        pnl_str = f"+₹{pnl:,.0f}" if pnl > 0 else (f"-₹{abs(pnl):,.0f}" if pnl < 0 else "₹0")

        rows.append(
            f"<tr>"
            f"<td><b>{r.get('Strike','')}</b></td>"
            f"<td><span class='v2-chip {type_cls}'>{opt_type}</span></td>"
            f"<td><span class='v2-chip {tag_cls}'>{tag}</span></td>"
            f"<td>₹{float(r.get('9:15 Price (₹)', 0)):,.2f}</td>"
            f"<td><span class='v2-chip {prem_cls}'>{prem_txt}</span></td>"
            f"<td>{int(r.get('Entries', 0))}</td>"
            f"<td class='c-green'><b>{int(r.get('Target Hit', 0))}</b></td>"
            f"<td class='c-red'><b>{int(r.get('SL Hit', 0))}</b></td>"
            f"<td class='{pnl_cls}'>{pnl_str}</td>"
            f"</tr>"
        )
    st.markdown(
        "<div class='v2-table-wrap'><table class='v2-table'><thead><tr>"
        "<th>Strike</th><th>Option Type</th><th>Tag</th><th>9:15 Price</th>"
        "<th>Premium Filter</th><th>Total Entries</th><th>Target</th><th>Stop Loss</th><th>Net P&amp;L</th>"
        "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>",
        unsafe_allow_html=True,
    )


def render_v2_trade_log(df: pd.DataFrame):
    rows = []
    for _, r in df.iterrows():
        opt_type = str(r.get("Type", ""))
        status = str(r.get("Status", ""))
        pnl = float(r.get("P&L (₹)", 0))

        type_cls = "ch-ce" if opt_type == "CE" else "ch-pe"
        st_cls = "ch-target" if status == "TARGET HIT" else ("ch-sl" if status == "SL HIT" else "ch-open")
        pnl_cls = "pnl-pos" if pnl > 0 else ("pnl-neg" if pnl < 0 else "pnl-neu")
        pnl_str = f"+₹{pnl:,.0f}" if pnl > 0 else (f"-₹{abs(pnl):,.0f}" if pnl < 0 else "₹0")

        rows.append(
            f"<tr>"
            f"<td><b>{r.get('Strike','')}</b></td>"
            f"<td><span class='v2-chip {type_cls}'>{opt_type}</span></td>"
            f"<td>{r.get('Mode','')}</td>"
            f"<td>{r.get('Entry Time','')}</td>"
            f"<td>{r.get('Exit Time','')}</td>"
            f"<td>₹{float(r.get('Entry', 0)):,.2f}</td>"
            f"<td class='c-red'>₹{float(r.get('SL', 0)):,.2f}</td>"
            f"<td class='c-green'>₹{float(r.get('Target', 0)):,.2f}</td>"
            f"<td>{int(r.get('Lots', 0))}</td>"
            f"<td>{int(r.get('Qty', 0))}</td>"
            f"<td><span class='v2-chip {st_cls}'>{status}</span></td>"
            f"<td class='{pnl_cls}'>{pnl_str}</td>"
            f"</tr>"
        )
    st.markdown(
        "<div class='v2-table-wrap'><table class='v2-table'><thead><tr>"
        "<th>Strike</th><th>Option</th><th>Mode</th><th>Entry Time</th><th>Exit Time</th>"
        "<th>Entry Price</th><th>Stop Loss</th><th>Target</th><th>Lots</th><th>Quantity</th>"
        "<th>Status</th><th>P&amp;L</th>"
        "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>",
        unsafe_allow_html=True,
    )
