"""
LEO Quanta strategy - Python version of the LEO Quanta part of the TradingView
script "BUSINESSMAN - Smart Levels". Yellow Candle and Smart Levels are NOT here.

Candles : 1-minute (or 2-minute) candles with columns timestamp, open, high, low,
          close. They are turned into 2-minute candles from 09:15, like the chart.
Pivots  : previous trading day's High, Low, Close of the SAME option contract.

Every morning
    strikes = candidate_contracts(spot)  # ATM, 5 ITM, 5 OTM for CE and PE: watch ALL
    states  = {}                         # must be empty on every new day
    Do not drop strikes by their 9:15 price. The 110-210 rule is checked on the
    ENTRY price inside scan(), so a strike that opens at 297 and falls to 160 counts.
On every refresh (send the whole day's candles)
    trades, rejected = scan(candles, prev_day, strikes, states)
        candles  = {(25500, "CE"): DataFrame, ...}
        prev_day = {(25500, "CE"): (high, low, close), ...}

To replay an old day: scan(..., session_date="2026-12-18").
This file finds signals only. It does not place orders.
"""
from __future__ import annotations

import math
import re

import pandas as pd

IST = "Asia/Kolkata"
SESSION_OPEN = 9 * 60 + 15  # 09:15 in minutes
HIDDEN = "SL HIT (hidden on chart)"


# ------------------------------------------------------------------ strikes
def atm_strike(spot: float, step: int = 50) -> int:
    return int(math.floor(spot / step + 0.5) * step)


def candidate_contracts(spot: float, step: int = 50, depth: int = 5) -> list:
    """ATM plus `depth` strikes ITM and OTM, for both CE and PE."""
    atm = atm_strike(spot, step)
    return [(atm + k * step, side) for side in ("CE", "PE") for k in range(-depth, depth + 1)]


def select_strikes(spot: float, prices: dict, low: float = 110.0, high: float = 210.0,
                   step: int = 50, depth: int = 5) -> list:
    """prices = {(strike, "CE"/"PE"): premium}. Keeps candidates priced low..high."""
    return [key for key in candidate_contracts(spot, step, depth)
            if key in prices and low <= prices[key] <= high]


# ------------------------------------------------------------------ candles
def ist_time(value=None) -> pd.Timestamp:
    t = pd.Timestamp.now(tz=IST) if value is None else pd.Timestamp(value)
    return t.tz_convert(IST).tz_localize(None) if t.tzinfo else t


def prepare_candles(df, candle_minutes: int = 2, now=None, close_delay_seconds: int = 2) -> pd.DataFrame:
    """Returns only CLOSED 2-minute candles (IST), aligned to 09:15."""
    empty = pd.DataFrame(columns=["open", "high", "low", "close"], index=pd.DatetimeIndex([]))
    if df is None or len(df) == 0:
        return empty
    raw = df["timestamp"]
    if pd.api.types.is_numeric_dtype(raw):  # Dhan sends epoch seconds
        ts = pd.to_datetime(raw, unit="s", utc=True)
    else:
        ts = pd.to_datetime(raw)  # text or datetime without zone = IST
    if ts.dt.tz is not None:
        ts = ts.dt.tz_convert(IST).dt.tz_localize(None)

    d = df[["open", "high", "low", "close"]].astype(float)
    d.index = pd.DatetimeIndex(ts)
    d = d[~d.index.duplicated(keep="last")].sort_index().dropna()
    d = d[d.index.hour * 60 + d.index.minute >= SESSION_OPEN]
    if d.empty:
        return empty

    gaps = d.index.to_series().diff().dropna()
    if len(gaps) >= 5 and gaps.median() > pd.Timedelta(minutes=candle_minutes):
        raise ValueError(f"Candles are {gaps.median()} apart. Send 1-minute candles.")

    offset = (d.index.hour * 60 + d.index.minute - SESSION_OPEN) % candle_minutes
    start = d.index.floor("min") - pd.to_timedelta(offset, unit="min")
    out = d.groupby(start).agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    wait = pd.Timedelta(minutes=candle_minutes, seconds=close_delay_seconds)
    return out[out.index + wait <= ist_time(now)]  # a forming candle is never used


# ------------------------------------------------------------------ LEO rules
def compute_pivots(ph: float, pl: float, pc: float) -> list:
    """[P, R1, R2, S1, S2, S3, previous close, previous close / 2]"""
    p = (ph + pl + pc) / 3.0
    return [p, 2 * p - pl, p + (ph - pl), 2 * p - ph, p - (ph - pl), pl - 2 * (ph - p), pc, pc / 2.0]


