import pandas as pd


def _is_valid_hammer(
    o: float,
    h: float,
    l: float,
    c: float,
    wick_mult: float = 0.0,
    up_wick_max: float = 0.5,
    max_body_rat: float = 0.9,
    mintick: float = 0.05,
) -> bool:
    rng = h - l
    if rng <= 0:
        return False
    body = abs(c - o)
    body_adj = max(body, mintick)
    low_wick = (o - l) if c > o else (c - l)
    up_wick = (h - c) if c > o else (h - o)
    zero_tip = (up_wick <= mintick * 0.1) or (up_wick <= up_wick_max * body_adj)
    return (low_wick >= wick_mult * body_adj) and zero_tip and (body <= max_body_rat * rng)


def compute_pivots(ph: float, pl: float, pc: float) -> list[float]:
    p = (ph + pl + pc) / 3.0
    return [
        p,
        2.0 * p - pl,
        p + (ph - pl),
        2.0 * p - ph,
        p - (ph - pl),
        pl - 2.0 * (ph - p),
        pc,
        pc / 2.0,
    ]


def find_swept_pivot_above_low(low_val: float, pivots: list[float], max_sweep_depth: float):
    found, best_dist = None, max_sweep_depth + 1.0
    for lvl in pivots:
        if lvl is not None and low_val < lvl:
            dist = lvl - low_val
            if dist <= max_sweep_depth and dist < best_dist:
                best_dist, found = dist, lvl
    return found


def has_clean_clearance_above_pivot(low_val: float, pivots: list[float], min_buffer: float) -> bool:
    nearest_below = None
    for lvl in pivots:
        if lvl is not None and lvl <= low_val:
            nearest_below = lvl if nearest_below is None else max(nearest_below, lvl)
    return nearest_below is None or (low_val - nearest_below) >= min_buffer


def init_strike_state(prev_high: float, prev_low: float, prev_close: float) -> dict:
    pivots = compute_pivots(prev_high, prev_low, prev_close)
    return {
        "last_ts": None,
        "bar_index": -1,
        "pivots": pivots,
        "pivot_p": pivots[0],
        "day_low": None,
        "low_bar_high": None,
        "low_bar": None,
        "low_bar_hammer": False,
        "swept_pivot": None,
        "inside_chain_ok": True,
        "prev_step_high": None,
        "confirmed": False,
        "trade_active": False,
        "entry_count": 0,
        "cooldown_counter": 0,
        "sl_cooldown_level": None,
        "entry_level": None,
        "effective_sl": None,
        "target_price": None,
        "calc_lots": 0,
        "calc_qty": 0,
        "exact_risk": 0.0,
        "potential_profit": 0.0,
        "capital_required": 0.0,
        "max_active_high": None,
        "entry_time": None,
        "entry_mode": "",
        "is_perfect": False,
        "closed_trades": [],
    }


def _make_trade_row(strike_label: str, state: dict, status: str, pnl: float, exit_time) -> dict:
    return {
        "Strike": strike_label,
        "Mode": state["entry_mode"],
        "Perfect": "⭐" if state.get("is_perfect", False) else "",
        "Entry Time": state["entry_time"],
        "Exit Time": exit_time,
        "Entry": round(float(state["entry_level"]), 2),
        "SL": round(float(state["effective_sl"]), 2),
        "Target": round(float(state["target_price"]), 2),
        "Lots": int(state["calc_lots"]),
        "Qty": int(state["calc_qty"]),
        "Status": status,
        "P&L (₹)": round(float(pnl), 0),
    }


