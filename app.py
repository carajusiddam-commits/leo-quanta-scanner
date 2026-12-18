import streamlit as st
import pandas as pd
from bot_engine import (
    get_dhan_client,
    get_account_funds,
    get_order_book,
    get_open_positions,
    evaluate_leo_quanta_row,
    execute_leo_quanta_trade,
)

st.set_page_config(page_title="LEO QUANTA Scanner & Trade Bot", layout="wide")

# Index lot sizes (NIFTY = 65, SENSEX = 20)
INDEX_LOTS = {
    "NIFTY": 65,
    "SENSEX": 20,
    "BANKNIFTY": 30,
    "FINNIFTY": 60,
    "MIDCPNIFTY": 120,
}


def resolve_lot_size(symbol: str, manual_override: str) -> int:
    if manual_override == "NIFTY":
        return INDEX_LOTS["NIFTY"]
    if manual_override == "SENSEX":
        return INDEX_LOTS["SENSEX"]
    s = symbol.upper()
    for idx_key, lot_val in INDEX_LOTS.items():
        if idx_key in s:
            return lot_val
    return INDEX_LOTS["NIFTY"]


CLIENT_ID = st.secrets.get("DHAN_CLIENT_ID")
ACCESS_TOKEN = st.secrets.get("DHAN_ACCESS_TOKEN")
PROXY_URL = st.secrets.get("PROXY_URL")
LICENSES = st.secrets.get("licenses", {})

dhan = get_dhan_client(CLIENT_ID, ACCESS_TOKEN, PROXY_URL)

if "bot_state" not in st.session_state:
    st.session_state["bot_state"] = {
        "trade_log": [],
        "paper_positions": [],
        "executed_keys": set(),
        "daily_trades": 0,
        "cooldown_remaining": 0,
    }

DEFAULT_SCAN_ITEMS = [
    {
        "symbol": "NIFTY 24600 CE",
        "security_id": "49081",
        "exchange_segment": "NSE_FNO",
        "setup_low": 112.0,
        "setup_high": 124.5,
        "open": 123.5,
        "close": 127.0,
        "ltp": 127.0,
        "candle_no": 3,
        "pivot_level": 118.0,
    },
    {
        "symbol": "NIFTY 24650 PE",
        "security_id": "49082",
        "exchange_segment": "NSE_FNO",
        "setup_low": 95.0,
        "setup_high": 108.0,
        "open": 103.0,
        "close": 104.5,
        "ltp": 104.5,
        "candle_no": 2,
        "pivot_level": 90.0,
    },
    {
        "symbol": "SENSEX 81500 CE",
        "security_id": "830101",
        "exchange_segment": "BSE_FNO",
        "setup_low": 180.0,
        "setup_high": 196.0,
        "open": 199.0,
        "close": 201.0,
        "ltp": 201.0,
        "candle_no": 5,
        "pivot_level": 170.0,
    },
]

if "scanner_rows" not in st.session_state:
    st.session_state["scanner_rows"] = DEFAULT_SCAN_ITEMS

# --- SIDEBAR CONTROLS ---
with st.sidebar:
    st.subheader("⚡ LEO QUANTA Bot Controls")
    bot_active = st.toggle("Bot Master Switch (ON / OFF)", value=True)
    mode = st.radio("Account Mode", ["PAPER TRADING", "REAL MONEY"], index=0)
    live_mode = (mode == "REAL MONEY")
    auto_trade = st.checkbox("Auto-Take Triggered LEO QUANTA Entries", value=True)

    lot_mode = st.selectbox("Lot Sizing Mode", ["Auto (NIFTY=65 / SENSEX=20)", "NIFTY", "SENSEX"], index=0)
    num_lots = st.number_input("Number of Lots", min_value=1, value=1, step=1)
    max_trades = st.number_input("Max Trades / Day", min_value=1, max_value=20, value=5)
    place_sl = st.checkbox("Auto Place SL at Setup LOW", value=True)

    with st.expander("LEO QUANTA Entry Filters"):
        max_sweep_pts = st.number_input("Max Pivot Dip (Pts)", min_value=0.5, value=15.0, step=0.5)
        reclaim_win = st.number_input("Pivot Reclaim Window (Candles)", min_value=2, max_value=15, value=8, step=1)
        min_buffer_pts = st.number_input("Min Buffer Above Pivot (Pts)", min_value=0.0, value=5.0, step=0.5)
        max_wait_c = st.number_input("Max Breakout Candle #", min_value=2, max_value=6, value=4, step=1)
        green_only = st.checkbox("Require Green Trigger Candle", value=True)
        cooldown_bars = st.number_input("Cooldown Bars (After Trade Only)", min_value=0, max_value=30, value=5, step=1)

    st.divider()
    if st.button("🔄 Refresh Broker & Scanner"):
        st.rerun()
    st.caption(f"Client ID: {CLIENT_ID} | Licenses: {len(LICENSES)}")