def find_swept_pivot_above_low(low_val: float, pivots: list, max_sweep_depth: float):
    """Mode A: nearest level ABOVE the day low, not more than max_sweep_depth away."""
    above = [lvl for lvl in pivots if low_val < lvl and lvl - low_val <= max_sweep_depth]
    return min(above) if above else None


def has_clean_clearance_above_pivot(low_val: float, pivots: list, min_buffer: float) -> bool:
    """Mode B: day low must be min_buffer above the nearest level below it."""
    below = [lvl for lvl in pivots if lvl <= low_val]
    return not below or low_val - max(below) >= min_buffer


def is_hammer(o, h, l, c, wick_mult=0.0, up_wick_max=0.5, max_body_ratio=0.9, tick=0.05) -> bool:
    """MONEY CANDLE test (same as isValidHammerCandle)."""
    body = abs(c - o)
    body_adj = max(body, tick)
    low_wick = (o - l) if c > o else (c - l)
    up_wick = (h - c) if c > o else (h - o)
    small_tip = up_wick <= tick * 0.1 or up_wick <= up_wick_max * body_adj
    return low_wick >= wick_mult * body_adj and small_tip and body <= max_body_ratio * (h - l)


def _blank_state(pivots: list, session_date: str, live: bool) -> dict:
    return {
        "session_date": session_date, "live": live, "first_ts": "", "last_ts": "",
        "bar_index": -1, "pivots": pivots,
        "atr": None, "atr_seed": [], "prev_bar_close": None,
        "day_low": None, "low_bar_high": None, "low_bar": None, "low_bar_hammer": False,
        "swept_pivot": None, "confirmed": False,
        "trade_active": False, "entry_count": 0, "cooldown_counter": 0, "sl_cooldown_level": None,
        "entry_level": None, "effective_sl": None, "target_price": None,
        "calc_lots": 0, "calc_qty": 0, "exact_risk": 0.0, "potential_profit": 0.0,
        "max_active_high": None, "entry_time": None, "entry_mode": "",
        "money_candle": False, "perfect": False, "near_r1_time": "",
        "closed_trades": [],
    }


def init_strike_state(prev_high: float, prev_low: float, prev_close: float, session_date=None) -> dict:
    day = str(ist_time(session_date).date())
    return _blank_state(compute_pivots(prev_high, prev_low, prev_close), day, session_date is None)


def _set_day_low(state, i, o, h, l, c, max_sweep_depth):
    state.update(day_low=l, low_bar_high=h, low_bar=i, confirmed=False,
                 low_bar_hammer=is_hammer(o, h, l, c),
                 swept_pivot=find_swept_pivot_above_low(l, state["pivots"], max_sweep_depth))


def _update_atr(state, h, l, c, length=20):
    """ta.atr(20), used only for the 'Near R1' warning."""
    pc = state["prev_bar_close"]
    tr = h - l if pc is None else max(h - l, abs(h - pc), abs(l - pc))
    state["prev_bar_close"] = c
    if state["atr"] is None:
        state["atr_seed"].append(tr)
        if len(state["atr_seed"]) == length:
            state["atr"] = sum(state["atr_seed"]) / length
    else:
        state["atr"] = (state["atr"] * (length - 1) + tr) / length


def _trade_row(state, strike_label, exit_time, status, pnl, pnl_with_hidden=None) -> dict:
    side = re.search(r"(CE|PE)\s*$", strike_label.upper())
    return {
        "Strike": strike_label,
        "Side": side.group(1) if side else "",
        "Mode": state["entry_mode"],
        "Entry Time": state["entry_time"],
        "Exit Time": exit_time,
        "Entry": round(state["entry_level"], 2),
        "SL": round(state["effective_sl"], 2),
        "Target": round(state["target_price"], 2),
        "Lots": state["calc_lots"],
        "Qty": state["calc_qty"],
        "Status": status,
        "P&L (₹)": round(pnl, 0),  # same as TradingView
        "P&L incl. hidden (₹)": round(pnl if pnl_with_hidden is None else pnl_with_hidden, 0),
        "Money Candle": state["money_candle"],
        "Perfect Entry": state["perfect"],
        "Near R1": state["near_r1_time"],
    }


