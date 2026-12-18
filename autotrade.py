"""
autotrade.py  -  Paper / Real auto-buy for LEO QUANTA scanner
Buys EVERY entry the scanner shows, waits for SL or Target, shows Order Book + Day P&L.
Place this file next to app.py.
"""
import json
import os
from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

OFF, PAPER, REAL = "off", "paper", "real"


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
def _now_ist() -> datetime:
    return datetime.utcnow() + timedelta(hours=5, minutes=30)


def _market_live() -> bool:
    n = _now_ist()
    m = n.hour * 60 + n.minute
    return n.weekday() < 5 and (9 * 60 + 15) <= m <= (15 * 60 + 30)


def _tick(x: float) -> float:
    return round(round(float(x) / 0.05) * 0.05, 2)


def _pnl_html(v: float) -> str:
    if v > 0:
        return f"<span class='pnl-pos'>+₹{v:,.0f}</span>"
    if v < 0:
        return f"<span class='pnl-neg'>-₹{abs(v):,.0f}</span>"
    return "<span class='pnl-neu'>₹0</span>"


def _orders_file(date_str: str) -> str:
    return f"real_orders_{date_str}.json"


def _load_orders(date_str: str) -> list:
    try:
        with open(_orders_file(date_str), "r") as f:
            return json.load(f)
    except Exception:
        return []


def _save_orders(date_str: str, orders: list):
    try:
        with open(_orders_file(date_str), "w") as f:
            json.dump(orders, f, indent=1, default=str)
    except Exception:
        pass


# ----------------------------------------------------------------------------
# sidebar
# ----------------------------------------------------------------------------
def sidebar_controls() -> dict:
    """Call inside `with st.sidebar:` at the end. Returns config dict."""
    cfg = {"mode": OFF, "armed": False}
    with st.expander("🤖 Auto-Buy Every Entry", expanded=True):
        choice = st.radio(
            "Trading Mode",
            ["Off", "📝 Paper Trading", "💸 Real Trading"],
            index=0,
            help="Paper = virtual buy of every scanner entry. Real = live orders in your Dhan account.",
        )
        if choice.startswith("📝"):
            cfg["mode"] = PAPER
        elif choice.startswith("💸"):
            cfg["mode"] = REAL
            st.warning("REAL mode places LIVE orders with real money. Test in Paper first.")
            ok1 = st.checkbox("I understand real orders will be placed")
            ok2 = st.text_input("Type REAL to arm").strip().upper() == "REAL"
            cfg["armed"] = bool(ok1 and ok2)
            cfg["max_orders"] = int(st.number_input("Max real orders per day", 1, 50, 6))
            cfg["max_loss"] = float(st.number_input("Stop auto-buy if day loss reaches (₹)", 500, 200000, 5000, step=500))
            cfg["max_age_min"] = int(st.number_input("Only buy entries not older than (minutes)", 1, 10, 2))
            cfg["buffer_pct"] = float(st.number_input("Limit buffer above entry (%)", 0.0, 5.0, 0.5, step=0.25))
            if not cfg["armed"]:
                st.info("Not armed yet - no orders will be sent.")
            st.caption("Keep 'Auto-Update Every 1 Min' ON so new entries are caught live.")
    return cfg


