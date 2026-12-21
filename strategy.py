#!/usr/bin/env python3
"""
LEO QUANTA - multi-strike option strategy (Python port of the BUSINESSMAN
Pine script, LEO Quanta module only)

CORE LOGIC
  1. Day-Low candle: the lowest candle of the day (per strike). It is NOT an entry.
     - The 9:15 candle is ignored as a day-low candidate if its range
       (high - low) is larger than `big_open_candle_pts` (default 25 pts).
     - Every new lower low replaces the day-low candle (setup restarts).
  2. Entry: the candle(s) AFTER the day-low candle matter. When one of them breaks
     above the day-low candle's HIGH (and is green), the setup triggers:
         ENTRY = high of the trigger candle      SL = day-low candle's LOW
     e.g. low candle 90-100, next candle 97-105  ->  Entry 105, SL 90.
  3. Sizing / exits (same as the Pine script): lots from risk per trade, SL clamped
     to max SL %, fixed rupee target, cooldown after target / after a SL that had
     moved up, weak entries (never moved +1%) auto-hidden.
  4. Strike filter: only strikes whose ENTRY price is within [min_premium, max_premium]
     (default 100-200).
  5. Several strikes on the same side (CE or PE) triggering on the SAME candle:
     only ONE is taken - the strike whose day-low candle formed earliest (ties ->
     smaller SL %). The others are rejected. A later entry on another strike of the
     same side (e.g. 9:25) is allowed.

INPUT  (one CSV, long format, 1 row per candle per strike)
  datetime, strike, side(CE/PE), open, high, low, close
  (or a `symbol` column ending in <strike>CE / <strike>PE instead of strike+side)

USAGE
  python strategy.py options.csv --symbol NIFTY --out results/
"""
from __future__ import annotations

import argparse
import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import pandas as pd


# =============================================================================
# CONFIG
# =============================================================================
@dataclass
class Config:
    # entry logic
    max_wait_candles: int = 4            # candles after the low candle allowed to break its high (1 = next candle only)
    require_green_breakout: bool = True  # trigger candle must close > open
    big_open_candle_pts: float = 25.0    # 9:15 candle bigger than this is ignored as day-low
    min_premium: float = 100.0           # strike filter on ENTRY price
    max_premium: float = 200.0
    # sizing
    risk_per_trade: float = 2500.0
    target_amount: float = 10000.0
    max_sl_percent: float = 10.0
    # cooldowns (per strike)
    cooldown_period: int = 5
    sl_cooldown_percent: float = 5.0
    enforce_cooldown_move_pct: float = 1.0
    auto_hide_weak_entry: bool = True
    # session
    session_start: str = "09:15"
    session_end: str = "15:30"
    tz: str = "Asia/Kolkata"
    rolling_days: int = 10


def detect_lot(symbol: str, instrument: str) -> int:
    if instrument.lower() == "sensex":
        return 20
    if instrument.lower() == "nifty":
        return 65
    s = symbol.upper()
    return 20 if ("SENSEX" in s or "BSX" in s) else 65