# --- TOP ACCOUNT & LOT SUMMARY BAR ---
funds = get_account_funds(dhan)
st.title("🦁 LEO QUANTA Scanner & Trade Execution Bot")
st.caption("Pure LEO QUANTA Entry Only — Yellow Candle & Smart Levels Excluded | NIFTY = 65 Qty/Lot, SENSEX = 20 Qty/Lot")

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Available Balance", f"₹{funds['available']:,.2f}")
c2.metric("Used Margin", f"₹{funds['utilized']:,.2f}")
c3.metric("Bot Switch", "🟢 ON" if bot_active else "🔴 OFF")
c4.metric("Mode", "💰 REAL MONEY" if live_mode else "📝 PAPER")
c5.metric("Lot Sizing", f"{int(num_lots)} Lot ({65*int(num_lots)} NIFTY / {20*int(num_lots)} SENSEX)")

if live_mode and funds["available"] < 500:
    st.warning(
        f"REAL MONEY is selected, but Dhan available balance is ₹{funds['available']:,.2f}. "
        "Keep PAPER TRADING selected for testing unless sufficient margin is available."
    )

# --- ADD CUSTOM SETUP TO SCANNER ---
with st.expander("➕ Add / Test Custom Setup Row", expanded=False):
    with st.form("add_leo_setup"):
        f1, f2, f3, f4, f5 = st.columns(5)
        sym = f1.text_input("Symbol", value="NIFTY 24700 CE")
        sec_id = f2.text_input("Security ID", value="49085")
        seg = f3.selectbox("Segment", ["NSE_FNO", "BSE_FNO"])
        s_low = f4.number_input("Setup LOW (SL)", value=110.0, step=0.5)
        s_high = f5.number_input("Setup HIGH", value=122.0, step=0.5)

        f6, f7, f8, f9 = st.columns(4)
        cur_ltp = f6.number_input("Current LTP", value=125.0, step=0.5)
        c_num = f7.selectbox("Candle #", [1, 2, 3, 4, 5], index=2)
        piv_lvl = f8.number_input("Reference Pivot Level", value=104.0, step=0.5)
        add_btn = f9.form_submit_button("Add Setup")
        if add_btn and sym.strip():
            st.session_state["scanner_rows"].append({
                "symbol": sym.strip(),
                "security_id": sec_id.strip(),
                "exchange_segment": seg,
                "setup_low": float(s_low),
                "setup_high": float(s_high),
                "open": float(cur_ltp) - 1.5,
                "close": float(cur_ltp),
                "ltp": float(cur_ltp),
                "candle_no": int(c_num),
                "pivot_level": float(piv_lvl),
            })
            st.rerun()

# --- LIVE SCANNER TABLE ---
st.subheader("📡 LEO QUANTA Live Scanner")

evaluated = []
for raw_item in st.session_state["scanner_rows"]:
    ev = evaluate_leo_quanta_row(
        raw_item,
        max_sweep_depth_pts=float(max_sweep_pts),
        pivot_reclaim_window=int(reclaim_win),
        min_buffer_above_pivot=float(min_buffer_pts),
        max_wait_candles=int(max_wait_c),
        require_green_breakout=bool(green_only),
    )
    unit_lot = resolve_lot_size(ev["symbol"], lot_mode)
    ev["lot_size"] = unit_lot
    ev["order_qty"] = unit_lot * int(num_lots)
    evaluated.append(ev)

