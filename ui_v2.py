import base64
import pandas as pd
import streamlit as st

_LION_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">
  <defs>
    <linearGradient id="maneGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FDE047"/>
      <stop offset="50%" stop-color="#F59E0B"/>
      <stop offset="100%" stop-color="#C2410C"/>
    </linearGradient>
    <linearGradient id="faceGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#FBBF24"/>
      <stop offset="100%" stop-color="#D97706"/>
    </linearGradient>
  </defs>
  <polygon points="60,6 76,16 96,14 102,34 114,48 106,68 110,88 92,98 80,114 60,108 40,114 28,98 10,88 14,68 6,48 18,34 24,14 44,16" fill="url(#maneGrad)" stroke="#78350F" stroke-width="2.5"/>
  <ellipse cx="60" cy="64" rx="28" ry="31" fill="url(#faceGrad)" stroke="#78350F" stroke-width="2"/>
  <circle cx="48" cy="57" r="4" fill="#1E1B4B"/>
  <circle cx="72" cy="57" r="4" fill="#1E1B4B"/>
  <circle cx="49" cy="56" r="1.4" fill="#FFFFFF"/>
  <circle cx="73" cy="56" r="1.4" fill="#FFFFFF"/>
  <polygon points="60,64 54,72 66,72" fill="#451A03"/>
  <path d="M52,78 Q60,85 68,78" fill="none" stroke="#451A03" stroke-width="2.5" stroke-linecap="round"/>
</svg>
""".strip()

_FOOTER_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 170" preserveAspectRatio="xMidYMid slice">
  <defs>
    <linearGradient id="skyGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#1E3A8A"/>
      <stop offset="35%" stop-color="#3B82F6"/>
      <stop offset="68%" stop-color="#F59E0B"/>
      <stop offset="100%" stop-color="#FDE68A"/>
    </linearGradient>
    <linearGradient id="mtnBack" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#334155"/>
      <stop offset="100%" stop-color="#0F172A"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="170" fill="url(#skyGrad)"/>
  <circle cx="960" cy="82" r="52" fill="#FEF08A" opacity="0.7"/>
  <polygon points="0,170 210,75 430,170" fill="#1E293B" opacity="0.55"/>
  <polygon points="640,170 920,58 1200,170" fill="url(#mtnBack)" opacity="0.7"/>
  <polygon points="0,170 155,108 320,170" fill="#0F172A"/>
  <polygon points="960,170 1125,95 1200,130 1200,170" fill="#0F172A"/>
  <path d="M195,108 L215,96 L232,98 L244,86 L250,96 L246,105 L234,106 L230,115 L224,115 L226,106 L206,106 L202,115 L196,115 Z" fill="#090D16"/>
  <path d="M244,86 Q254,84 256,94" fill="none" stroke="#090D16" stroke-width="2.5" stroke-linecap="round"/>
</svg>
""".strip()

_LION_URI = "data:image/svg+xml;base64," + base64.b64encode(_LION_SVG.encode("utf-8")).decode("ascii")
_FOOTER_URI = "data:image/svg+xml;base64," + base64.b64encode(_FOOTER_SVG.encode("utf-8")).decode("ascii")


