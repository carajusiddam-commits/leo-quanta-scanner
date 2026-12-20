import pandas as pd
import streamlit as st


def inject_v2_theme(theme: str = "Day Mode") -> None:
    is_night = str(theme).strip().lower() == "night mode"

    bg_app = "#060B16" if is_night else "#F4F7FC"
    bg_card = "#0D1528" if is_night else "#FFFFFF"
    bg_soft = "#111C35" if is_night else "#EEF4FF"
    border_col = "#1E2D4D" if is_night else "#DCE5F2"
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

        .v2-brand {{
            background: {bg_soft};
            border: 1px solid {border_col};
            border-radius: 12px;
            padding: 12px 14px;
            margin-bottom: 12px;
        }}
        .v2-brand-title {{
            font-size: 1.1rem;
            font-weight: 800;
            color: {text_main};
        }}
        .v2-brand-sub {{
            font-size: 0.78rem;
            color: {text_muted};
            margin-top: 2px;
        }}

        .v2-header {{
            background: {bg_card};
            border: 1px solid {border_col};
            border-radius: 14px;
            padding: 16px 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            margin-bottom: 10px;
        }}
        .v2-title {{
            font-size: 1.35rem;
            font-weight: 800;
            color: {text_main};
            margin: 0;
        }}
        .v2-subtitle {{
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            color: #2563EB;
            margin: 3px 0 0 0;
        }}
        .v2-pills {{
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
        }}
        .v2-pill {{
            padding: 5px 12px;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 800;
            border: 1px solid transparent;
        }}
        .v2-pill.green {{ background: rgba(16, 185, 129, 0.15); color: #10B981; border-color: rgba(16, 185, 129, 0.35); }}
        .v2-pill.orange {{ background: rgba(245, 158, 11, 0.15); color: #F59E0B; border-color: rgba(245, 158, 11, 0.35); }}
        .v2-pill.red {{ background: rgba(239, 68, 68, 0.15); color: #EF4444; border-color: rgba(239, 68, 68, 0.35); }}
        .v2-pill.blue {{ background: rgba(37, 99, 235, 0.15); color: #3B82F6; border-color: rgba(37, 99, 235, 0.35); }}

        .v2-philosophy {{
            background: {bg_soft};
            border: 1px solid {border_col};
            border-radius: 12px;
            padding: 10px 16px;
            display: flex;
            align-items: center;
            gap: 14px;
            flex-wrap: wrap;
            margin-bottom: 12px;
        }}
        .v2-motto {{
            font-size: 0.78rem;
            font-weight: 800;
            color: #2563EB;
        }}
        .v2-quote {{
            font-size: 0.84rem;
            font-style: italic;
            color: {text_muted};
        }}

        .v2-kpi-grid-3 {{
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 12px;
        }}
        .v2-kpi-grid-6 {{
            display: grid;
            grid-template-columns: repeat(6, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 16px;
        }}
        .v2-kpi-card {{
            background: {bg_card};
            border: 1px solid {border_col};
            border-radius: 14px;
            padding: 14px 16px;
        }}
        .v2-kpi-top {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 0.78rem;
            font-weight: 700;
            color: {text_muted};
        }}
        .v2-kpi-val {{
            font-size: 1.35rem;
            font-weight: 800;
            margin-top: 6px;
            color: {text_main};
        }}
        .c-blue {{ color: #2563EB !important; }}
        .c-orange {{ color: #D97706 !important; }}
        .c-purple {{ color: #7C3AED !important; }}
        .c-green {{ color: #16A34A !important; }}
        .c-red {{ color: #DC2626 !important; }}

        .v2-section {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin: 14px 0 8px 0;
        }}
        .v2-section-title {{
            font-size: 1rem;
            font-weight: 800;
            color: {text_main};
        }}
        .v2-section-badge {{
            background: {bg_soft};
            color: #2563EB;
            border: 1px solid {border_col};
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.7rem;
            font-weight: 800;
        }}

        @media (max-width: 1100px) {{
            .v2-kpi-grid-6 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
        }}
        @media (max-width: 768px) {{
            .v2-kpi-grid-3, .v2-kpi-grid-6 {{ grid-template-columns: 1fr; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_v2_strike_table(df_sum: pd.DataFrame, price_min: int, price_max: int) -> None:
    if df_sum is None or df_sum.empty:
        st.info("No strikes matched the current filter.")
        return
    st.dataframe(df_sum, use_container_width=True, hide_index=True)


def render_v2_trade_log(df_trades: pd.DataFrame) -> None:
    if df_trades is None or df_trades.empty:
        st.info("No trades generated for the selected date and filters.")
        return
    st.dataframe(df_trades, use_container_width=True, hide_index=True)