# =============================================================================
# DATA
# =============================================================================
def load_data(path: str, cfg: Config) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    tcol = next((c for c in ("datetime", "time", "timestamp", "date") if c in df.columns), None)
    if tcol is None:
        raise ValueError("CSV needs a datetime column")
    df["dt"] = pd.to_datetime(df[tcol])
    df["dt"] = df["dt"].dt.tz_localize(cfg.tz) if df["dt"].dt.tz is None else df["dt"].dt.tz_convert(cfg.tz)

    side_col = next((c for c in ("side", "option_type", "opt_type", "type", "cepe") if c in df.columns), None)
    if "strike" in df.columns and side_col:
        df["side"] = df[side_col].astype(str).str.upper().replace({"CALL": "CE", "PUT": "PE", "C": "CE", "P": "PE"})
    elif "symbol" in df.columns:
        ex = df["symbol"].astype(str).str.extract(r"(\d{3,6})\s*(CE|PE)\s*$", flags=re.I)
        df["strike"], df["side"] = pd.to_numeric(ex[0]), ex[1].str.upper()
    else:
        raise ValueError("CSV needs strike + side columns (or a symbol ending with <strike>CE/PE)")

    df = df.dropna(subset=["strike", "side"])
    df = df[df["side"].isin(["CE", "PE"])]
    df["strike"] = df["strike"].astype(float)
    t = df["dt"].dt.strftime("%H:%M")
    df = df[(t >= cfg.session_start) & (t < cfg.session_end)]
    df = df.drop_duplicates(["dt", "strike", "side"]).sort_values("dt").reset_index(drop=True)
    df["day"] = df["dt"].dt.date
    return df[["dt", "day", "strike", "side", "open", "high", "low", "close"]]


# =============================================================================
# ONE STRIKE, ONE DAY  (LEO Quanta state machine)
# =============================================================================
@dataclass
class Trade:
    strike: float
    side: str
    low_candle_time: object
    entry_time: object
    entry: float
    sl: float
    target: float
    lots: int
    qty: int
    risk: float
    potential_profit: float
    status: str = "ACTIVE"
    pnl: float = 0.0
    exit_time: object = None


