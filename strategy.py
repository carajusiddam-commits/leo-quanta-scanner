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
        p,                      # P
        2.0 * p - pl,           # R1
        p + (ph - pl),          # R2
        2.0 * p - ph,           # S1
        p - (ph - pl),          # S2
        pl - 2.0 * (ph - p),    # S3
        pc,                     # PDC
        pc / 2.0,               # PDC / 2
    ]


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
    if min_buffer <= 0:
        return True
    nearest_below = None
    for lvl in pivots:
        if lvl is not None and lvl <= low_val:
            nearest_below = lvl if nearest_below is None else max(nearest_below, lvl)
    return nearest_below is None or ((low_val - nearest_below) >= min_buffer)


def select_strikes_in_premium_range(
    strikes_with_ltp: list[tuple[int, str, float]],
    atm_strike: int,
    step: int = 50,
    max_steps_away: int = 10,
    min_prem: float = 100.0,
    max_prem: float = 200.0,
) -> list[tuple[int, str, float]]:
    ltp_map = {(int(s), str(opt_type).upper()): float(ltp) for s, opt_type, ltp in strikes_with_ltp}
    selected: list[tuple[int, str, float]] = []
    seen: set[tuple[int, str]] = set()

    offsets = [0]
    for k in range(1, max_steps_away + 1):
        offsets.append(k * step)
        offsets.append(-k * step)

    for off in offsets:
        target_strike = int(atm_strike) + off
        for opt_type in ("CE", "PE"):
            key = (target_strike, opt_type)
            if key in seen or key not in ltp_map:
                continue
            prem = ltp_map[key]
            if min_prem <= prem <= max_prem:
                seen.add(key)
                selected.append((target_strike, opt_type, prem))

    return selected


