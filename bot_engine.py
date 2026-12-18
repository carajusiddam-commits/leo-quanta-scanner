import os
from datetime import datetime
from dhanhq import DhanContext, dhanhq


def get_dhan_client(client_id: str, access_token: str, proxy_url: str | None = None):
    """Initialize DhanHQ routed through your TrueIP static IPv6 proxy."""
    if proxy_url:
        os.environ["HTTP_PROXY"] = proxy_url
        os.environ["HTTPS_PROXY"] = proxy_url
    ctx = DhanContext(client_id, access_token)
    return dhanhq(ctx)


def get_account_funds(dhan: dhanhq) -> dict:
    """Fetch available cash/margin balance from Dhan."""
    try:
        resp = dhan.get_fund_limits()
        data = resp.get("data", {}) if isinstance(resp, dict) else {}
        return {
            "ok": resp.get("status") == "success",
            "available": float(data.get("availabelBalance") or data.get("availableBalance") or 0.0),
            "utilized": float(data.get("utilizedAmount") or 0.0),
            "raw": resp,
        }
    except Exception as e:
        return {"ok": False, "available": 0.0, "utilized": 0.0, "error": str(e)}


def get_order_book(dhan: dhanhq) -> list[dict]:
    """Fetch today's order book from Dhan."""
    try:
        resp = dhan.get_order_list()
        if isinstance(resp, dict) and resp.get("status") == "success":
            return resp.get("data") or []
        return []
    except Exception:
        return []


def get_open_positions(dhan: dhanhq) -> list[dict]:
    """Fetch live open positions from Dhan."""
    try:
        resp = dhan.get_positions()
        if isinstance(resp, dict) and resp.get("status") == "success":
            return resp.get("data") or []
        return []
    except Exception:
        return []


def check_leo_quanta_entry(candles: list[dict]):
    """
    Pure LEO QUANTA entry rule:
    - candles[0]: setup (low) candle -> SL = low, Trigger = high
    - Checks ONLY candles[1] (2nd), candles[2] (3rd), and candles[3] (4th)
    - Returns None if no breakout (expired/hidden — never takes 5th candle)
    """
    if len(candles) < 2:
        return None

    setup = candles[0]
    trigger_high = float(setup["high"])
    sl_low = float(setup["low"])

    for idx in range(1, min(len(candles), 4)):
        c = candles[idx]
        if float(c["high"]) > trigger_high:
            return {
                "strategy": "LEO_QUANTA",
                "trigger_candle_no": idx + 1,  # 2, 3, or 4
                "entry_price": trigger_high,
                "stop_loss": sl_low,
                "risk_points": round(trigger_high - sl_low, 2),
                "trigger_time": c.get("time", datetime.now().strftime("%H:%M:%S")),
            }

    return None


def place_real_order(
    dhan: dhanhq,
    security_id: str,
    exchange_segment: str,
    quantity: int,
    signal: dict,
    signal_key: str,
    state: dict,
    bot_active: bool = False,
    live_mode: bool = False,
    max_trades_per_day: int = 3,
    place_sl_order: bool = True,
):
    """Execute a Paper or Real-Money BUY order on Dhan with strict safety guards."""
    today = datetime.now().strftime("%Y-%m-%d")
    if state.get("trade_date") != today:
        state["trade_date"] = today
        state["executed_keys"] = set()
        state["daily_trades"] = 0
        state["trade_log"] = []
        state["paper_positions"] = []

    if not bot_active:
        return {"status": "BOT_OFF", "reason": "Bot switch is OFF"}

    if signal_key in state["executed_keys"]:
        return {"status": "SKIPPED", "reason": "Setup already traded today"}

    if state["daily_trades"] >= max_trades_per_day:
        return {"status": "BLOCKED", "reason": f"Daily limit ({max_trades_per_day}) reached"}

    # PAPER TRADING MODE (no real money order sent)
    if not live_mode:
        log = {
            "time": datetime.now().strftime("%H:%M:%S"),
            "mode": "PAPER",
            "signal": signal_key,
            "qty": int(quantity),
            "entry": signal["entry_price"],
            "sl": signal["stop_loss"],
            "status": "PAPER_FILLED",
            "order_id": f"PAPER-{len(state['trade_log']) + 1}",
        }
        state["executed_keys"].add(signal_key)
        state["daily_trades"] += 1
        state["trade_log"].append(log)
        state["paper_positions"].append(log)
        return log

    # REAL MONEY MODE (live DhanHQ order through TrueIP static IPv6)
    corr_id = f"lq_{datetime.now().strftime('%H%M%S')}_{security_id}"[-30:]

    entry_resp = dhan.place_order(
        security_id=str(security_id),
        exchange_segment=exchange_segment,
        transaction_type="BUY",
        quantity=int(quantity),
        order_type="MARKET",
        product_type="INTRADAY",
        validity="DAY",
        correlation_id=corr_id,
    )

    order_id = (entry_resp.get("data") or {}).get("orderId")
    status = entry_resp.get("status", "failure")

    sl_order_id = None
    if place_sl_order and status == "success" and order_id:
        sl_price = round(float(signal["stop_loss"]), 1)
        limit_price = round(max(0.05, sl_price - 1.0), 1)
        sl_resp = dhan.place_order(
            security_id=str(security_id),
            exchange_segment=exchange_segment,
            transaction_type="SELL",
            quantity=int(quantity),
            order_type="STOP_LOSS",
            product_type="INTRADAY",
            validity="DAY",
            price=limit_price,
            trigger_price=sl_price,
            correlation_id=f"{corr_id[:26]}_sl",
        )
        sl_order_id = (sl_resp.get("data") or {}).get("orderId")

    if status == "success":
        state["executed_keys"].add(signal_key)
        state["daily_trades"] += 1

    log = {
        "time": datetime.now().strftime("%H:%M:%S"),
        "mode": "REAL_MONEY",
        "signal": signal_key,
        "qty": int(quantity),
        "entry": signal["entry_price"],
        "sl": signal["stop_loss"],
        "status": "LIVE_SENT" if status == "success" else f"ERROR: {entry_resp}",
        "order_id": order_id or "-",
        "sl_order_id": sl_order_id or "-",
    }
    state["trade_log"].append(log)
    return log