class StrikeLeo:
    def __init__(self, strike: float, side: str, cfg: Config, lot: int):
        self.strike, self.side, self.cfg, self.lot = strike, side, cfg, lot
        self.i = -1
        self.day_low = self.low_bar_high = None
        self.low_bar = None
        self.low_time = None
        self.confirmed = False
        self.trade_active = False
        self.entry_count = 0
        self.cooldown = 0
        self.sl_cd_level = None
        self.max_active_high = None
        self.cur: Optional[Trade] = None
        self.trades: List[Trade] = []
        self.bars_since_low = 0
        self.wait_max = cfg.max_wait_candles

    # ---- per-candle processing BEFORE arbitration: returns a trigger candidate or None
    def pre(self, r) -> Optional[dict]:
        cfg = self.cfg
        self.i += 1
        i, o, h, l, c = self.i, r.open, r.high, r.low, r.close

        # cooldown only counts once a real entry has occurred
        if self.entry_count > 0 and self.cooldown > 0:
            self.cooldown -= 1
        elif self.entry_count == 0:
            self.cooldown = 0
            self.sl_cd_level = None

        # ---- manage active trade (target checked before SL, as in Pine)
        if self.trade_active:
            t = self.cur
            self.max_active_high = max(self.max_active_high, h)
            if h >= t.target:
                t.status, t.pnl, t.exit_time = "TARGET HIT", t.potential_profit, r.dt
                self.trades.append(t)
                self.trade_active = False
                self.cooldown = cfg.cooldown_period
                self.max_active_high = None
                self.cur = None
            elif l < t.sl:
                self.trade_active = False
                move_pct = (self.max_active_high - t.entry) / t.entry * 100
                weak = cfg.auto_hide_weak_entry and move_pct < cfg.enforce_cooldown_move_pct
                self.sl_cd_level = (t.sl * (1 - cfg.sl_cooldown_percent / 100)
                                    if move_pct >= cfg.enforce_cooldown_move_pct else None)
                self.cooldown = 0
                if weak:
                    self.entry_count = max(0, self.entry_count - 1)   # hidden, not counted
                else:
                    t.status, t.pnl, t.exit_time = "SL HIT", -t.risk, r.dt
                    self.trades.append(t)
                if self.day_low is None or l < self.day_low:
                    self._set_low(r, i)
                else:
                    self.confirmed = True
                    self.low_bar_high = None
                self.max_active_high = None
                self.cur = None

        if self.entry_count > 0 and self.sl_cd_level is not None and l <= self.sl_cd_level:
            self.sl_cd_level = None

        # ---- day-low tracking (9:15 candle ignored if it is a big gap candle)
        is_open_candle = r.dt.strftime("%H:%M") == cfg.session_start
        skip_low = is_open_candle and (h - l) > cfg.big_open_candle_pts
        if not skip_low and not self.trade_active and (self.day_low is None or l < self.day_low):
            self._set_low(r, i)

        # ---- entry trigger: candle after the day-low candle breaks its high
        self.bars_since_low = (i - self.low_bar) if self.low_bar is not None else 0
        green_ok = (not cfg.require_green_breakout) or c > o
        no_cd = self.entry_count == 0 or (self.cooldown == 0 and self.sl_cd_level is None)

        if (not self.trade_active and not self.confirmed and self.day_low is not None
                and self.low_bar_high is not None and 1 <= self.bars_since_low <= self.wait_max and no_cd):
            if l >= self.day_low and h > self.low_bar_high and green_ok:
                entry = h
                sl_pct = (entry - self.day_low) / entry * 100
                sl = entry * (1 - cfg.max_sl_percent / 100) if sl_pct > cfg.max_sl_percent else self.day_low
                risk_pts = entry - sl
                if not (cfg.min_premium <= entry <= cfg.max_premium) or risk_pts <= 0:
                    self.confirmed = True          # setup consumed (premium out of range / bad risk)
                    return None
                lots = max(1, int(round((cfg.risk_per_trade / risk_pts) / self.lot)))
                qty = lots * self.lot
                target = entry + cfg.target_amount / qty
                return dict(strike=self.strike, side=self.side, time=r.dt, low_time=self.low_time,
                            entry=entry, sl=sl, target=target, lots=lots, qty=qty,
                            risk=risk_pts * qty, profit=(target - entry) * qty,
                            sl_pct=(entry - sl) / entry * 100)
        return None

    def _set_low(self, r, i):
        self.day_low, self.low_bar_high = r.low, r.high
        self.low_bar, self.low_time = i, r.dt
        self.confirmed = False

    # ---- arbitration result
    def commit(self, c: dict):
        self.confirmed = True
        self.trade_active = True
        self.entry_count += 1
        self.max_active_high = c["entry"]
        self.cur = Trade(c["strike"], c["side"], c["low_time"], c["time"], c["entry"], c["sl"],
                         c["target"], c["lots"], c["qty"], c["risk"], c["profit"])

    def reject(self):
        self.confirmed = True                      # this setup is dead until a new day-low forms

    # ---- after arbitration: window closed with no entry -> hide, no cooldown
    def post(self):
        if (not self.trade_active and not self.confirmed and self.day_low is not None
                and self.bars_since_low >= self.wait_max):
            self.confirmed = True
            self.low_bar_high = None
            if self.entry_count == 0:
                self.cooldown = 0
                self.sl_cd_level = None

    def end_of_day(self):
        if self.trade_active and self.cur is not None:
            self.cur.status = "OPEN AT EOD"
            self.trades.append(self.cur)


# =============================================================================
# ONE TRADING DAY ACROSS ALL STRIKES
# =============================================================================
def run_day(day: pd.DataFrame, cfg: Config, lot: int):
    strikes: Dict[tuple, StrikeLeo] = {}
    rejected: List[dict] = []
    for dt, g in day.groupby("dt", sort=True):
        cands, touched = [], []
        for r in g.itertuples(index=False):
            key = (r.strike, r.side)
            st = strikes.setdefault(key, StrikeLeo(r.strike, r.side, cfg, lot))
            touched.append(st)
            c = st.pre(r)
            if c:
                cands.append(c)
        for side in ("CE", "PE"):
            grp = [c for c in cands if c["side"] == side]
            if not grp:
                continue
            grp.sort(key=lambda c: (c["low_time"], c["sl_pct"], c["strike"]))
            strikes[(grp[0]["strike"], side)].commit(grp[0])
            for loser in grp[1:]:
                strikes[(loser["strike"], side)].reject()
                rejected.append({"time": dt, "side": side, "strike": loser["strike"],
                                 "entry": loser["entry"], "taken_instead": grp[0]["strike"]})
        for st in touched:
            st.post()
    trades: List[Trade] = []
    for st in strikes.values():
        st.end_of_day()
        trades.extend(st.trades)
    trades.sort(key=lambda t: t.entry_time)
    return trades, rejected


