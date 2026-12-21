import datetime as dt
import importlib
import math
import os
import sys
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import strategy as strategy_mod

strategy_mod = importlib.reload(strategy_mod)

# Optional helper imports with safe fallbacks so app_v2.py never crashes on missing helpers
try:
    import credentials_manager as cred_mod
except Exception:
    cred_mod = None

try:
    import dhan_client as dhan_mod
except Exception:
    dhan_mod = None


IST = ZoneInfo("Asia/Kolkata")


def get_ist_now() -> dt.datetime:
    return dt.datetime.now(IST)


def _generate_sample_intraday_df(base_price: float, seed_offset: float, bars: int = 45) -> pd.DataFrame:
    start_dt = dt.datetime.combine(get_ist_now().date(), dt.time(9, 15))
    rows = []
    cur = float(base_price)
    for idx in range(bars):
        ts = start_dt + dt.timedelta(minutes=idx)
        # First 9:15 bar can have wider range; subsequent bars oscillate naturally
        if idx == 0:
            o = round(cur, 2)
            c = round(o + (4.0 if seed_offset % 2 == 0 else -5.0), 2)
            h = round(max(o, c) + 14.0, 2)
            l = round(min(o, c) - 14.0, 2)
        else:
            wave = math.sin((idx + seed_offset) * 0.55) * 9.5 + math.cos((idx - seed_offset) * 0.3) * 5.0
            o = round(max(101.0, min(199.0, base_price + wave)), 2)
            step_move = math.sin((idx * 1.1) + seed_offset) * 7.5
            c = round(max(101.0, min(199.0, o + step_move)), 2)
            h = round(max(o, c) + abs(math.cos(idx + seed_offset)) * 6.0 + 1.0, 2)
            l = round(min(o, c) - abs(math.sin(idx + seed_offset)) * 6.0 - 1.0, 2)
        cur = c
        rows.append({"timestamp": ts, "open": o, "high": h, "low": l, "close": c})
    return pd.DataFrame(rows)


def _fetch_or_build_strikes_data(
    index_name: str,
    atm_strike: int,
    step: int,
    min_prem: float,
    max_prem: float,
    bars_count: int,
) -> dict[str, pd.DataFrame]:
    strikes_data: dict[str, pd.DataFrame] = {}
    offsets = [-2 * step, -1 * step, 0, 1 * step, 2 * step]
    tags = {-2 * step: "ITM 2", -1 * step: "ITM 1", 0: "ATM", 1 * step: "OTM 1", 2 * step: "OTM 2"}

    # Try Dhan client if available and has a fetch function
    dhan_fetcher = None
    if dhan_mod is not None:
        for fn_name in ("fetch_option_chain_candles", "get_strikes_candles", "fetch_intraday_data"):
            if hasattr(dhan_mod, fn_name):
                dhan_fetcher = getattr(dhan_mod, fn_name)
                break

    for idx_pos, off in enumerate(offsets):
        strike = int(atm_strike) + off
        for opt_type in ("CE", "PE"):
            label = f"{index_name} {strike} {opt_type}"
            df = None
            if dhan_fetcher is not None:
                try:
                    df = dhan_fetcher(index_name=index_name, strike=strike, option_type=opt_type)
                except Exception:
                    df = None

            if df is None or not isinstance(df, pd.DataFrame) or df.empty:
                base_ltp = 120.0 + ((idx_pos * 13.5) + (18.0 if opt_type == "PE" else 0.0)) % 68.0
                df = _generate_sample_intraday_df(base_price=base_ltp, seed_offset=float(idx_pos * 3 + (1 if opt_type == "PE" else 0)), bars=bars_count)

            df = df.copy()
            df["tag"] = tags.get(off, "")
            df["opt_type"] = opt_type
            df["strike"] = strike
            strikes_data[label] = df

    return strikes_data


def _reset_scanner_state() -> None:
    for k in ("strike_states", "scanner_trades", "orders_log", "last_run_sig"):
        if k in st.session_state:
            del st.session_state[k]