scan_df = pd.DataFrame([
    {
        "Symbol": r["symbol"],
        "Lot Size": r["lot_size"],
        "Order Qty": r["order_qty"],
        "Candle": f"C{r['candle_no']}",
        "Setup": r["setup_type"],
        "SL (Low)": r["stop_loss"],
        "Trigger / Entry": r["entry_price"],
        "LTP": r["ltp"],
        "Status": r["status"],
        "Action": r["action"],
        "Est. Value (₹)": round(r["ltp"] * r["order_qty"], 2),
    }
    for r in evaluated
])
st.dataframe(scan_df, use_container_width=True, hide_index=True)

# --- SIMULTANEOUS AUTO-EXECUTION ON LEO QUANTA TRIGGER ---
if bot_active and auto_trade:
    for r in evaluated:
        if r["triggered"]:
            res = execute_leo_quanta_trade(
                dhan=dhan,
                signal_row=r,
                quantity=r["order_qty"],
                state=st.session_state["bot_state"],
                bot_active=bot_active,
                live_mode=live_mode,
                max_trades_per_day=int(max_trades),
                place_sl_order=place_sl,
                cooldown_bars_after_target=int(cooldown_bars),
            )
            if res["status"] == "SUCCESS":
                st.success(
                    f"LEO QUANTA Trade [{res['trade']['mode']}]: {r['symbol']} | Qty {r['order_qty']} ({int(num_lots)} Lot) @ {res['trade']['entry']} | SL {res['trade']['sl']}"
                )
            elif res["status"] == "FAILED":
                st.error(f"Execution Failed ({r['symbol']}): {res['trade']['status']}")

# --- MANUAL TRADE BUTTONS (RESPECTING INDEX LOT SIZE) ---
st.markdown("**Manual Trade Execution (Uses NIFTY=65 / SENSEX=20 Lot Size)**")
cols = st.columns(max(1, len(evaluated)))
for idx, r in enumerate(evaluated):
    with cols[idx]:
        if st.button(f"Trade {r['symbol']} ({r['order_qty']} Qty)", key=f"exec_btn_{idx}_{r['symbol']}"):
            if r["candle_no"] > int(max_wait_c) and r["setup_type"] != "PIVOT_SWEEP":
                st.info(f"Expired after C{int(max_wait_c)} — 0 cooldown applied.")
            else:
                forced_sig = {**r, "triggered": True}
                res = execute_leo_quanta_trade(
                    dhan=dhan,
                    signal_row=forced_sig,
                    quantity=r["order_qty"],
                    state=st.session_state["bot_state"],
                    bot_active=True,
                    live_mode=live_mode,
                    max_trades_per_day=int(max_trades),
                    place_sl_order=place_sl,
                    cooldown_bars_after_target=int(cooldown_bars),
                )
                if res["status"] == "SUCCESS":
                    st.success(f"Executed ({res['trade']['mode']}): {r['symbol']} x {r['order_qty']} Qty")
                    st.rerun()
                else:
                    st.warning(f"{res['status']}: {res.get('reason', res.get('trade', {}).get('status', ''))}")

# --- TABS: BOT TRADE LOG, DHAN ORDER BOOK, OPEN POSITIONS ---
t1, t2, t3 = st.tabs(["⚡ LEO QUANTA Trade Log", "📘 Dhan Order Book", "📊 Open Positions"])

with t1:
    tlog = st.session_state["bot_state"].get("trade_log", [])
    if tlog:
        st.dataframe(pd.DataFrame(tlog), use_container_width=True, hide_index=True)
    else:
        st.info("No LEO QUANTA trades executed yet today.")

with t2:
    ob = get_order_book(dhan)
    if ob:
        st.dataframe(pd.DataFrame(ob), use_container_width=True, hide_index=True)
    else:
        st.info("No Dhan orders found for today.")

with t3:
    if live_mode:
        pos = get_open_positions(dhan)
        if pos:
            st.dataframe(pd.DataFrame(pos), use_container_width=True, hide_index=True)
        else:
            st.info("No open live positions on Dhan.")
    else:
        ppos = st.session_state["bot_state"].get("paper_positions", [])
        if ppos:
            st.dataframe(pd.DataFrame(ppos), use_container_width=True, hide_index=True)
        else:
            st.info("No open Paper positions yet.")
