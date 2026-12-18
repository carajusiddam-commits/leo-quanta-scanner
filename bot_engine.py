import os
from datetime import datetime
from dhanhq import DhanContext, dhanhq


def get_dhan_client(client_id: str | None, access_token: str | None, proxy_url: str | None = None):
    """Initialize DhanHQ routed through TrueIP static IPv6 proxy."""
    if proxy_url:
        os.environ["HTTP_PROXY"] = proxy_url
        os.environ["HTTPS_PROXY"] = proxy_url
    if not client_id or not access_token:
        return None
    ctx = DhanContext(str(client_id), str(access_token))
    return dhanhq(ctx)


def get_account_funds(dhan) -> dict:
    """Fetch available margin/cash balance from Dhan."""
    if dhan is None:
        return {"ok": False, "available": 0.0, "utilized": 0.0, "error": "Missing credentials"}
    try:
        resp = dhan.get_fund_limits()
        data = resp.get("data", {}) if isinstance(resp, dict) else {}
        avail = data.get("availabelBalance")
        if avail is None:
            avail = data.get("availableBalance", 0.0)
        return {
            "ok": resp.get("status") == "success",
            "available": float(avail or 0.0),
            "utilized": float(data.get("utilizedAmount") or 0.0),
            "error": None if resp.get("status") == "success" else str(resp),
        }
    except Exception as e:
        return {"ok": False, "available": 0.0, "utilized": 0.0, "error": str(e)}


def get_order_book(dhan) -> list[dict]:
    """Fetch today's order book from Dhan."""
    if dhan is None:
        return []
    try:
        resp = dhan.get_order_list()
        if isinstance(resp, dict) and resp.get("status") == "success":
            return resp.get("data") or []
        return []
    except Exception:
        return []


def get_open_positions(dhan) -> list[dict]:
    """Fetch live open positions from Dhan."""
    if dhan is None:
        return []
    try:
        resp = dhan.get_positions()
        if isinstance(resp, dict) and resp.get("status") == "success":
            return resp.get("data") or []
        return []
    except Exception:
        return []


def evaluate_leo_quanta_row(
    row: dict,
    max_sweep_depth_pts: float = 15.0,
    pivot_reclaim_window: int = 8,
    min_buffer_above_pivot: float = 5.0,
    max_wait_candles: int = 4,
    require_green_breakout: bool = True,
) -> dict:
    """
    Modified LEO QUANTA entry evaluation (NO Yellow Candle, NO Smart Levels):
    - Mode A (Pivot Sweep & Reclaim): setup_low dipped below a pivot level (within max_sweep_depth_pts),
      and current candle (within pivot_reclaim_window) closes & trades above that pivot level.
    - Mode B (Clean Above-Pivot Breakout): setup_low has >= min_buffer_above_pivot clearance above
      nearest pivot below it, and candle #2..#max_wait_candles breaks above setup_high.
    - If setup window closes without entry: status = EXPIRED_NO_ENTRY with ZERO cooldown.
    """
    setup_low = float(row["setup_low"])
    setup_high = float(row["setup_high"])
    candle_open = float(row.get("open", setup_low))
    candle_close = float(row.get("close", row["ltp"]))
    ltp = float(row["ltp"])
    candle_no = int(row["candle_no"])
    pivot_ref = row.get("pivot_level")
    pivot_val = float(pivot_ref) if pivot_ref is not None else None

    green_ok = (not require_green_breakout) or (candle_close > candle_open)

    swept_pivot = None
    if pivot_val is not None and setup_low < pivot_val and (pivot_val - setup_low) <= max_sweep_depth_pts:
        swept_pivot = pivot_val

    has_clearance = True
    if swept_pivot is None and pivot_val is not None and pivot_val <= setup_low:
        has_clearance = (setup_low - pivot_val) >= min_buffer_above_pivot

    is_sweep = swept_pivot is not None
    wait_limit = pivot_reclaim_window if is_sweep else max_wait_candles

    if candle_no <= 1:
        status = "SETUP_LOW_MARKED"
        action = "WAIT_RECLAIM" if is_sweep else ("WAIT_C2_C4" if has_clearance else "TOO_CLOSE_TO_PIVOT")
        triggered = False
    elif candle_no <= wait_limit:
        if is_sweep:
            if candle_close > swept_pivot and ltp > swept_pivot and green_ok:
                status = "ENTRY_TRIGGERED_SWEEP"
                action = "BUY_LEO_QUANTA"
                triggered = True
            else:
                status = "WATCHING_PIVOT_RECLAIM"
                action = f"RECLAIM_ABOVE_{swept_pivot:.2f}"
                triggered = False
        else:
            if not has_clearance:
                status = "BLOCKED_NEAR_PIVOT"
                action = f"NEED_{min_buffer_above_pivot:.1f}PT_BUFFER"
                triggered = False
            elif ltp > setup_high and green_ok:
                status = "ENTRY_TRIGGERED_BREAKOUT"
                action = "BUY_LEO_QUANTA"
                triggered = True
            else:
                status = "WATCHING_BREAKOUT"
                action = f"BREAK_ABOVE_{setup_high:.2f}"
                triggered = False
    else:
        # Expired without entry -> hide/skip with ZERO cooldown
        status = "EXPIRED_NO_ENTRY (0 COOLDOWN)"
        action = "HIDDEN_NO_COOLDOWN"
        triggered = False

    return {
        **row,
        "entry_price": round(ltp if triggered else setup_high, 2),
        "stop_loss": round(setup_low, 2),
        "risk_pts": round(max(0.0, (ltp if triggered else setup_high) - setup_low), 2),
        "setup_type": "PIVOT_SWEEP" if is_sweep else "CLEAN_BREAKOUT",
        "status": status,
        "action": action,
        "triggered": triggered,
        "cooldown_bars": 0 if not triggered else None,
    }