# ----------------------------------------------------------------------------
# PAPER
# ----------------------------------------------------------------------------
def build_paper_book(df_trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for i, r in df_trades.reset_index(drop=True).iterrows():
        status = r["Status"]
        if status == "TARGET HIT":
            st_txt = "CLOSED - TARGET"
        elif status == "SL HIT":
            st_txt = "CLOSED - SL"
        else:
            st_txt = "OPEN - WAITING SL/TARGET"
        rows.append({
            "Order ID": f"PAPER-{i+1:03d}",
            "Time": r["Entry Time"],
            "Strike": r["Strike"],
            "Side": "BUY",
            "Qty": int(r["Qty"]),
            "Buy Price": float(r["Entry"]),
            "SL": float(r["SL"]),
            "Target": float(r["Target"]),
            "Status": st_txt,
            "Exit Time": r["Exit Time"],
            "P&L": float(r["P&L (₹)"]),
        })
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------
# REAL
# ----------------------------------------------------------------------------
def _broker_day_pnl(dhan):
    """Returns (realized, unrealized) from Dhan positions, or None on failure."""
    try:
        res = dhan.get_positions()
        if res.get("status") != "success":
            return None
        data = res.get("data") or []
        real = sum(float(p.get("realizedProfit", 0) or 0) for p in data)
        unreal = sum(float(p.get("unrealizedProfit", 0) or 0) for p in data)
        return real, unreal
    except Exception:
        return None


def _refresh_status(dhan, orders: list):
    for o in orders:
        if not o.get("order_id") or o["status"] in ("REJECTED", "CANCELLED", "TRADED"):
            continue
        try:
            res = dhan.get_order_by_id(o["order_id"])
            d = res.get("data")
            if isinstance(d, list) and d:
                d = d[0]
            if isinstance(d, dict) and d.get("orderStatus"):
                o["status"] = str(d["orderStatus"]).upper()
        except Exception:
            pass


def place_real_orders(dhan, df_trades, cfg, scan_date, date_str):
    orders = _load_orders(date_str)
    msgs = []
    if not cfg.get("armed"):
        msgs.append("Real mode is not armed (tick the box and type REAL).")
        return orders, msgs
    if scan_date != _now_ist().date():
        msgs.append("Real orders are only placed when Scan Date is TODAY.")
        return orders, msgs
    if not _market_live():
        msgs.append("Market is closed - no real orders placed.")
        return orders, msgs

    keys = {o["key"] for o in orders}
    pnl = _broker_day_pnl(dhan)
    day_loss_hit = bool(pnl and (pnl[0] + pnl[1]) <= -cfg["max_loss"])
    if day_loss_hit:
        msgs.append(f"Day loss limit ₹{cfg['max_loss']:,.0f} reached - auto-buy stopped.")

    now = _now_ist()
    now_min = now.hour * 60 + now.minute

    for _, r in df_trades.iterrows():
        if r["Status"] != "OPEN AT EOD":
            continue  # already finished in scan -> too late to buy
        key = f"{date_str}|{r['Strike']}|{r['Entry Time']}"
        if key in keys:
            continue
        try:
            hh, mm = str(r["Entry Time"]).split(":")
            age = now_min - (int(hh) * 60 + int(mm))
        except Exception:
            continue
        if age < 0 or age > cfg["max_age_min"]:
            continue
        if day_loss_hit or len(orders) >= cfg["max_orders"]:
            if len(orders) >= cfg["max_orders"]:
                msgs.append("Max real orders per day reached.")
            break

        entry = float(r["Entry"])
        limit_px = _tick(entry * (1 + cfg["buffer_pct"] / 100.0))
        try:
            res = dhan.place_super_order(
                security_id=str(r["SecId"]),
                exchange_segment=str(r["ExchSeg"]),
                transaction_type="BUY",
                quantity=int(r["Qty"]),
                order_type="LIMIT",
                product_type="INTRADAY",
                price=limit_px,
                targetPrice=_tick(r["Target"]),
                stopLossPrice=_tick(r["SL"]),
                trailingJump=0,
            )
        except Exception as e:  # noqa
            res = {"status": "failure", "remarks": str(e)}

        ok = isinstance(res, dict) and res.get("status") == "success"
        oid = ""
        if ok:
            d = res.get("data") or {}
            oid = str(d.get("orderId", "")) if isinstance(d, dict) else ""
        orders.append({
            "key": key,
            "time": r["Entry Time"],
            "strike": r["Strike"],
            "qty": int(r["Qty"]),
            "price": limit_px,
            "sl": _tick(r["SL"]),
            "target": _tick(r["Target"]),
            "order_id": oid,
            "status": "PLACED" if ok else "REJECTED",
            "remarks": "" if ok else str(res)[:160],
        })
        keys.add(key)

    _refresh_status(dhan, orders)
    _save_orders(date_str, orders)
    return orders, msgs


# ----------------------------------------------------------------------------
# rendering
# ----------------------------------------------------------------------------
def _section(title, badge, badge_cls="badge-green"):
    st.markdown(
        f'<div class="lq-section-header"><span class="lq-section-title">{title}</span>'
        f'<span class="lq-section-badge {badge_cls}">{badge}</span></div>',
        unsafe_allow_html=True,
    )


def _table(headers, rows_html):
    st.markdown(
        "<div class='lq-table-wrap'><table class='lq-table'><thead><tr>"
        + "".join(f"<th>{h}</th>" for h in headers)
        + "</tr></thead><tbody>" + "".join(rows_html) + "</tbody></table></div>",
        unsafe_allow_html=True,
    )


def _render_paper(df_trades):
    _section("📝 Paper Trading - Order Book", "VIRTUAL BUY OF EVERY ENTRY", "badge-blue")
    if df_trades.empty:
        st.info("No scanner entries yet - nothing bought.")
        return
    book = build_paper_book(df_trades)
    tot = len(book)
    tgt = int(book["Status"].str.contains("TARGET").sum())
    slc = int(book["Status"].str.contains("SL").sum())
    opn = int(book["Status"].str.startswith("OPEN").sum())
    day_pnl = float(book["P&L"].sum())

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Orders Bought", tot)
    c2.metric("Target Hit", tgt)
    c3.metric("SL Hit", slc)
    c4.metric("Open (waiting)", opn)
    c5.metric("DAY P&L", f"₹{day_pnl:,.0f}", delta=f"{day_pnl:,.0f}")

    rows = []
    for _, r in book.iterrows():
        cls = "row-target" if "TARGET" in r["Status"] else ("row-sl" if "SL" in r["Status"] else "row-open")
        chip = "chip-target" if "TARGET" in r["Status"] else ("chip-sl" if "SL" in r["Status"] else "chip-open")
        rows.append(
            f"<tr class='{cls}'><td>{r['Order ID']}</td><td>{r['Time']}</td><td><b>{r['Strike']}</b></td>"
            f"<td><span class='chip chip-ce'>BUY</span></td><td>{r['Qty']}</td>"
            f"<td>₹{r['Buy Price']:,.2f}</td><td class='val-red'>₹{r['SL']:,.2f}</td>"
            f"<td class='val-green'>₹{r['Target']:,.2f}</td>"
            f"<td><span class='chip {chip}'>{r['Status']}</span></td><td>{r['Exit Time']}</td>"
            f"<td>{_pnl_html(r['P&L'])}</td></tr>"
        )
    _table(["Order ID", "Time", "Strike", "Side", "Qty", "Buy Price", "SL", "Target", "Status", "Exit", "P&L"], rows)
    st.download_button("📥 Download Paper Order Book (CSV)", book.to_csv(index=False).encode(),
                       "paper_order_book.csv", "text/csv")


def _render_real(dhan, df_trades, cfg, scan_date, date_str):
    _section("💸 Real Trading - Order Book", "LIVE DHAN ORDERS", "badge-purple")
    orders, msgs = place_real_orders(dhan, df_trades, cfg, scan_date, date_str)
    for m in msgs:
        st.warning(m)

    pnl = _broker_day_pnl(dhan)
    scan_pnl = float(df_trades["P&L (₹)"].sum()) if not df_trades.empty else 0.0
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Real Orders Placed", len(orders))
    if pnl:
        c2.metric("Broker Realized P&L", f"₹{pnl[0]:,.0f}")
        c3.metric("Broker Open (MTM) P&L", f"₹{pnl[1]:,.0f}")
        c4.metric("DAY P&L (Dhan)", f"₹{pnl[0] + pnl[1]:,.0f}", delta=f"{pnl[0] + pnl[1]:,.0f}")
    else:
        c2.metric("Broker P&L", "n/a")
        c4.metric("Scanner-estimated P&L", f"₹{scan_pnl:,.0f}")

    if not orders:
        st.info("No real orders placed yet. Orders are sent only for fresh live entries while armed.")
        return
    rows = []
    for o in orders:
        bad = o["status"] in ("REJECTED", "CANCELLED")
        cls = "row-sl" if bad else "row-open"
        chip = "chip-sl" if bad else ("chip-target" if o["status"] == "TRADED" else "chip-open")
        rows.append(
            f"<tr class='{cls}'><td>{o['order_id'] or '-'}</td><td>{o['time']}</td><td><b>{o['strike']}</b></td>"
            f"<td><span class='chip chip-ce'>BUY</span></td><td>{o['qty']}</td><td>₹{o['price']:,.2f}</td>"
            f"<td class='val-red'>₹{o['sl']:,.2f}</td><td class='val-green'>₹{o['target']:,.2f}</td>"
            f"<td><span class='chip {chip}'>{o['status']}</span></td><td>{o.get('remarks','')}</td></tr>"
        )
    _table(["Order ID", "Time", "Strike", "Side", "Qty", "Limit", "SL", "Target", "Status", "Remarks"], rows)


def run_and_render(dhan, df_trades, cfg, scan_date, date_str):
    """Call after the trade-log section."""
    if cfg["mode"] == PAPER:
        _render_paper(df_trades)
    elif cfg["mode"] == REAL:
        _render_real(dhan, df_trades, cfg, scan_date, date_str)