def init_strike_state(prev_high: float, prev_low: float, prev_close: float) -> dict:
    pivots = compute_pivots(prev_high, prev_low, prev_close)
    return {
        "last_ts": None,
        "bar_index": -1,
        "pivots": pivots,
        "pivot_p": pivots[0],
        "day_low": None,
        "prev_day_low": None,
        "day_high": None,
        "low_bar_high": None,
        "swept_pivot": None,
        "low_bar_hammer": False,
        "low_bar": None,
        "confirmed": False,
        "trade_active": False,
        "entry_count": 0,
        "last_entry_ts": None,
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


def _is_915_bar(ts) -> bool:
    try:
        t = pd.Timestamp(ts)
        return t.hour == 9 and t.minute == 15
    except Exception:
        return False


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
    require_unclamped_sl: bool = True,
    min_premium: float = 100.0,
    max_premium: float = 200.0,
    big_915_points: float = 25.0,
    blocked_timestamps: set | None = None,
) -> tuple[list[dict], dict]:
    """
    LEO Quanta incremental strike engine:
    - Excludes the 9:15 candle from day-low / setup tracking ONLY for that day if (high - low) > big_915_points.
    - Tracks day low as price moves down; when a subsequent candle (1..max_wait_candles) breaks above low_bar_high
      (or reclaims a swept pivot), forms entry signal with SL at low candle low (subject to max_sl_pct).
    - Only takes entry when premium is within [min_premium, max_premium] (100..200).
    - Rejects duplicate entries at the exact same timestamp (on the same strike or in blocked_timestamps).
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
    state.setdefault("prev_day_low", None)
    state.setdefault("day_high", None)
    state.setdefault("low_bar_high", None)
    state.setdefault("swept_pivot", None)
    state.setdefault("low_bar_hammer", False)
    state.setdefault("low_bar", None)
    state.setdefault("confirmed", False)
    state.setdefault("trade_active", False)
    state.setdefault("entry_count", 0)
    state.setdefault("last_entry_ts", None)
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

    for idx, row in new_df.iterrows():
        state["bar_index"] += 1
        i = state["bar_index"]
        o, h, l, c = float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"])
        ts = row[ts_col] if ts_col is not None else idx
        state["last_ts"] = ts

        # Exclude 9:15 candle for that day ONLY if its range exceeds big_915_points (25 pts)
        is_first_or_915 = (i == 0) or _is_915_bar(ts)
        if is_first_or_915 and ((h - l) > big_915_points):
            continue

        state["day_high"] = h if state["day_high"] is None else max(state["day_high"], h)

        if state["entry_count"] > 0 and state["cooldown_counter"] > 0:
            state["cooldown_counter"] -= 1
        elif state["entry_count"] == 0:
            state["cooldown_counter"] = 0
            state["sl_cooldown_level"] = None

        if state["trade_active"]:
            state["max_active_high"] = max(state["max_active_high"], h) if state["max_active_high"] is not None else h
            if h >= state["target_price"]:
                state["closed_trades"].append(
                    _make_trade_row(strike_label, state, "TARGET HIT", state["potential_profit"], ts)
                )
                state["trade_active"] = False
                state["cooldown_counter"] = cooldown_period
                state["max_active_high"] = None
                state["prev_day_low"] = state["day_low"]
                state["day_low"] = l
                state["low_bar_high"] = h
                state["swept_pivot"] = find_swept_pivot_above_low(l, pivots, max_sweep_depth)
                state["low_bar_hammer"] = _is_valid_hammer(o, h, l, c)
                state["low_bar"] = i
                state["confirmed"] = False
                state["entry_level"] = None
                state["effective_sl"] = None
                state["target_price"] = None
            elif l < state["effective_sl"]:
                state["trade_active"] = False
                highest_move_pct = (
                    ((state["max_active_high"] - state["entry_level"]) / state["entry_level"]) * 100.0
                    if state["entry_level"] and state["max_active_high"] is not None
                    else 0.0
                )
                is_weak_auto_hidden = auto_hide_weak and (highest_move_pct < enforce_cooldown_move_pct)
                state["sl_cooldown_level"] = (
                    state["effective_sl"] * (1.0 - sl_cooldown_pct / 100.0)
                    if highest_move_pct >= enforce_cooldown_move_pct
                    else None
                )
                state["cooldown_counter"] = 0

                if is_weak_auto_hidden:
                    state["entry_count"] = max(0, state["entry_count"] - 1)
                else:
                    state["closed_trades"].append(
                        _make_trade_row(strike_label, state, "SL HIT", -state["exact_risk"], ts)
                    )

                state["prev_day_low"] = state["day_low"]
                state["day_low"] = l if (state["day_low"] is None or l < state["day_low"]) else state["day_low"]
                state["low_bar_high"] = h
                state["swept_pivot"] = find_swept_pivot_above_low(state["day_low"], pivots, max_sweep_depth)
                state["low_bar_hammer"] = _is_valid_hammer(o, h, l, c)
                state["low_bar"] = i
                state["confirmed"] = False
                state["entry_level"] = None
                state["effective_sl"] = None
                state["target_price"] = None
                state["max_active_high"] = None

        if state["entry_count"] > 0 and state["sl_cooldown_level"] is not None and l <= state["sl_cooldown_level"]:
            state["sl_cooldown_level"] = None

        if not state["trade_active"] and (state["day_low"] is None or l < state["day_low"]):
            if state["day_low"] is not None:
                state["prev_day_low"] = state["day_low"]
            state["day_low"] = l
            state["low_bar_high"] = h
            state["swept_pivot"] = find_swept_pivot_above_low(l, pivots, max_sweep_depth)
            state["low_bar_hammer"] = _is_valid_hammer(o, h, l, c)
            state["low_bar"] = i
            state["confirmed"] = False

        bars_since_low = (i - state["low_bar"]) if state["low_bar"] is not None else 0
        is_sweep_setup = state["swept_pivot"] is not None
        active_wait_max = pivot_reclaim_window if is_sweep_setup else max_wait_candles
        candle_color_ok = (not require_green) or (c > o)
        no_cooldown_active = (state["entry_count"] == 0) or (
            state["cooldown_counter"] == 0 and state["sl_cooldown_level"] is None
        )
        same_time_blocked = (
            ((state.get("last_entry_ts") is not None) and (ts == state.get("last_entry_ts")))
            or (blocked_timestamps is not None and ts in blocked_timestamps)
        )

        mode_a_trigger = is_sweep_setup and (c > state["swept_pivot"]) and (h > state["swept_pivot"])
        mode_b_trigger = (
            (not is_sweep_setup)
            and (state["day_low"] is not None)
            and (state["low_bar_high"] is not None)
            and has_clean_clearance_above_pivot(state["day_low"], pivots, min_buffer_above_pivot)
            and (h > state["low_bar_high"])
        )

        if (
            not same_time_blocked
            and not state["trade_active"]
            and not state["confirmed"]
            and state["day_low"] is not None
            and state["low_bar_high"] is not None
            and 1 <= bars_since_low <= active_wait_max
            and no_cooldown_active
            and l >= state["day_low"]
            and (mode_a_trigger or mode_b_trigger)
            and candle_color_ok
        ):
            entry_level = h
            if not (min_premium <= entry_level <= max_premium):
                continue

            pot_sl_pct = ((entry_level - state["day_low"]) / entry_level) * 100.0 if entry_level > 0 else 0.0
            effective_sl = (
                entry_level * (1.0 - max_sl_pct / 100.0) if pot_sl_pct > max_sl_pct else state["day_low"]
            )
            risk_pts = entry_level - effective_sl

            if risk_pts > 0:
                calc_lots = max(1, int(round((risk_per_trade / risk_pts) / lot_size)))
                calc_qty = calc_lots * lot_size
                exact_risk = risk_pts * calc_qty
                target_price = entry_level + (target_amount / calc_qty)
                potential_profit = (target_price - entry_level) * calc_qty

                cond1_above_pivot = pivot_p is not None and entry_level > pivot_p
                cond2_hammer = bool(state.get("low_bar_hammer", False))
                cond3_sl_is_low = (not require_unclamped_sl) or (effective_sl == state["day_low"])

                state["confirmed"] = True
                state["trade_active"] = True
                state["entry_count"] += 1
                state["last_entry_ts"] = ts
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
                state["entry_mode"] = "Pivot Sweep (A)" if mode_a_trigger else "Direct Breakout (B)"
                state["is_perfect"] = bool(cond1_above_pivot and cond2_hammer and cond3_sl_is_low)
                if blocked_timestamps is not None:
                    blocked_timestamps.add(ts)

        if (
            not state["trade_active"]
            and not state["confirmed"]
            and state["day_low"] is not None
            and bars_since_low >= active_wait_max
        ):
            state["confirmed"] = True
            state["low_bar_high"] = None
            if state["entry_count"] == 0:
                state["cooldown_counter"] = 0
                state["sl_cooldown_level"] = None

    all_trades = list(state["closed_trades"])
    if state["trade_active"] and state["entry_level"] is not None:
        all_trades.append(_make_trade_row(strike_label, state, "OPEN AT EOD", 0.0, "EOD Open"))

    return all_trades, state


def process_all_strikes_incremental(
    strikes_data: dict[str, pd.DataFrame],
    states: dict[str, dict],
    **kwargs,
) -> tuple[list[dict], dict[str, dict]]:
    """
    Runs all strikes (CE and PE) in priority order so that at any exact timestamp,
    only the first valid strike is selected and simultaneous entries at that exact timestamp
    on other strikes are rejected, while later timestamps can still trigger entries.
    """
    blocked_ts: set = set()
    for st in states.values():
        if st.get("last_entry_ts") is not None:
            blocked_ts.add(st["last_entry_ts"])

    combined_trades: list[dict] = []
    for strike_label, df in strikes_data.items():
        if strike_label not in states:
            continue
        trades, updated_state = process_strike_incremental(
            df=df,
            strike_label=strike_label,
            state=states[strike_label],
            blocked_timestamps=blocked_ts,
            **kwargs,
        )
        states[strike_label] = updated_state
        combined_trades.extend(trades)

    return combined_trades, states