def process_strike_incremental(
    df: pd.DataFrame,
    strike_label: str,
    state: dict,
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
    max_first_candle_range: float | None = 25.0,  # your rule; None = exactly like Pine
    candle_minutes: int = 2,
    now=None,
) -> tuple[list, dict]:
    """Runs one strike. Returns (trades, state). Always use the returned state."""
    now = ist_time(now)
    if state["live"] and str(now.date()) != state["session_date"]:
        raise ValueError("New trading day: start again with empty states and yesterday's High/Low/Close.")

    candles = prepare_candles(df, candle_minutes, now)
    if state["last_ts"] and len(candles):
        if str(candles.index[0]) <= state["first_ts"]:
            # Full history was sent: recalculate (like a chart reload), so late data is corrected.
            state.update(_blank_state(state["pivots"], state["session_date"], state["live"]))
        else:
            candles = candles[candles.index > pd.Timestamp(state["last_ts"])]
    p, r1 = state["pivots"][0], state["pivots"][1]

    for bar in candles.itertuples():
        ts, o, h, l, c = bar.Index, bar.open, bar.high, bar.low, bar.close
        day = str(ts.date())
        if day > state["session_date"]:
            break
        state["first_ts"] = state["first_ts"] or str(ts)
        state["last_ts"] = str(ts)
        _update_atr(state, h, l, c)
        if day < state["session_date"]:
            continue  # older days are used only to warm up the ATR

        time_txt = ts.strftime("%Y-%m-%d %H:%M")
        state["bar_index"] += 1
        i = state["bar_index"]

        # 1) Cooling period counts down only after a real entry
        if state["entry_count"] > 0 and state["cooldown_counter"] > 0:
            state["cooldown_counter"] -= 1
        elif state["entry_count"] == 0:
            state["cooldown_counter"] = 0
            state["sl_cooldown_level"] = None

        # 2) Open trade
        if state["trade_active"]:
            state["max_active_high"] = max(state["max_active_high"], h)
            atr = state["atr"]
            if not state["near_r1_time"] and atr is not None and r1 - atr * 0.3 <= h < r1 + atr * 0.1:
                state["near_r1_time"] = time_txt  # warning only, no exit

            if h >= state["target_price"]:  # target is checked before SL, as in Pine
                state["closed_trades"].append(
                    _trade_row(state, strike_label, time_txt, "TARGET HIT", state["potential_profit"]))
                state["trade_active"] = False
                state["cooldown_counter"] = cooldown_period
                state["max_active_high"] = None
            elif l < state["effective_sl"]:
                state["trade_active"] = False
                move_pct = (state["max_active_high"] - state["entry_level"]) / state["entry_level"] * 100.0
                moved_enough = move_pct >= enforce_cooldown_move_pct
                state["sl_cooldown_level"] = (
                    state["effective_sl"] * (1.0 - sl_cooldown_pct / 100.0) if moved_enough else None)
                state["cooldown_counter"] = 0
                loss = -state["exact_risk"]
                if auto_hide_weak and not moved_enough:  # Pine removes it from chart and P&L
                    state["entry_count"] = max(0, state["entry_count"] - 1)
                    state["closed_trades"].append(
                        _trade_row(state, strike_label, time_txt, HIDDEN, 0.0, loss))
                else:
                    state["closed_trades"].append(
                        _trade_row(state, strike_label, time_txt, "SL HIT", loss))
                if state["day_low"] is None or l < state["day_low"]:
                    _set_day_low(state, i, o, h, l, c, max_sweep_depth)
                else:
                    state["confirmed"], state["low_bar_high"] = True, None
                state["entry_level"] = state["effective_sl"] = state["target_price"] = None
                state["max_active_high"] = None

        # 3) SL cooling ends after a further fall below the SL
        if state["entry_count"] > 0 and state["sl_cooldown_level"] is not None and l <= state["sl_cooldown_level"]:
            state["sl_cooldown_level"] = None

        # 4) Day low (your rule: a 9:15 candle bigger than 25 points is not used)
        big_first = (max_first_candle_range is not None and (ts.hour, ts.minute) == (9, 15)
                     and round(h - l, 2) > max_first_candle_range)
        if not state["trade_active"] and not big_first and (state["day_low"] is None or l < state["day_low"]):
            _set_day_low(state, i, o, h, l, c, max_sweep_depth)

        # 5) Entry
        since_low = i - state["low_bar"] if state["low_bar"] is not None else 0
        is_sweep = state["swept_pivot"] is not None
        window = pivot_reclaim_window if is_sweep else max_wait_candles
        no_cooldown = state["entry_count"] == 0 or (
            state["cooldown_counter"] == 0 and state["sl_cooldown_level"] is None)

        if (not state["trade_active"] and not state["confirmed"] and state["low_bar_high"] is not None
                and 1 <= since_low <= window and no_cooldown and l >= state["day_low"]
                and (not require_green or c > o)):
            mode = ""
            if is_sweep:  # Mode A: close back above the swept pivot
                if c > state["swept_pivot"]:
                    mode = "Pivot Sweep (A)"
            elif h > state["low_bar_high"] and has_clean_clearance_above_pivot(
                    state["day_low"], state["pivots"], min_buffer_above_pivot):
                mode = "Direct Breakout (B)"  # Mode B: break the day-low candle's high

            if mode:
                entry = h
                sl_pct = (entry - state["day_low"]) / entry * 100.0
                sl = entry * (1.0 - max_sl_pct / 100.0) if sl_pct > max_sl_pct else state["day_low"]
                risk = entry - sl
                lots = max(1, math.floor(risk_per_trade / risk / lot_size + 0.5))  # Pine rounding
                qty = lots * lot_size
                target = entry + target_amount / qty
                state.update(
                    confirmed=True, trade_active=True, entry_count=state["entry_count"] + 1,
                    entry_time=time_txt, entry_mode=mode, entry_level=entry, effective_sl=sl,
                    target_price=target, max_active_high=entry, calc_lots=lots, calc_qty=qty,
                    exact_risk=risk * qty, potential_profit=(target - entry) * qty,
                    money_candle=state["low_bar_hammer"],
                    perfect=state["low_bar_hammer"] and entry > p and sl == state["day_low"],
                    near_r1_time="")

        # 6) Window over without entry: wait for a new day low (no cooling)
        if not state["trade_active"] and not state["confirmed"] and state["day_low"] is not None \
                and since_low >= window:
            state["confirmed"], state["low_bar_high"] = True, None
            if state["entry_count"] == 0:
                state["cooldown_counter"], state["sl_cooldown_level"] = 0, None

    trades = list(state["closed_trades"])
    if state["trade_active"]:
        trades.append(_trade_row(state, strike_label, "EOD Open", "OPEN AT EOD", 0.0))
    return trades, state


