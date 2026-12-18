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
    live_enabled: bool = False,
    max_trades_per_day: int = 3,
    place_sl_order: bool = True,
):
    """Execute a live BUY order on Dhan with strict safety guards."""
    today = datetime.now().strftime("%Y-%m-%d")
    if state.get("trade_date") != today:
        state["trade_date"] = today
        state["executed_keys"] = set()
        state["daily_trades"] = 0
        state["trade_log"] = []

    if signal_key in state["executed_keys"]:
        return {"status": "SKIPPED", "reason": "Setup already traded today"}

    if state["daily_trades"] >= max_trades_per_day:
        return {"status": "BLOCKED", "reason": f"Daily limit ({max_trades_per_day}) reached"}

    if not live_enabled:
        log = {
            "time": datetime.now().strftime("%H:%M:%S"),
            "signal": signal_key,
            "qty": int(quantity),
            "entry": signal["entry_price"],
            "sl": signal["stop_loss"],
            "status": "DRY_RUN",
            "order_id": "-",
        }
        state["executed_keys"].add(signal_key)
        state["trade_log"].append(log)
        return log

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