def rs(x: float) -> str:
    return f"{'+' if x >= 0 else '-'}Rs{abs(x):,.0f}"


def run(df: pd.DataFrame, cfg: Config, lot: int):
    trade_rows, rej_rows, daily = [], [], []
    for d, day in df.groupby("day", sort=True):
        trades, rejected = run_day(day, cfg, lot)
        profit = sum(t.pnl for t in trades if t.pnl > 0)
        loss = -sum(t.pnl for t in trades if t.pnl < 0)
        daily.append({"date": d, "entries": len(trades),
                      "target_hits": sum(t.status == "TARGET HIT" for t in trades),
                      "sl_hits": sum(t.status == "SL HIT" for t in trades),
                      "open_eod": sum(t.status == "OPEN AT EOD" for t in trades),
                      "profit": profit, "loss": loss, "net": profit - loss})
        for t in trades:
            trade_rows.append({"date": d, **t.__dict__})
        for r in rejected:
            rej_rows.append({"date": d, **r})
    return pd.DataFrame(daily), pd.DataFrame(trade_rows), pd.DataFrame(rej_rows)


def main():
    ap = argparse.ArgumentParser(description="LEO Quanta multi-strike strategy")
    ap.add_argument("csv")
    ap.add_argument("--symbol", default="", help="NIFTY / SENSEX text for lot detection (65 / 20)")
    ap.add_argument("--instrument", default="auto", choices=["auto", "nifty", "sensex"])
    ap.add_argument("--min-premium", type=float, default=100.0)
    ap.add_argument("--max-premium", type=float, default=200.0)
    ap.add_argument("--big-candle", type=float, default=25.0, help="9:15 candle range above this is ignored")
    ap.add_argument("--max-wait", type=int, default=4, help="candles after the low candle allowed to trigger (1 = next only)")
    ap.add_argument("--risk", type=float, default=2500.0)
    ap.add_argument("--target", type=float, default=10000.0)
    ap.add_argument("--no-green", action="store_true", help="do not require a green trigger candle")
    ap.add_argument("--days", type=int, default=10)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    cfg = Config(max_wait_candles=a.max_wait, require_green_breakout=not a.no_green,
                 big_open_candle_pts=a.big_candle, min_premium=a.min_premium, max_premium=a.max_premium,
                 risk_per_trade=a.risk, target_amount=a.target, rolling_days=a.days)
    lot = detect_lot(a.symbol or os.path.basename(a.csv), a.instrument)
    df = load_data(a.csv, cfg)
    daily, trades, rejected = run(df, cfg, lot)

    print(f"Lot size: {lot} | candles: {len(df)} | days: {len(daily)} | premium filter: {cfg.min_premium:.0f}-{cfg.max_premium:.0f}\n")
    if not daily.empty:
        print(daily.to_string(index=False, float_format=lambda v: f"{v:,.0f}"))
        last = daily.tail(cfg.rolling_days)
        print(f"\n{cfg.rolling_days}DAY PL ({last['date'].iloc[0]} -> {last['date'].iloc[-1]}): {rs(last['net'].sum())}")
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        daily.to_csv(os.path.join(a.out, "daily_summary.csv"), index=False)
        trades.to_csv(os.path.join(a.out, "trades.csv"), index=False)
        rejected.to_csv(os.path.join(a.out, "rejected_same_time.csv"), index=False)
        print(f"\nCSV results -> {a.out}/")


if __name__ == "__main__":
    main()