# ------------------------------------------------------------------ all strikes
def pick_one_per_side(trades: list) -> tuple[list, list]:
    """Your rule: several strikes of one side (CE/PE) on the same candle -> keep one."""
    def rank(t):  # smaller is better: Perfect Entry, then Money Candle, then smallest SL %
        return (not t["Perfect Entry"], not t["Money Candle"], (t["Entry"] - t["SL"]) / t["Entry"], t["Strike"])

    def group(t):
        return (t["Side"] or t["Strike"], t["Entry Time"])

    best = {}
    for t in sorted(trades, key=rank):
        best.setdefault(group(t), t)
    kept = [t for t in trades if best[group(t)] is t]
    rejected = [{**t, "Reason": "same side, same candle"} for t in trades if best[group(t)] is not t]
    return kept, rejected


def scan(candles: dict, prev_day: dict, strikes: list, states: dict, session_date=None,
         entry_range: tuple | None = (110.0, 210.0), name: str = "NIFTY", **settings) -> tuple[list, list]:
    """
    Runs all selected strikes. A strike added once stays watched for the whole day.
    Only trades whose ENTRY price is inside entry_range are taken (None = no limit).
    Returns (trades to take, rejected trades). Do not take trades from `states` directly.
    """
    trades = []
    for key in dict.fromkeys([*states, *strikes]):
        if key not in states:
            states[key] = init_strike_state(*prev_day[key], session_date=session_date)
        rows, states[key] = process_strike_incremental(
            candles.get(key), f"{name} {key[0]} {key[1]}", states[key], **settings)
        trades += rows
    trades.sort(key=lambda t: t["Entry Time"])

    rejected = []
    if entry_range:
        lo, hi = entry_range
        rejected = [{**t, "Reason": "entry price outside range"} for t in trades if not lo <= t["Entry"] <= hi]
        trades = [t for t in trades if lo <= t["Entry"] <= hi]
    kept, same_side = pick_one_per_side(trades)
    return kept, rejected + same_side


def day_summary(trades: list) -> dict:
    """The LEO Quanta part of the 'TODAY PL' tag."""
    shown = [t for t in trades if t["Status"] != HIDDEN]
    return {
        "Entries": len(shown),
        "Target Hit": sum(t["Status"] == "TARGET HIT" for t in shown),
        "SL Hit": sum(t["Status"] == "SL HIT" for t in shown),
        "Net P&L (₹)": sum(t["P&L (₹)"] for t in shown),
        "Hidden SL": len(trades) - len(shown),
        "Net P&L incl. hidden (₹)": sum(t["P&L incl. hidden (₹)"] for t in trades),
    }