def main() -> None:
    st.set_page_config(page_title="LEO Quanta Scanner & Dashboard", layout="wide")

    st.title("⚡ LEO QUANTA — Options Scanner & Trading Terminal")

    # Optional credentials helper integration
    if cred_mod is not None and hasattr(cred_mod, "apply_proxy_env"):
        try:
            cred_mod.apply_proxy_env()
        except Exception:
            pass

    with st.sidebar:
        st.header("Navigation")
        page = st.radio("View", ["Dashboard", "Orders & Logs", "Settings"], index=0)

        st.divider()
        st.subheader("Instrument & ATM Selection")
        index_name = st.selectbox("Index", ["NIFTY", "SENSEX"], index=0)
        default_lot = 65 if index_name == "NIFTY" else 20
        step = 50 if index_name == "NIFTY" else 100

        atm_mode = st.selectbox(
            "ATM Strike Selection",
            ["Auto (Previous Day Closing)", "Auto (9:15 AM Spot Open)", "Manual"],
            index=0,
        )
        prev_close = st.number_input("Previous Day Close", value=25750.0, step=10.0)
        spot_915_open = st.number_input("9:15 AM Spot Open", value=25740.0, step=10.0)
        manual_strike = st.number_input("Manual ATM Strike", value=25750, step=step)

        atm_strike = strategy_mod.select_atm_strike(
            mode=atm_mode,
            prev_close=prev_close,
            spot_915_open=spot_915_open,
            manual_strike=int(manual_strike),
            step=step,
        )
        st.info(f"Selected ATM Strike: **{atm_strike}**")

        st.divider()
        st.subheader("LEO Quanta Rules")
        min_premium = st.number_input("Min Premium (₹)", value=100.0, step=5.0)
        max_premium = st.number_input("Max Premium (₹)", value=200.0, step=5.0)
        big_915_points = st.number_input("Skip 9:15 Candle If Range > (pts)", value=25.0, step=1.0)
        max_wait_candles = st.number_input("Max Candles After Low", value=4, min_value=1, max_value=15)
        min_buffer_above_pivot = st.number_input("Min Buffer Above Pivot (pts)", value=5.0, step=0.5)
        max_sweep_depth = st.number_input("Max Pivot Sweep Depth (pts)", value=15.0, step=0.5)
        pivot_reclaim_window = st.number_input("Pivot Reclaim Window (bars)", value=8, min_value=1, max_value=20)
        require_green = st.checkbox("Require Green Trigger Candle", value=True)

        st.divider()
        st.subheader("Risk & Sizing")
        trade_mode = st.selectbox("Execution Mode", ["PAPER", "REAL", "OFF"], index=0)
        lot_size = st.number_input("Lot Size", value=default_lot, min_value=1, step=1)
        risk_per_trade = st.number_input("Risk Per Trade (₹)", value=2500.0, min_value=100.0, step=100.0)
        target_amount = st.number_input("Target Profit (₹)", value=10000.0, min_value=100.0, step=500.0)
        max_sl_pct = st.number_input("Max SL %", value=10.0, min_value=0.1, step=0.5)
        bars_count = st.slider("Intraday 1m Bars", min_value=15, max_value=90, value=45)

        if st.button("🔄 Reset & Re-Scan Now", use_container_width=True):
            _reset_scanner_state()
            st.rerun()

    strikes_data = _fetch_or_build_strikes_data(
        index_name=index_name,
        atm_strike=atm_strike,
        step=step,
        min_prem=min_premium,
        max_prem=max_premium,
        bars_count=bars_count,
    )

    run_sig = (
        index_name,
        atm_strike,
        atm_mode,
        prev_close,
        spot_915_open,
        min_premium,
        max_premium,
        big_915_points,
        max_wait_candles,
        min_buffer_above_pivot,
        max_sweep_depth,
        pivot_reclaim_window,
        require_green,
        lot_size,
        risk_per_trade,
        target_amount,
        max_sl_pct,
        bars_count,
    )

    if st.session_state.get("last_run_sig") != run_sig:
        st.session_state["last_run_sig"] = run_sig
        st.session_state["strike_states"] = {
            lbl: strategy_mod.init_strike_state(
                prev_high=float(prev_close) + 120.0,
                prev_low=float(prev_close) - 120.0,
                prev_close=float(prev_close),
            )
            for lbl in strikes_data
        }
        st.session_state["scanner_trades"] = []

    all_trades, updated_states = strategy_mod.process_all_strikes_incremental(
        strikes_data=strikes_data,
        states=st.session_state["strike_states"],
        lot_size=int(lot_size),
        risk_per_trade=float(risk_per_trade),
        target_amount=float(target_amount),
        max_sl_pct=float(max_sl_pct),
        max_sweep_depth=float(max_sweep_depth),
        pivot_reclaim_window=int(pivot_reclaim_window),
        min_buffer_above_pivot=float(min_buffer_above_pivot),
        max_wait_candles=int(max_wait_candles),
        require_green=bool(require_green),
        min_premium=float(min_premium),
        max_premium=float(max_premium),
        big_915_points=float(big_915_points),
    )
    st.session_state["strike_states"] = updated_states
    st.session_state["scanner_trades"] = all_trades

    net_pnl = sum(float(t.get("P&L (₹)", 0.0)) for t in all_trades)
    target_hits = sum(1 for t in all_trades if t.get("Status") == "TARGET HIT")
    sl_hits = sum(1 for t in all_trades if t.get("Status") == "SL HIT")

    if page == "Dashboard":
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Mode", trade_mode)
        k2.metric("Total Entries", len(all_trades))
        k3.metric("Targets / SLs", f"{target_hits} / {sl_hits}")
        k4.metric("Net P&L", f"₹{net_pnl:,.0f}")

        st.subheader("🎯 Strike Scanner (₹100–₹200 Range — Lowest Level Selected)")
        scanner_rows = []
        for lbl, df in strikes_data.items():
            st_item = updated_states.get(lbl, {})
            first_c = float(df.iloc[0]["close"]) if not df.empty else 0.0
            last_c = float(df.iloc[-1]["close"]) if not df.empty else 0.0
            in_range = (min_premium <= last_c <= max_premium)
            s_trades = [t for t in all_trades if t.get("Strike") == lbl]
            s_pnl = sum(float(t.get("P&L (₹)", 0.0)) for t in s_trades)
            s_tgt = sum(1 for t in s_trades if t.get("Status") == "TARGET HIT")
            s_sl = sum(1 for t in s_trades if t.get("Status") == "SL HIT")
            scanner_rows.append(
                {
                    "STRIKE": lbl,
                    "TYPE": str(df.iloc[-1]["opt_type"]) if not df.empty else "",
                    "TAG": str(df.iloc[-1]["tag"]) if not df.empty else "",
                    "9:15 PRICE": round(first_c, 2),
                    "LATEST LTP": round(last_c, 2),
                    f"IN ₹{int(min_premium)}-{int(max_premium)}?": "✅ YES" if in_range else "❌ NO",
                    "ENTRIES": len(s_trades),
                    "TARGET": s_tgt,
                    "SL": s_sl,
                    "NET P&L": f"₹{s_pnl:,.0f}",
                }
            )
        st.dataframe(pd.DataFrame(scanner_rows), use_container_width=True, hide_index=True)

        st.subheader("📜 Trade Log")
        if all_trades:
            st.dataframe(pd.DataFrame(all_trades), use_container_width=True, hide_index=True)
        else:
            st.info("No entries triggered under current conditions.")

    elif page == "Orders & Logs":
        st.subheader("Orders & Execution Log")
        if all_trades:
            orders_df = pd.DataFrame(all_trades).copy()
            orders_df.insert(0, "Order ID", [f"LQ-{i+1:03d}" for i in range(len(orders_df))])
            orders_df.insert(1, "Mode", trade_mode)
            st.dataframe(orders_df, use_container_width=True, hide_index=True)
        else:
            st.info("No orders generated yet.")

    else:
        st.subheader("Current Strategy Configuration")
        st.json(
            {
                "index": index_name,
                "atm_mode": atm_mode,
                "atm_strike": atm_strike,
                "premium_range": [min_premium, max_premium],
                "big_915_points": big_915_points,
                "max_wait_candles": max_wait_candles,
                "min_buffer_above_pivot": min_buffer_above_pivot,
                "max_sweep_depth": max_sweep_depth,
                "pivot_reclaim_window": pivot_reclaim_window,
                "require_green": require_green,
                "lot_size": lot_size,
                "risk_per_trade": risk_per_trade,
                "target_amount": target_amount,
                "max_sl_pct": max_sl_pct,
            }
        )


if __name__ == "__main__":
    main()
