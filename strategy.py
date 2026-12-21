import pandas as pd


def is_valid_hammer_candle(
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


_is_valid_hammer = is_valid_hammer_candle


def compute_pivots(ph: float, pl: float, pc: float) -> list[float]:
    p = (ph + pl + pc) / 3.0
    return [
        p,                      # 0: P
        2.0 * p - pl,           # 1: R1
        p + (ph - pl),          # 2: R2
        2.0 * p - ph,           # 3: S1
        p - (ph - pl),          # 4: S2
        pl - 2.0 * (ph - p),    # 5: S3
        pc,                     # 6: PDC
        pc / 2.0,               # 7: PDC / 2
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


def compute_smart_levels(prev_close: float, sl_points: float = 10.0) -> dict[str, dict[str, float]]:
    pc = float(prev_close)
    support = pc / 2.0
    main_lvl = pc
    upper = main_lvl + (main_lvl - support)
    sl_pts = float(sl_points)
    return {
        "E1_SUPPORT": {"entry": round(support, 2), "sl": round(support - sl_pts, 2)},
        "E2_MAIN": {"entry": round(main_lvl, 2), "sl": round(main_lvl - sl_pts, 2)},
        "E3_UPPER": {"entry": round(upper, 2), "sl": round(upper - sl_pts, 2)},
    }


def is_valid_yellow_candle(
    o: float,
    h: float,
    l: float,
    c: float,
    max_range_pct: float = 10.0,
    mintick: float = 0.05,
) -> bool:
    open_ticks = int(round(o / mintick))
    close_ticks = int(round(c / mintick))
    high_ticks = int(round(h / mintick))
    low_ticks = int(round(l / mintick))

    has_upper_wick = high_ticks > max(open_ticks, close_ticks)
    has_lower_wick = low_ticks < min(open_ticks, close_ticks)
    range_pct = ((h - l) / h) * 100.0 if h > 0 else 0.0
    return (
        high_ticks > low_ticks
        and not (has_upper_wick and has_lower_wick)
        and range_pct <= max_range_pct
    )


def evaluate_yellow_candle_session(
    df: pd.DataFrame,
    risk_amount: float = 2500.0,
    lot_size: int = 65,
    max_range_pct: float = 10.0,
    mintick: float = 0.05,
) -> dict:
    if df is None or df.empty:
        return {"selected": False, "triggered": False, "entries": [], "net_pnl": 0.0}

    ts_col = next((col for col in ("timestamp", "datetime", "time", "start_time") if col in df.columns), None)
    selected_idx = None
    yc_entry = None
    yc_sl = None
    yc_risk_d = None
    yc_qty = 0
    yc_lots = 0
    yc_actual_risk = 0.0

    rows = list(df.iterrows())
    for pos, (_, row) in enumerate(rows):
        o, h, l, c = float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"])
        if is_valid_yellow_candle(o, h, l, c, max_range_pct=max_range_pct, mintick=mintick):
            risk_d = h - l
            if risk_d > 0:
                selected_idx = pos
                yc_entry = h
                yc_sl = l
                yc_risk_d = risk_d
                raw_qty = float(risk_amount) / risk_d
                yc_lots = max(1, int(raw_qty / lot_size + 0.5))
                yc_qty = yc_lots * lot_size
                yc_actual_risk = yc_qty * risk_d
                break

    if selected_idx is None or yc_entry is None or yc_sl is None or yc_risk_d is None:
        return {"selected": False, "triggered": False, "entries": [], "net_pnl": 0.0}

    trade_open = False
    armed = True
    triggered = False
    cur_max_r = 0
    entries: list[dict] = []

    for pos in range(selected_idx + 1, len(rows)):
        _, row = rows[pos]
        h, l = float(row["high"]), float(row["low"])
        ts = row[ts_col] if ts_col is not None else pos

        if not trade_open and armed and h > yc_entry:
            trade_open = True
            armed = False
            triggered = True
            cur_max_r = 0
            entries.append({"entry_time": ts, "entry": round(yc_entry, 2), "sl": round(yc_sl, 2), "max_r": 0, "sl_hit": False})

        if trade_open:
            for r in range(2, 11):
                if h >= (yc_entry + r * yc_risk_d):
                    cur_max_r = max(cur_max_r, r)
                    entries[-1]["max_r"] = cur_max_r

            if l < yc_sl:
                entries[-1]["sl_hit"] = True
                trade_open = False
                cur_max_r = 0
                armed = False
        elif not armed and l < yc_entry:
            armed = True

    booked_profit = 0.0
    booked_loss = 0.0
    for e in entries:
        m_r = e["max_r"]
        t_cnt = (m_r - 1) if m_r >= 2 else 0
        if t_cnt > 0:
            e["profit"] = round(yc_qty * (m_r * yc_risk_d), 0)
            booked_profit += e["profit"]
        else:
            e["profit"] = 0.0
        if e["sl_hit"]:
            e["loss"] = round(yc_actual_risk, 0)
            booked_loss += e["loss"]
        else:
            e["loss"] = 0.0

    return {
        "selected": True,
        "triggered": triggered,
        "entry": round(yc_entry, 2),
        "sl": round(yc_sl, 2),
        "lots": yc_lots,
        "qty": yc_qty,
        "entries": entries,
        "booked_profit": round(booked_profit, 0),
        "booked_loss": round(booked_loss, 0),
        "net_pnl": round(booked_profit - booked_loss, 0),
    }


def select_atm_strike(
    mode: str = "Auto (Previous Day Closing)",
    prev_close: float | None = None,
    spot_915_open: float | None = None,
    manual_strike: int | None = None,
    step: int = 50,
) -> int:
    step = max(1, int(step))
    m = (mode or "").strip()

    if m == "Manual" and manual_strike is not None:
        return int(manual_strike)

    if m == "Auto (9:15 AM Spot Open)":
        ref = spot_915_open if spot_915_open is not None else prev_close
    else:
        ref = prev_close if prev_close is not None else spot_915_open

    if ref is None:
        return int(manual_strike) if manual_strike is not None else 25750

    return int(round(float(ref) / step) * step)


def filter_lowest_level_in_range(
    candidates: list[dict],
    min_prem: float = 100.0,
    max_prem: float = 200.0,
) -> list[dict]:
    in_range = [
        c for c in candidates
        if c.get("entry_level") is not None and (min_prem <= float(c["entry_level"]) <= max_prem)
    ]
    if not in_range:
        return []
    return [min(in_range, key=lambda c: float(c["entry_level"]))]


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


def init_strike_state(prev_high: float, prev_low: float, prev_close: float, sl_points: float = 10.0) -> dict:
    pivots = compute_pivots(prev_high, prev_low, prev_close)
    smart_lvls = compute_smart_levels(prev_close, sl_points=sl_points)
    return {
        "last_ts": None,
        "bar_index": -1,
        "pivots": pivots,
        "pivot_p": pivots[0],
        "smart_levels": smart_lvls,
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


def _is_new_trading_day(prev_ts, cur_ts) -> bool:
    if prev_ts is None:
        return True
    try:
        return pd.Timestamp(cur_ts).date() != pd.Timestamp(prev_ts).date()
    except Exception:
        return False


def _activate_entry(
    state: dict,
    ts,
    i: int,
    h: float,
    entry_level: float,
    mode_a_trigger: bool,
    pivot_p,
    lot_size: int,
    risk_per_trade: float,
    target_amount: float,
    max_sl_pct: float,
    require_unclamped_sl: bool,
) -> bool:
    pot_sl_pct = ((entry_level - state["day_low"]) / entry_level) * 100.0 if entry_level > 0 else 0.0
    effective_sl = (
        entry_level * (1.0 - max_sl_pct / 100.0) if pot_sl_pct > max_sl_pct else state["day_low"]
    )
    risk_pts = entry_level - effective_sl
    if risk_pts <= 0:
        return False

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
    return True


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
    allowed_entries_by_ts: dict | None = None,
) -> tuple[list[dict], dict]:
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

    prev_bar_ts = state.get("last_ts")

    for idx, row in new_df.iterrows():
        state["bar_index"] += 1
        i = state["bar_index"]
        o, h, l, c = float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"])
        ts = row[ts_col] if ts_col is not None else idx

        if _is_new_trading_day(prev_bar_ts, ts):
            state["day_low"] = None
            state["prev_day_low"] = None
            state["day_high"] = None
            state["low_bar_high"] = None
            state["swept_pivot"] = None
            state["low_bar_hammer"] = False
            state["low_bar"] = None
            state["confirmed"] = False
            state["trade_active"] = False
            state["cooldown_counter"] = 0
            state["sl_cooldown_level"] = None
            state["max_active_high"] = None

        state["last_ts"] = ts
        prev_bar_ts = ts

        is_915 = _is_915_bar(ts) or (i == 0 and ts_col is None)
        if is_915 and ((h - l) > big_915_points):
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
                state["low_bar_hammer"] = is_valid_hammer_candle(o, h, l, c)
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
                state["day_low"] = l
                state["low_bar_high"] = h
                state["swept_pivot"] = find_swept_pivot_above_low(l, pivots, max_sweep_depth)
                state["low_bar_hammer"] = is_valid_hammer_candle(o, h, l, c)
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
            state["low_bar_hammer"] = is_valid_hammer_candle(o, h, l, c)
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

        entry_level = h
        in_range = min_premium <= entry_level <= max_premium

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
            and in_range
        ):
            if allowed_entries_by_ts is not None:
                winner_strike = allowed_entries_by_ts.get(ts)
                if winner_strike != strike_label:
                    continue

            activated = _activate_entry(
                state=state,
                ts=ts,
                i=i,
                h=h,
                entry_level=entry_level,
                mode_a_trigger=mode_a_trigger,
                pivot_p=pivot_p,
                lot_size=lot_size,
                risk_per_trade=risk_per_trade,
                target_amount=target_amount,
                max_sl_pct=max_sl_pct,
                require_unclamped_sl=require_unclamped_sl,
            )
            if activated and blocked_timestamps is not None:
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
    min_premium: float = 100.0,
    max_premium: float = 200.0,
    max_sweep_depth: float = 15.0,
    pivot_reclaim_window: int = 8,
    min_buffer_above_pivot: float = 5.0,
    max_wait_candles: int = 4,
    require_green: bool = True,
    big_915_points: float = 25.0,
    **kwargs,
) -> tuple[list[dict], dict[str, dict]]:
    candidates_by_ts: dict[object, list[dict]] = {}

    for strike_label, df in strikes_data.items():
        if df is None or df.empty or strike_label not in states:
            continue
        st = states[strike_label]
        ts_col = next((col for col in ("timestamp", "datetime", "time", "start_time") if col in df.columns), None)
        last_ts = st.get("last_ts")
        sub_df = df[df[ts_col] > last_ts] if (last_ts is not None and last_ts != "" and ts_col is not None) else df

        pivots = st.get("pivots") or compute_pivots(0.0, 0.0, 0.0)
        sim_low = st.get("day_low")
        sim_low_high = st.get("low_bar_high")
        sim_swept = st.get("swept_pivot")
        sim_low_bar = st.get("low_bar")
        sim_confirmed = bool(st.get("confirmed", False))
        sim_trade_active = bool(st.get("trade_active", False))
        sim_entry_count = int(st.get("entry_count", 0))
        sim_cd = int(st.get("cooldown_counter", 0))
        sim_sl_cd = st.get("sl_cooldown_level")
        sim_tgt = st.get("target_price")
        sim_sl = st.get("effective_sl")
        sim_bar_idx = int(st.get("bar_index", -1))

        for idx, row in sub_df.iterrows():
            sim_bar_idx += 1
            o, h, l, c = float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"])
            ts = row[ts_col] if ts_col is not None else idx

            is_915 = _is_915_bar(ts) or (sim_bar_idx == 0 and ts_col is None)
            if is_915 and ((h - l) > big_915_points):
                continue

            if sim_entry_count > 0 and sim_cd > 0:
                sim_cd -= 1
            elif sim_entry_count == 0:
                sim_cd = 0
                sim_sl_cd = None

            if sim_trade_active:
                if sim_tgt is not None and h >= sim_tgt:
                    sim_trade_active = False
                    sim_cd = int(kwargs.get("cooldown_period", 5))
                    sim_low, sim_low_high = l, h
                    sim_swept = find_swept_pivot_above_low(l, pivots, max_sweep_depth)
                    sim_low_bar, sim_confirmed = sim_bar_idx, False
                elif sim_sl is not None and l < sim_sl:
                    sim_trade_active = False
                    sim_cd = 0
                    sim_low, sim_low_high = l, h
                    sim_swept = find_swept_pivot_above_low(l, pivots, max_sweep_depth)
                    sim_low_bar, sim_confirmed = sim_bar_idx, False

            if sim_entry_count > 0 and sim_sl_cd is not None and l <= sim_sl_cd:
                sim_sl_cd = None

            if not sim_trade_active and (sim_low is None or l < sim_low):
                sim_low, sim_low_high = l, h
                sim_swept = find_swept_pivot_above_low(l, pivots, max_sweep_depth)
                sim_low_bar, sim_confirmed = sim_bar_idx, False

            bars_since_low = (sim_bar_idx - sim_low_bar) if sim_low_bar is not None else 0
            is_sweep = sim_swept is not None
            wait_max = pivot_reclaim_window if is_sweep else max_wait_candles
            color_ok = (not require_green) or (c > o)
            cd_ok = (sim_entry_count == 0) or (sim_cd == 0 and sim_sl_cd is None)

            mode_a = is_sweep and (c > sim_swept) and (h > sim_swept)
            mode_b = (
                (not is_sweep)
                and (sim_low is not None)
                and (sim_low_high is not None)
                and has_clean_clearance_above_pivot(sim_low, pivots, min_buffer_above_pivot)
                and (h > sim_low_high)
            )

            if (
                not sim_trade_active
                and not sim_confirmed
                and sim_low is not None
                and sim_low_high is not None
                and 1 <= bars_since_low <= wait_max
                and cd_ok
                and l >= sim_low
                and (mode_a or mode_b)
                and color_ok
                and (min_premium <= h <= max_premium)
            ):
                candidates_by_ts.setdefault(ts, []).append(
                    {"strike": strike_label, "entry_level": h, "ts": ts}
                )
                sim_confirmed = True
                sim_trade_active = True
                sim_entry_count += 1
            elif (
                not sim_trade_active
                and not sim_confirmed
                and sim_low is not None
                and bars_since_low >= wait_max
            ):
                sim_confirmed = True
                sim_low_high = None

    allowed_entries_by_ts: dict[object, str] = {}
    for ts, cands in candidates_by_ts.items():
        chosen = filter_lowest_level_in_range(cands, min_prem=min_premium, max_prem=max_premium)
        if chosen:
            allowed_entries_by_ts[ts] = chosen[0]["strike"]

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
            min_premium=min_premium,
            max_premium=max_premium,
            max_sweep_depth=max_sweep_depth,
            pivot_reclaim_window=pivot_reclaim_window,
            min_buffer_above_pivot=min_buffer_above_pivot,
            max_wait_candles=max_wait_candles,
            require_green=require_green,
            big_915_points=big_915_points,
            blocked_timestamps=blocked_ts,
            allowed_entries_by_ts=allowed_entries_by_ts,
            **kwargs,
        )
        states[strike_label] = updated_state
        combined_trades.extend(trades)

    return combined_trades, states