def _reset_low_anchor(state: dict, bar_i: int, h: float, l: float, o: float, c: float, pivots: list[float], max_sweep_depth: float) -> None:
    state["day_low"] = l
    state["low_bar_high"] = h
    state["low_bar"] = bar_i
    state["low_bar_hammer"] = _is_valid_hammer(o, h, l, c)
    state["swept_pivot"] = find_swept_pivot_above_low(l, pivots, max_sweep_depth)
    state["inside_chain_ok"] = True
    state["prev_step_high"] = h
    state["confirmed"] = False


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
    max_wait_candles: int = 3,  # Up to 4th candle = 1st, 2nd, 3rd bar after low candle (bars_since_low 1..3)
    cooldown_period: int = 5,
    sl_cooldown_pct: float = 5.0,
    enforce_cooldown_move_pct: float = 1.0,
    auto_hide_weak: bool = True,
    require_green: bool = True,
    require_unclamped_sl: bool = True,
) -> tuple[list[dict], dict]:
    """
    Evaluates new candles incrementally using sequential inside-candle high breakouts:
    - 2nd candle (bars_since_low == 1): breaks above lower candle high -> Entry = 2nd high.
      If not breaking and inside lower candle (low >= day_low and high <= low_bar_high), arms 3rd candle.
    - 3rd candle (bars_since_low == 2): if 2nd was between lower candle, breaks above 2nd candle high -> Entry = 3rd high.
      If 3rd also between lower candle, arms 4th candle.
    - 4th candle (bars_since_low == 3): if 2nd & 3rd were between lower candle, breaks above 3rd candle high -> Entry = 4th high.
    """
    if df is None or df.empty:
        return list(state.get("closed_trades", [])), state

    ts_col = next((col for col in ("timestamp", "datetime", "time", "start_time") if col in df.columns), None)

    last_ts = state.get("last_ts")
    if last_ts is not None and last_ts != "" and ts_col is not None:
        new_df = df[df[ts_col] > last_ts]
    else:
        new_df = df

    pivots = state.get("pivots") or compute_pivots(0.0, 0.0, 0.0)
    pivot_p = state.get("pivot_p")
    if pivot_p is None and isinstance(pivots, list) and len(pivots) > 0:
        pivot_p = pivots[0]

    state.setdefault("bar_index", -1)
    state.setdefault("day_low", None)
    state.setdefault("low_bar_high", None)
    state.setdefault("low_bar", None)
    state.setdefault("low_bar_hammer", False)
    state.setdefault("swept_pivot", None)
    state.setdefault("inside_chain_ok", True)
    state.setdefault("prev_step_high", state.get("low_bar_high"))
    state.setdefault("confirmed", False)
    state.setdefault("trade_active", False)
    state.setdefault("entry_count", 0)
    state.setdefault("cooldown_counter", 0)
    state.setdefault("sl_cooldown_level", None)
    state.setdefault("entry_level", None)
    state.setdefault("effective_sl", None)
    state.setdefault("target_price", None)
    state.setdefault("calc_lots", 0)
    state.setdefault("calc_qty", 0)
    state.setdefault("exact_risk", 0.0)
    state.setdefault("potential_profit", 0.0)
    state.setdefault("capital_required", 0.0)
    state.setdefault("max_active_high", None)
    state.setdefault("entry_time", None)
    state.setdefault("entry_mode", "")
    state.setdefault("is_perfect", False)
    state.setdefault("closed_trades", [])

    # Cap max_wait_candles to 3 bars after low candle (which corresponds to the 4th candle in sequence)
    effective_max_wait = min(int(max_wait_candles), 3)

    for idx, row in new_df.iterrows():
        state["bar_index"] += 1
        i = state["bar_index"]
        o, h, l, c = float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"])
        ts = row[ts_col] if ts_col is not None else idx
        state["last_ts"] = ts

        # 1. Cooldown countdown (only when at least 1 real entry occurred)
        if state["entry_count"] > 0 and state["cooldown_counter"] > 0:
            state["cooldown_counter"] -= 1
        elif state["entry_count"] == 0:
            state["cooldown_counter"] = 0
            state["sl_cooldown_level"] = None

        # 2. Active trade management
        if state["trade_active"]:
            state["max_active_high"] = max(state["max_active_high"], h) if state["max_active_high"] is not None else h
            if h >= state["target_price"]:
                state["closed_trades"].append(
                    _make_trade_row(strike_label, state, "TARGET HIT", state["potential_profit"], ts)
                )
                state["trade_active"] = False
                state["cooldown_counter"] = cooldown_period
                state["max_active_high"] = None
            elif l < state["effective_sl"]:
                state["trade_active"] = False
                highest_move_pct = (
                    ((state["max_active_high"] - state["entry_level"]) / state["entry_level"]) * 100.0
                    if state["entry_level"] and state["max_active_high"] is not None
                    else 0.0
                )
                is_weak_hidden = auto_hide_weak and (highest_move_pct < enforce_cooldown_move_pct)
                state["sl_cooldown_level"] = (
                    state["effective_sl"] * (1.0 - sl_cooldown_pct / 100.0)
                    if highest_move_pct >= enforce_cooldown_move_pct
                    else None
                )
                state["cooldown_counter"] = 0

                if is_weak_hidden:
                    state["entry_count"] = max(0, state["entry_count"] - 1)
                else:
                    state["closed_trades"].append(
                        _make_trade_row(strike_label, state, "SL HIT", -state["exact_risk"], ts)
                    )

                if state["day_low"] is None or l < state["day_low"]:
                    _reset_low_anchor(state, i, h, l, o, c, pivots, max_sweep_depth)
                else:
                    state["confirmed"] = True
                    state["low_bar_high"] = None
                    state["prev_step_high"] = None
                    state["inside_chain_ok"] = False

                state["entry_level"] = None
                state["effective_sl"] = None
                state["target_price"] = None
                state["max_active_high"] = None

        # 3. Clear SL cooldown once price drops to or below sl_cooldown_level
        if state["entry_count"] > 0 and state["sl_cooldown_level"] is not None and l <= state["sl_cooldown_level"]:
            state["sl_cooldown_level"] = None

        # 4. Track new lower candle when flat
        if not state["trade_active"] and (state["day_low"] is None or l < state["day_low"]):
            _reset_low_anchor(state, i, h, l, o, c, pivots, max_sweep_depth)

        # 5. Evaluate 2nd, 3rd, and 4th candle breakout / inside-candle chain
        bars_since_low = (i - state["low_bar"]) if state["low_bar"] is not None else 0
        is_sweep = state["swept_pivot"] is not None
        active_wait_max = pivot_reclaim_window if is_sweep else effective_max_wait
        candle_color_ok = (not require_green) or (c > o)
        no_cooldown = (state["entry_count"] == 0) or (
            state["cooldown_counter"] == 0 and state["sl_cooldown_level"] is None
        )

        ref_high = state["prev_step_high"] if state["prev_step_high"] is not None else state["low_bar_high"]
        chain_ready = (bars_since_low == 1) or state.get("inside_chain_ok", False)

        mode_a = is_sweep and (c > state["swept_pivot"]) and (h > state["swept_pivot"])
        mode_b = (
            (not is_sweep)
            and (state["day_low"] is not None)
            and (ref_high is not None)
            and has_clean_clearance_above_pivot(state["day_low"], pivots, min_buffer_above_pivot)
            and (h > ref_high)
        )

        triggered = False
        if (
            not state["trade_active"]
            and not state["confirmed"]
            and state["day_low"] is not None
            and ref_high is not None
            and 1 <= bars_since_low <= active_wait_max
            and chain_ready
            and no_cooldown
            and l >= state["day_low"]
            and (mode_a or mode_b)
            and candle_color_ok
        ):
            entry_level = h
            pot_sl_pct = ((entry_level - state["day_low"]) / entry_level) * 100.0 if entry_level > 0 else 0.0
            effective_sl = (
                entry_level * (1.0 - max_sl_pct / 100.0) if pot_sl_pct > max_sl_pct else state["day_low"]
            )
            risk_pts = entry_level - effective_sl

            if risk_pts > 0:
                triggered = True
                calc_lots = max(1, int(round((risk_per_trade / risk_pts) / lot_size)))
                calc_qty = calc_lots * lot_size
                exact_risk = risk_pts * calc_qty
                target_price = entry_level + (target_amount / calc_qty)
                potential_profit = (target_price - entry_level) * calc_qty

                cond1_above_p = pivot_p is not None and entry_level > pivot_p
                cond2_hammer = bool(state.get("low_bar_hammer", False))
                cond3_unclamped = (not require_unclamped_sl) or (effective_sl == state["day_low"])

                candle_num = bars_since_low + 1  # 2nd, 3rd, or 4th candle
                state["confirmed"] = True
                state["trade_active"] = True
                state["entry_count"] += 1
                state["entry_level"] = entry_level
                state["effective_sl"] = effective_sl
                state["target_price"] = target_price
                state["calc_lots"] = calc_lots
                state["calc_qty"] = calc_qty
                state["exact_risk"] = exact_risk
                state["potential_profit"] = potential_profit
                state["capital_required"] = entry_level * calc_qty
                state["max_active_high"] = h
                state["entry_time"] = ts
                state["entry_mode"] = f"C{candle_num} Sweep (A)" if mode_a else f"C{candle_num} Inside-Break (B)"
                state["is_perfect"] = bool(cond1_above_p and cond2_hammer and cond3_unclamped)

        # Update inside-candle chain for 2nd & 3rd candles when no entry triggered on this bar
        if not state["trade_active"] and not state["confirmed"] and not triggered and state["day_low"] is not None:
            if bars_since_low in (1, 2):
                is_between_lower = (l >= state["day_low"]) and (
                    state["low_bar_high"] is None or h <= state["low_bar_high"]
                )
                if is_between_lower and chain_ready:
                    state["inside_chain_ok"] = True
                    state["prev_step_high"] = h
                else:
                    state["inside_chain_ok"] = False

        # 6. Window expired without entry -> hide setup with NO cooling period
        if (
            not state["trade_active"]
            and not state["confirmed"]
            and state["day_low"] is not None
            and bars_since_low >= active_wait_max
        ):
            state["confirmed"] = True
            state["low_bar_high"] = None
            state["prev_step_high"] = None
            state["inside_chain_ok"] = False
            if state["entry_count"] == 0:
                state["cooldown_counter"] = 0
                state["sl_cooldown_level"] = None

    all_trades = list(state["closed_trades"])
    if state["trade_active"] and state["entry_level"] is not None:
        all_trades.append(_make_trade_row(strike_label, state, "OPEN AT EOD", 0.0, "EOD Open"))

    return all_trades, state
