import streamlit as st
import pandas as pd
from bot_engine import (
    get_dhan_client,
    get_account_funds,
    get_order_book,
    get_open_positions,
    check_leo_quanta_entry,
    place_real_order,
)

st.set_page_config(page_title="LEO QUANTA Trading Bot", layout="wide")

# Read credentials securely from Streamlit Secrets
CLIENT_ID = st.secrets.get("DHAN_CLIENT_ID")
ACCESS_TOKEN = st.secrets.get("DHAN_ACCESS_TOKEN")
PROXY_URL = st.secrets.get("PROXY_URL")
LICENSES = st.secrets.get("licenses", {})

# Initialize DhanHQ through your TrueIP static IPv6 proxy
dhan = get_dhan_client(CLIENT_ID, ACCESS_TOKEN, PROXY_URL)

if "bot_state" not in st.session_state:
    st.session_state["bot_state"] = {
        "trade_log": [],
        "paper_positions": [],
        "executed_keys": set(),
        "daily_trades": 0,
    }

# --- SIDEBAR CONTROLS ---
with st.sidebar:
    st.subheader("⚡ LEO QUANTA Controls")
    bot_active = st.toggle("Bot Master Switch (ON / OFF)", value=False)
    mode = st.radio("Trading Mode", ["PAPER TRADING", "REAL MONEY"], index=0)
    live_mode = (mode == "REAL MONEY")
    qty = st.number_input("Quantity (Valid Lot)", min_value=1, value=75, step=75)
    max_trades = st.number_input("Max Trades / Day", min_value=1, max_value=10, value=3)
    place_sl = st.checkbox("Auto Place SL at Setup LOW", value=True)
    if st.button("🔄 Refresh Broker Data"):
        st.rerun()

    st.divider()
    st.caption(f"Connected Client ID: {CLIENT_ID}")
    if LICENSES:
        st.caption(f"Active Licenses: {len(LICENSES)}")

# --- ACCOUNT BALANCE & STATUS BAR ---
st.title("🦁 LEO QUANTA Trading Bot")
funds = get_account_funds(dhan)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Available Balance", f"₹{funds['available']:,.2f}")
c2.metric("Used Margin", f"₹{funds['utilized']:,.2f}")
c3.metric("Bot Status", "🟢 ON" if bot_active else "🔴 OFF")
c4.metric("Active Mode", "💰 REAL MONEY" if live_mode else "📝 PAPER")

# --- ORDER BOOK & POSITIONS TABS ---
tab_orders, tab_positions, tab_paper = st.tabs(["📘 Order Book", "📊 Open Positions", "📝 Paper Log"])

with tab_orders:
    orders = get_order_book(dhan)
    if orders:
        st.dataframe(pd.DataFrame(orders), use_container_width=True)
    else:
        st.info("No broker orders found for today yet.")

with tab_positions:
    positions = get_open_positions(dhan)
    if positions:
        st.dataframe(pd.DataFrame(positions), use_container_width=True)
    else:
        st.info("No open broker positions right now.")

with tab_paper:
    logs = st.session_state["bot_state"].get("trade_log", [])
    if logs:
        st.dataframe(pd.DataFrame(logs), use_container_width=True)
    else:
        st.info("No Paper or Bot signal logs yet today.")