def execute_leo_quanta_trade(
    dhan,
    signal_row: dict,
    quantity: int,
    state: dict,
    bot_active: bool = False,
    live_mode: bool = False,
    max_trades_per_day: int = 5,
    place_sl_order: bool = True,
    cooldown_bars_after_target: int = 5,
) -> dict:
    """
    Execute Paper or Real-Money BUY order for a triggered LEO QUANTA setup.
    Cooldown is only set after a real/paper trade enters (never when no entry occurred).
    """
    today = datetime.now().strftime("%Y-%m-%d")
    if state.get("trade_date") != today:
        state["trade_date"] = today
        state["executed_keys"] = set()
        state["daily_trades"] = 0
        state["cooldown_remaining"] = 0
        state["trade_log"] = []
        state["paper_positions"] = []

    sig_key = f"{today}_{signal_row['symbol']}_C{signal_row['candle_no']}_{signal_row['stop_loss']}"

    if not bot_active:
        return {"status": "BOT_OFF", "reason": "Bot Master Switch is OFF"}

    if not signal_row.get("triggered"):
        return {"status": "NO_ENTRY", "reason": f"No valid LEO QUANTA entry ({signal_row.get('status')})"}

    if sig_key in state["executed_keys"]:
        return {"status": "ALREADY_ENTERED", "reason": "Entry already taken for this setup"}

    if state["daily_trades"] >= max_trades_per_day:
        return {"status": "LIMIT_REACHED", "reason": f"Daily max trades ({max_trades_per_day}) reached"}

    if state.get("cooldown_remaining", 0) > 0:
        return {"status": "COOLDOWN_ACTIVE", "reason": f"Cooldown active ({state['cooldown_remaining']} bars left)"}

    entry_px = float(signal_row["entry_price"])
    sl_px = float(signal_row["stop_loss"])
    est_val = round(entry_px * int(quantity), 2)

    if not live_mode:
        trade_rec = {
            "time": datetime.now().strftime("%H:%M:%S"),
            "mode": "PAPER",
            "strategy": "LEO_QUANTA",
            "setup": signal_row.get("setup_type", "BREAKOUT"),
            "symbol": signal_row["symbol"],
            "candle": f"C{signal_row['candle_no']}",
            "qty": int(quantity),
            "entry": entry_px,
            "sl": sl_px,
            "value_inr": est_val,
            "status": "FILLED (PAPER)",
            "order_id": f"LQ-PPR-{len(state['trade_log']) + 1:03d}",
            "sl_order_id": "PAPER-SL" if place_sl_order else "-",
        }
        state["executed_keys"].add(sig_key)
        state["daily_trades"] += 1
        state["cooldown_remaining"] = int(cooldown_bars_after_target)
        state["trade_log"].insert(0, trade_rec)
        state["paper_positions"].append({
            "symbol": signal_row["symbol"],
            "strategy": "LEO_QUANTA",
            "qty": int(quantity),
            "entry": entry_px,
            "sl": sl_px,
            "ltp": float(signal_row["ltp"]),
            "mode": "PAPER",
        })
        return {"status": "SUCCESS", "trade": trade_rec}

    if dhan is None:
        return {"status": "ERROR", "reason": "Dhan client not initialized"}

    corr_id = f"lq_{datetime.now().strftime('%H%M%S')}_{signal_row['security_id']}"[-30:]
    entry_resp = dhan.place_order(
        security_id=str(signal_row["security_id"]),
        exchange_segment=str(signal_row["exchange_segment"]),
        transaction_type="BUY",
        quantity=int(quantity),
        order_type="MARKET",
        product_type="INTRADAY",
        validity="DAY",
        correlation_id=corr_id,
    )

    order_id = (entry_resp.get("data") or {}).get("orderId") if isinstance(entry_resp, dict) else None
    api_ok = isinstance(entry_resp, dict) and entry_resp.get("status") == "success"

    sl_order_id = None
    if place_sl_order and api_ok and order_id:
        sl_trig = round(sl_px, 1)
        sl_lim = round(max(0.05, sl_trig - 1.0), 1)
        sl_resp = dhan.place_order(
            security_id=str(signal_row["security_id"]),
            exchange_segment=str(signal_row["exchange_segment"]),
            transaction_type="SELL",
            quantity=int(quantity),
            order_type="STOP_LOSS",
            product_type="INTRADAY",
            validity="DAY",
            price=sl_lim,
            trigger_price=sl_trig,
            correlation_id=f"{corr_id[:26]}_sl",
        )
        sl_order_id = (sl_resp.get("data") or {}).get("orderId") if isinstance(sl_resp, dict) else None

    trade_rec = {
        "time": datetime.now().strftime("%H:%M:%S"),
        "mode": "REAL_MONEY",
        "strategy": "LEO_QUANTA",
        "setup": signal_row.get("setup_type", "BREAKOUT"),
        "symbol": signal_row["symbol"],
        "candle": f"C{signal_row['candle_no']}",
        "qty": int(quantity),
        "entry": entry_px,
        "sl": sl_px,
        "value_inr": est_val,
        "status": "LIVE_PLACED" if api_ok else f"REJECTED: {entry_resp}",
        "order_id": order_id or "-",
        "sl_order_id": sl_order_id or "-",
    }
    if api_ok:
        state["executed_keys"].add(sig_key)
        state["daily_trades"] += 1
        state["cooldown_remaining"] = int(cooldown_bars_after_target)
    state["trade_log"].insert(0, trade_rec)
    return {"status": "SUCCESS" if api_ok else "FAILED", "trade": trade_rec}