def inject_v2_theme() -> None:
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800;900&display=swap');

        div[data-testid="stToolbar"] {{ display: none !important; }}
        div[data-testid="stDecoration"] {{ display: none !important; }}
        div[data-testid="stStatusWidget"] {{ display: none !important; }}
        div[data-testid="stBottom"] {{ display: none !important; }}
        #MainMenu, footer {{ visibility: hidden; }}

        html, body, .stApp {{
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            background-color: #EEF3FA !important;
            color: #0F172A !important;
        }}
        .block-container {{
            max-width: 1500px;
            padding-top: 0.7rem !important;
            padding-bottom: 1.5rem !important;
        }}

        /* Sidebar */
        section[data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #071944 0%, #051233 58%, #030B20 100%) !important;
            border-right: 1px solid rgba(255, 255, 255, 0.08) !important;
            width: 245px !important;
        }}
        section[data-testid="stSidebar"] .stMarkdown p,
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label span {{
            color: #CBD5E1 !important;
            font-size: 0.9rem;
            font-weight: 600;
        }}
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] {{
            gap: 5px;
        }}
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label {{
            border-radius: 11px;
            padding: 9px 14px;
            border: 1px solid transparent;
            transition: all 0.15s ease;
        }}
        section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label:hover {{
            background: rgba(255, 255, 255, 0.08);
            color: #FFFFFF !important;
        }}
        section[data-testid="stSidebar"] .stButton > button {{
            background: rgba(255, 255, 255, 0.08) !important;
            color: #E2E8F0 !important;
            border: 1px solid rgba(255, 255, 255, 0.14) !important;
            border-radius: 9px !important;
            font-size: 0.8rem !important;
            font-weight: 600 !important;
        }}
        section[data-testid="stSidebar"] .stButton > button:hover {{
            background: #2563EB !important;
            color: #FFFFFF !important;
        }}

        .lq-sb-brand {{
            text-align: center;
            padding: 4px 6px 12px 6px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.1);
            margin-bottom: 10px;
        }}
        .lq-sb-lion-img {{
            width: 68px;
            height: 68px;
            object-fit: contain;
            display: block;
            margin: 0 auto 6px auto;
            filter: drop-shadow(0 6px 14px rgba(0, 0, 0, 0.45));
        }}
        .lq-sb-name {{
            font-size: 1.08rem;
            font-weight: 900;
            color: #FFFFFF;
            letter-spacing: 0.02em;
            line-height: 1.15;
        }}
        .lq-sb-sub {{
            font-size: 0.72rem;
            font-weight: 600;
            color: #CBD5E1;
            margin-top: 2px;
        }}
        .lq-sb-profile {{
            margin-top: 16px;
            padding: 11px 12px;
            border-radius: 14px;
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(255, 255, 255, 0.12);
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        .lq-sb-badge {{
            width: 38px;
            height: 38px;
            border-radius: 10px;
            background: #1D4ED8;
            color: #FFFFFF;
            font-weight: 800;
            font-size: 0.85rem;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }}
        .lq-sb-user {{ font-size: 0.86rem; font-weight: 700; color: #FFFFFF; line-height: 1.2; }}
        .lq-sb-role {{ font-size: 0.72rem; font-weight: 700; color: #FBBF24; margin-top: 2px; }}
        .lq-sb-ver {{
            text-align: center;
            font-size: 0.72rem;
            color: #94A3B8;
            margin-top: 8px;
        }}

        /* Header */
        .lq-hdr {{
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 10px 18px;
            box-shadow: 0 4px 16px rgba(15, 23, 42, 0.04);
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 10px;
        }}
        .lq-hdr-left {{ display: flex; align-items: center; gap: 11px; }}
        .lq-hdr-lion {{ width: 42px; height: 42px; object-fit: contain; }}
        .lq-hdr-title {{ font-size: 1.35rem; font-weight: 900; color: #0F172A; margin: 0; line-height: 1.1; }}
        .lq-hdr-sub {{ font-size: 0.7rem; font-weight: 800; letter-spacing: 0.04em; color: #2563EB; margin-top: 2px; }}
        .lq-hdr-right {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
        .lq-chip {{
            padding: 6px 13px;
            border-radius: 999px;
            font-size: 0.73rem;
            font-weight: 800;
            letter-spacing: 0.02em;
        }}
        .ch-green {{ background: #DCFCE7; color: #15803D; border: 1px solid #86EFAC; }}
        .ch-mint {{ background: #D1FAE5; color: #047857; border: 1px solid #6EE7B7; }}
        .ch-rose {{ background: #FFE4E6; color: #BE123C; border: 1px solid #FDA4AF; }}
        .ch-amber {{ background: #FEF3C7; color: #B45309; border: 1px solid #FDE68A; }}

        /* Motto Banner */
        .lq-motto {{
            background: #E8EFFC;
            border: 1px solid #D5E2FA;
            border-radius: 999px;
            padding: 4px 18px 4px 4px;
            display: flex;
            align-items: center;
            gap: 16px;
            flex-wrap: wrap;
            margin-bottom: 12px;
        }}
        .lq-motto-pill {{
            background: linear-gradient(90deg, #2563EB 0%, #1D4ED8 100%);
            color: #FFFFFF;
            font-size: 0.76rem;
            font-weight: 800;
            letter-spacing: 0.04em;
            padding: 7px 18px;
            border-radius: 999px;
        }}
        .lq-motto-quote {{
            font-size: 0.82rem;
            font-style: italic;
            color: #334155;
            font-weight: 500;
        }}

        /* Segmented Mode Pills */
        .lq-mode-wrap {{
            display: flex;
            justify-content: center;
            margin-bottom: 12px;
        }}
        div[data-testid="stRadio"] > div[role="radiogroup"]:not([aria-label="Navigation"]) {{
            background: #FFFFFF;
            border: 1px solid #DCE5F2;
            border-radius: 999px;
            padding: 4px;
            display: inline-flex;
            gap: 4px;
            box-shadow: 0 3px 10px rgba(15, 23, 42, 0.04);
        }}
        div[data-testid="stRadio"] > div[role="radiogroup"]:not([aria-label="Navigation"]) > label {{
            border-radius: 999px !important;
            padding: 6px 18px !important;
            margin: 0 !important;
            font-weight: 700 !important;
            font-size: 0.84rem !important;
            color: #1E293B !important;
        }}

        /* 3 Capital Cards */
        .lq-cap3 {{
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 14px;
            margin-bottom: 12px;
        }}
        .lq-cbox {{
            border-radius: 16px;
            padding: 15px 20px;
            display: flex;
            align-items: center;
            gap: 14px;
            box-shadow: 0 6px 18px rgba(15, 23, 42, 0.05);
        }}
        .cbox-blue {{
            background: linear-gradient(120deg, #E0ECFF 0%, #C7DCFF 100%);
            border: 1px solid #B6D2FF;
        }}
        .cbox-violet {{
            background: linear-gradient(120deg, #EFE7FF 0%, #E1D4FF 100%);
            border: 1px solid #D3C1FF;
        }}
        .cbox-peach {{
            background: linear-gradient(120deg, #FFF0DC 0%, #FFE1BD 100%);
            border: 1px solid #F8CFA0;
        }}
        .lq-cico {{
            width: 44px;
            height: 44px;
            border-radius: 12px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 20px;
            font-weight: 800;
            color: #FFFFFF;
            flex-shrink: 0;
        }}
        .cico-blue {{ background: #2563EB; }}
        .cico-violet {{ background: #9333EA; }}
        .cico-peach {{ background: #F59E0B; }}
        .lq-clbl {{ font-size: 0.78rem; font-weight: 700; color: #334155; }}
        .lq-cval {{ font-size: 1.55rem; font-weight: 900; color: #0F172A; margin-top: 2px; }}

        /* 5 Inline Stats Bar */
        .lq-stats5 {{
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 12px 22px;
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 12px;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.03);
            margin-bottom: 14px;
        }}
        .lq-sitem {{
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        .lq-sico {{ font-size: 22px; line-height: 1; }}
        .lq-slbl {{ font-size: 0.72rem; font-weight: 700; color: #64748B; }}
        .lq-sval {{ font-size: 1.25rem; font-weight: 900; line-height: 1.15; margin-top: 1px; }}
        .sv-blue {{ color: #2563EB; }}
        .sv-green {{ color: #16A34A; }}
        .sv-red {{ color: #DC2626; }}
        .sv-gold {{ color: #EAB308; }}

        /* Cards */
        .lq-card {{
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 16px 18px;
            box-shadow: 0 5px 18px rgba(15, 23, 42, 0.04);
            margin-bottom: 14px;
        }}
        .lq-card-top {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
            margin-bottom: 12px;
        }}
        .lq-ctitle {{ font-size: 1rem; font-weight: 800; color: #0F172A; margin: 0; }}
        .lq-scan-live {{
            background: #DCFCE7;
            color: #15803D;
            border: 1px solid #86EFAC;
            border-radius: 999px;
            padding: 4px 12px;
            font-size: 0.7rem;
            font-weight: 800;
        }}
        .lq-upd {{ font-size: 0.76rem; font-weight: 600; color: #64748B; }}

        /* Right Rail Cards */
        .lq-rcard {{
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            overflow: hidden;
            box-shadow: 0 5px 18px rgba(15, 23, 42, 0.04);
            margin-bottom: 14px;
        }}
        .lq-rhdr {{
            background: linear-gradient(90deg, #1D4ED8 0%, #2563EB 100%);
            color: #FFFFFF;
            padding: 11px 16px;
            font-size: 0.92rem;
            font-weight: 800;
        }}
        .lq-rbody {{ padding: 12px 16px; }}
        .lq-rrow {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 9px 10px;
            border-radius: 10px;
            font-size: 0.85rem;
            font-weight: 600;
            color: #1E293B;
        }}
        .lq-rtot {{
            background: #DCFCE7;
            color: #166534;
            font-weight: 800;
            margin-top: 4px;
        }}
        .lq-rpill-g {{
            background: #DCFCE7;
            color: #15803D;
            padding: 3px 9px;
            border-radius: 8px;
            font-size: 0.78rem;
            font-weight: 800;
        }}
        .lq-rpill-b {{
            background: #DBEAFE;
            color: #1D4ED8;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.7rem;
            font-weight: 800;
        }}

        /* Bottom Banner with Lion & Mountain Landscape */
        .lq-bot-hero {{
            position: relative;
            height: 112px;
            border-radius: 18px;
            overflow: hidden;
            box-shadow: 0 10px 26px rgba(15, 23, 42, 0.14);
            margin-top: 6px;
        }}
        .lq-bot-hero img {{
            width: 100%;
            height: 100%;
            object-fit: cover;
            display: block;
        }}
        .lq-bot-overlay {{
            position: absolute;
            inset: 0;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            text-align: center;
            background: rgba(15, 23, 42, 0.22);
        }}
        .lq-bot-h1 {{
            font-size: 1.55rem;
            font-weight: 900;
            color: #0F172A;
            text-shadow: 0 1px 10px rgba(255, 255, 255, 0.75);
            line-height: 1.1;
        }}
        .lq-bot-sub {{
            font-size: 0.86rem;
            font-weight: 800;
            color: #FFFFFF;
            text-shadow: 0 2px 8px rgba(0, 0, 0, 0.65);
            margin-top: 4px;
        }}

        @media (max-width: 1100px) {{
            .lq-stats5 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
        }}
        @media (max-width: 768px) {{
            .lq-cap3 {{ grid-template-columns: 1fr; }}
            .lq-stats5 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def get_lion_data_uri() -> str:
    return _LION_URI


def render_v2_strike_table(df_sum: pd.DataFrame, price_min: int, price_max: int) -> None:
    if df_sum is None or df_sum.empty:
        st.info("No strikes matched the current filter.")
        return

    def _type_style(val):
        if val == "CE":
            return "background-color: #DCFCE7; color: #15803D; font-weight: 700;"
        if val == "PE":
            return "background-color: #FEE2E2; color: #B91C1C; font-weight: 700;"
        return ""

    def _tag_style(val):
        s = str(val)
        if "ATM" in s:
            return "background-color: #FEF3C7; color: #B45309; font-weight: 700;"
        return "background-color: #FFE4E6; color: #BE123C; font-weight: 700;"

    def _status_style(val):
        if "IN RANGE" in str(val):
            return "background-color: #DCFCE7; color: #15803D; font-weight: 700;"
        return "color: #64748B;"

    styled = df_sum.style
    if "TYPE" in df_sum.columns:
        styled = styled.map(_type_style, subset=["TYPE"])
    if "TAG" in df_sum.columns:
        styled = styled.map(_tag_style, subset=["TAG"])
    if "STATUS" in df_sum.columns:
        styled = styled.map(_status_style, subset=["STATUS"])

    st.dataframe(styled, use_container_width=True, hide_index=True)


def render_v2_trade_log(df_trades: pd.DataFrame) -> None:
    if df_trades is None or df_trades.empty:
        st.info("No trades generated for the selected date and filters.")
        return
    st.dataframe(df_trades, use_container_width=True, hide_index=True)


def render_bottom_banner() -> None:
    st.markdown(
        f"""
        <div class="lq-bot-hero">
            <img src="{_FOOTER_URI}" alt="Leo Quanta Banner"/>
            <div class="lq-bot-overlay">
                <div class="lq-bot-h1">LEO QUANTA ⚡</div>
                <div class="lq-bot-sub">Algo Trading &nbsp;|&nbsp; Discipline &nbsp;|&nbsp; Capital Protection</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
