#!/usr/bin/env python3
"""
LEO QUANTA - multi-strike option strategy
(faithful Python port of the LEO Quanta module of the BUSINESSMAN Pine script,
 plus the extra rules below)

ONE ENGINE, TWO USES: the backtest (this file's CLI) and a live app both call
`LeoEngine`, so what you back-test is exactly what trades live.

LOGIC (same as the Pine script)
  Day-Low candle      lowest candle of the day, per strike (a new lower low replaces it).
  Mode B Direct       a later candle (1..max_wait_candles after the low candle) breaks
                      the low candle's HIGH, is green, and the low candle has >= 5 pts
                      clearance above the nearest pivot below it.
                      ENTRY = high of the trigger candle, SL = day-low.
  Mode A Pivot Sweep  low dipped (<=15 pts) below a pivot level -> trigger = a green candle
                      that closes back ABOVE that pivot (within 8 candles).
  Sizing/exits        lots = round(risk/ (entry-SL) / lot), SL clamped to 10 %, fixed
                      Rs target, target checked before SL on the same candle, cooldown
                      after target, SL-cooldown after a SL that had moved +1 %,
                      weak entries (never +1 %) are hidden / not counted.
  Pivots              daily Traditional pivots from the PREVIOUS day's H/L/C of the SAME
                      strike (+ prev close and prev close / 2), exactly as in Pine.

EXTRA RULES (from you)
  1. The 9:15 candle is NOT a day-low candidate if its range (high-low) > 25 pts.
  2. Only strikes whose 9:15 price is within 100-200 are traded (`--filter-price`).
  3. If several strikes of the SAME side (CE or PE) trigger on the SAME candle, only
     ONE is taken: the strike whose day-low candle formed first (tie -> smaller SL %).
     The rest are rejected. A later entry on another strike (e.g. 9:25) is allowed.

TIMEFRAME  Use the SAME timeframe as your TradingView chart (2 minutes). 1-minute data is
           aggregated to `--tf` minutes, candles start at 9:15, 9:17, ...

INPUT CSV (long format, one row per candle per strike)
  datetime, strike, side (CE/PE), open, high, low, close      [optional: expiry]
  or a `symbol` column ending in <strike>CE / <strike>PE.
  Include the PREVIOUS trading day's candles too - pivots need them.

LIVE USE (closed candles; optional intrabar preview)
    eng = LeoEngine(cfg, lot, levels, universe)       # one engine per trading day
    sig = eng.peek(ts, forming_rows)                  # optional: intrabar preview, no state change
    eng.fire(sig[0])                                  # you placed that order live
    out = eng.process(ts, closed_rows)                # on candle close; out["entries"], out["rejected"]
    Only act on a signal if it is fresh (its candle just closed) - never replay old ones as orders.
"""
from __future__ import annotations

import argparse
import copy
import math
import os
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import pandas as pd

Key = Tuple[str, float, str]          # (expiry, strike, side)
_LEVELS = ("P", "S1", "S2", "S3", "R1", "R2", "PDC", "MID")   # same order as the Pine helper


# =============================================================================
# CONFIG
# =============================================================================
@dataclass
class Config:
    # chart timeframe (minutes) - TradingView chart is 2m
    tf_min: int = 2
    # candle (hammer) tag
    wick_mult: float = 0.0
    up_wick_max: float = 0.5
    max_body_ratio: float = 0.9
    # entry logic (Pine defaults)
    max_wait_candles: int = 4
    reclaim_window: int = 8
    max_sweep_depth_pts: float = 15.0
    min_buffer_above_pivot: float = 5.0
    require_green_breakout: bool = True
    use_pivots: bool = True
    use_triple_confirm: bool = True
    require_unclamped_sl: bool = True
    # your extra rules
    big_open_candle_pts: float = 25.0
    min_premium: float = 100.0
    max_premium: float = 200.0
    filter_price: str = "open"        # open | close (of the 9:15 candle) | entry | off
    # sizing / exits
    risk_per_trade: float = 2500.0
    target_amount: float = 10000.0
    max_sl_percent: float = 10.0
    cooldown_period: int = 5
    sl_cooldown_percent: float = 5.0
    enforce_cooldown_move_pct: float = 1.0
    auto_hide_weak_entry: bool = True
    # session
    session_start: str = "09:15"
    session_end: str = "15:30"
    tz: str = "Asia/Kolkata"
    mintick: float = 0.05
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
    if "expiry" not in df.columns:
        df["expiry"] = ""
    df["expiry"] = df["expiry"].astype(str)

    df = df.dropna(subset=["strike", "side"])
    df = df[df["side"].isin(["CE", "PE"])].copy()
    df["strike"] = df["strike"].astype(float)
    t = df["dt"].dt.strftime("%H:%M")
    df = df[(t >= cfg.session_start) & (t < cfg.session_end)]
    df = df.drop_duplicates(["dt", "expiry", "strike", "side"]).sort_values("dt").reset_index(drop=True)
    df["day"] = df["dt"].dt.date
    return df[["dt", "day", "expiry", "strike", "side", "open", "high", "low", "close"]]


def to_timeframe(df: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Aggregate to the chart timeframe; candles start at session_start (9:15, 9:17, ...)."""
    tf = cfg.tf_min
    if not tf or df.empty:
        return df
    step = df.groupby(["expiry", "strike", "side", "day"])["dt"].diff().dropna().median()
    step_min = step.total_seconds() / 60 if pd.notna(step) else tf
    if step_min > tf:
        print(f"WARNING: data candles are {step_min:.0f}m, larger than --tf {tf}; using data as is.")
        return df
    sh, sm = (int(x) for x in cfg.session_start.split(":"))
    mins = df["dt"].dt.hour * 60 + df["dt"].dt.minute - (sh * 60 + sm)
    df = df.copy()
    df["bstart"] = df["dt"].dt.floor("min") - pd.to_timedelta(mins % tf, unit="m")
    out = (df.groupby(["bstart", "expiry", "strike", "side"], sort=False)
             .agg(day=("day", "first"), open=("open", "first"), high=("high", "max"),
                  low=("low", "min"), close=("close", "last"))
             .reset_index().rename(columns={"bstart": "dt"}))
    return out.sort_values("dt").reset_index(drop=True)[
        ["dt", "day", "expiry", "strike", "side", "open", "high", "low", "close"]]


def build_levels(df: pd.DataFrame) -> Dict[tuple, dict]:
    """(day, expiry, strike, side) -> pivot levels from that strike's PREVIOUS trading day."""
    agg = (df.groupby(["expiry", "strike", "side", "day"])
             .agg(h=("high", "max"), l=("low", "min"), c=("close", "last")).reset_index()
             .sort_values(["expiry", "strike", "side", "day"]))
    out: Dict[tuple, dict] = {}
    for (exp, k, s), g in agg.groupby(["expiry", "strike", "side"]):
        prev = None
        for r in g.itertuples(index=False):
            if prev is None:
                out[(r.day, exp, k, s)] = {x: None for x in _LEVELS}
            else:
                pdh, pdl, pdc = prev.h, prev.l, prev.c
                p = (pdh + pdl + pdc) / 3
                out[(r.day, exp, k, s)] = {
                    "P": p, "R1": 2 * p - pdl, "R2": p + (pdh - pdl),
                    "S1": 2 * p - pdh, "S2": p - (pdh - pdl), "S3": pdl - 2 * (pdh - p),
                    "PDC": pdc, "MID": pdc / 2.0}
            prev = r
    return out


def select_universe(day: pd.DataFrame, cfg: Config) -> Optional[set]:
    """Strikes allowed today. None = all strikes (filter off / checked on entry)."""
    if cfg.filter_price not in ("open", "close"):
        return None
    first = day[day["dt"].dt.strftime("%H:%M") == cfg.session_start]
    col = "open" if cfg.filter_price == "open" else "close"
    ok = first[(first[col] >= cfg.min_premium) & (first[col] <= cfg.max_premium)]
    return {(r.expiry, r.strike, r.side) for r in ok.itertuples(index=False)}


# =============================================================================
# CANDLE / PIVOT HELPERS (same as Pine)
# =============================================================================
def is_valid_hammer(o, h, l, c, cfg: Config) -> bool:
    rng = h - l
    body = abs(c - o)
    body_adj = max(body, cfg.mintick)
    low_wick = (o - l) if c > o else (c - l)
    up_wick = (h - c) if c > o else (h - o)
    zero_tip = up_wick <= cfg.mintick * 0.1 or up_wick <= cfg.up_wick_max * body_adj
    return low_wick >= cfg.wick_mult * body_adj and zero_tip and body <= cfg.max_body_ratio * rng


def find_swept_pivot_above_low(low: float, lv: dict, cfg: Config) -> Optional[float]:
    found, best = None, cfg.max_sweep_depth_pts + 1.0
    for k in _LEVELS:
        v = lv.get(k)
        if v is not None and low < v and (v - low) <= cfg.max_sweep_depth_pts and (v - low) < best:
            best, found = v - low, v
    return found


def has_clean_clearance_above_pivot(low: float, lv: dict, cfg: Config) -> bool:
    below = [lv[k] for k in _LEVELS if lv.get(k) is not None and lv[k] <= low]
    return (not below) or ((low - max(below)) >= cfg.min_buffer_above_pivot)


# =============================================================================
# ONE STRIKE - LEO state machine for one day
# =============================================================================
@dataclass
class Trade:
    expiry: str
    strike: float
    side: str
    mode: str
    low_candle_time: object
    entry_time: object
    entry: float
    sl: float
    target: float
    lots: int
    qty: int
    risk: float
    potential_profit: float
    money_candle: bool = False
    perfect: bool = False
    status: str = "ACTIVE"
    pnl: float = 0.0
    exit_time: object = None


class StrikeLeo:
    def __init__(self, key: Key, cfg: Config, lot: int, levels: dict):
        self.key, self.cfg, self.lot = key, cfg, lot
        self.levels = levels or {k: None for k in _LEVELS}
        self.i = -1
        self.day_low = self.low_bar_high = self.swept = None
        self.low_bar = None
        self.low_time = None
        self.low_hammer = False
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

    def _set_low(self, r, i):
        cfg = self.cfg
        self.day_low, self.low_bar_high = r.low, r.high
        self.swept = find_swept_pivot_above_low(r.low, self.levels, cfg) if cfg.use_pivots else None
        self.low_hammer = is_valid_hammer(r.open, r.high, r.low, r.close, cfg)
        self.low_bar, self.low_time = i, r.dt
        self.confirmed = False

    # ---- candle processing BEFORE cross-strike arbitration -> trigger candidate or None
    def pre(self, r) -> Optional[dict]:
        cfg = self.cfg
        self.i += 1
        i, o, h, l, c = self.i, r.open, r.high, r.low, r.close

        if self.entry_count > 0 and self.cooldown > 0:
            self.cooldown -= 1
        elif self.entry_count == 0:
            self.cooldown = 0
            self.sl_cd_level = None

        if self.trade_active:                      # manage open trade (target before SL, as Pine)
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
                    self.entry_count = max(0, self.entry_count - 1)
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

        # day-low tracking. RULE 1: a big 9:15 candle is never the day-low candle
        is_open_candle = r.dt.strftime("%H:%M") == cfg.session_start
        skip_low = is_open_candle and (h - l) > cfg.big_open_candle_pts
        if not skip_low and not self.trade_active and (self.day_low is None or l < self.day_low):
            self._set_low(r, i)

        # trigger
        self.bars_since_low = (i - self.low_bar) if self.low_bar is not None else 0
        is_sweep = self.swept is not None
        self.wait_max = cfg.reclaim_window if is_sweep else cfg.max_wait_candles
        green_ok = (not cfg.require_green_breakout) or c > o
        no_cd = self.entry_count == 0 or (self.cooldown == 0 and self.sl_cd_level is None)

        if (not self.trade_active and not self.confirmed and self.day_low is not None
                and self.low_bar_high is not None and 1 <= self.bars_since_low <= self.wait_max and no_cd):
            mode_a = is_sweep and c > self.swept and h > self.swept
            mode_b = ((not is_sweep) and h > self.low_bar_high and
                      ((not cfg.use_pivots) or has_clean_clearance_above_pivot(self.day_low, self.levels, cfg)))
            if l >= self.day_low and (mode_a or mode_b) and green_ok:
                entry = h
                sl_pct = (entry - self.day_low) / entry * 100
                clamped = sl_pct > cfg.max_sl_percent
                sl = entry * (1 - cfg.max_sl_percent / 100) if clamped else self.day_low
                risk_pts = entry - sl
                if cfg.filter_price == "entry" and not (cfg.min_premium <= entry <= cfg.max_premium):
                    self.confirmed = True
                    return None
                if risk_pts <= 0:
                    self.confirmed = True
                    return None
                lots = max(1, int(math.floor((cfg.risk_per_trade / risk_pts) / self.lot + 0.5)))
                qty = lots * self.lot
                target = entry + cfg.target_amount / qty
                perfect = False
                if self.low_hammer and cfg.use_triple_confirm:
                    p = self.levels.get("P")
                    perfect = (p is not None and entry > p and
                               ((not cfg.require_unclamped_sl) or sl == self.day_low))
                return dict(expiry=self.key[0], strike=self.key[1], side=self.key[2],
                            mode="A: Pivot Sweep & Reclaim" if mode_a else "B: Direct Breakout",
                            time=r.dt, low_time=self.low_time, entry=entry, sl=sl, target=target,
                            lots=lots, qty=qty, risk=risk_pts * qty, profit=(target - entry) * qty,
                            sl_pct=(entry - sl) / entry * 100, money=self.low_hammer, perfect=perfect)
        return None

    def commit(self, c: dict):
        self.confirmed = True
        self.trade_active = True
        self.entry_count += 1
        self.max_active_high = c["entry"]
        self.cur = Trade(c["expiry"], c["strike"], c["side"], c["mode"], c["low_time"], c["time"],
                         c["entry"], c["sl"], c["target"], c["lots"], c["qty"], c["risk"], c["profit"],
                         c["money"], c["perfect"])

    def reject(self):
        self.confirmed = True        # this setup is dead until a new day-low forms

    def post(self):                  # window closed with no entry -> hide, NO cooldown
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
# ENGINE - all strikes of one trading day (shared by backtest and live)
# =============================================================================
class LeoEngine:
    def __init__(self, cfg: Config, lot: int, levels: Dict[Key, dict], universe: Optional[set] = None):
        self.cfg, self.lot, self.levels, self.universe = cfg, lot, levels, universe
        self.states: Dict[Key, StrikeLeo] = {}
        self.fired: Dict[Key, dict] = {}
        self.rejected: List[dict] = []

    @staticmethod
    def _key(r) -> Key:
        return (r.expiry, r.strike, r.side)

    def _new(self, key: Key) -> StrikeLeo:
        return StrikeLeo(key, self.cfg, self.lot, self.levels.get(key))

    @staticmethod
    def _arbitrate(cands: List[dict]):
        """RULE 3: per side, the strike whose day-low candle formed first wins."""
        winners, losers = [], []
        for side in ("CE", "PE"):
            grp = sorted([c for c in cands if c["side"] == side],
                         key=lambda c: (c["low_time"], c["sl_pct"], c["strike"]))
            if grp:
                winners.append(grp[0])
                losers.extend(grp[1:])
        return winners, losers

    def peek(self, ts, rows) -> List[dict]:
        """Intrabar preview of a FORMING candle. Never changes engine state."""
        cands = []
        for r in rows:
            key = self._key(r)
            if self.universe is not None and key not in self.universe:
                continue
            if key in self.fired:
                continue
            st = copy.deepcopy(self.states[key]) if key in self.states else self._new(key)
            c = st.pre(r)
            if c:
                cands.append(c)
        taken_sides = {f["side"] for f in self.fired.values()}
        return [w for w in self._arbitrate(cands)[0] if w["side"] not in taken_sides]

    def fire(self, cand: dict):
        """Call after you placed the live order for a `peek` signal."""
        self.fired[(cand["expiry"], cand["strike"], cand["side"])] = cand

    def process(self, ts, rows) -> dict:
        """Process ONE closed candle timestamp for all strikes."""
        cands, touched, forced = [], [], []
        for r in rows:
            key = self._key(r)
            if self.universe is not None and key not in self.universe:
                continue
            st = self.states.setdefault(key, self._new(key))
            touched.append(st)
            c = st.pre(r)
            if key in self.fired:
                forced.append(self.fired.pop(key))      # already traded live intrabar
            elif c:
                cands.append(c)
        entries, rejected = [], []
        for side in ("CE", "PE"):
            f = [c for c in forced if c["side"] == side]
            grp = [c for c in cands if c["side"] == side]
            if f:
                win, lose = f[0], grp
            elif grp:
                w, l = self._arbitrate(grp)
                win, lose = w[0], l
            else:
                continue
            self.states[(win["expiry"], win["strike"], win["side"])].commit(win)
            entries.append(win)
            for lo in lose:
                self.states[(lo["expiry"], lo["strike"], lo["side"])].reject()
                rejected.append({"time": ts, "side": side, "strike": lo["strike"], "entry": lo["entry"],
                                 "taken_instead": win["strike"]})
        for st in touched:
            st.post()
        self.rejected.extend(rejected)
        return {"entries": entries, "rejected": rejected}

    def finish(self) -> List[Trade]:
        out: List[Trade] = []
        for st in self.states.values():
            st.end_of_day()
            out.extend(st.trades)
        return sorted(out, key=lambda t: t.entry_time)


# =============================================================================
# BACKTEST DRIVER
# =============================================================================
def rs(x: float) -> str:
    return f"{'+' if x >= 0 else '-'}Rs{abs(x):,.0f}"


def run(df: pd.DataFrame, cfg: Config, lot: int):
    levels_all = build_levels(df)
    daily, trade_rows, rej_rows = [], [], []
    for d, day in df.groupby("day", sort=True):
        levels = {(e, k, s): v for (dd, e, k, s), v in levels_all.items() if dd == d}
        eng = LeoEngine(cfg, lot, levels, select_universe(day, cfg))
        for ts, g in day.groupby("dt", sort=True):
            eng.process(ts, list(g.itertuples(index=False)))
        trades = eng.finish()
        profit = sum(t.pnl for t in trades if t.pnl > 0)
        loss = -sum(t.pnl for t in trades if t.pnl < 0)
        daily.append({"date": d,
                      "strikes_scanned": len(eng.universe) if eng.universe is not None else day[["expiry", "strike", "side"]].drop_duplicates().shape[0],
                      "entries": len(trades),
                      "target_hits": sum(t.status == "TARGET HIT" for t in trades),
                      "sl_hits": sum(t.status == "SL HIT" for t in trades),
                      "open_eod": sum(t.status == "OPEN AT EOD" for t in trades),
                      "profit": profit, "loss": loss, "net": profit - loss})
        trade_rows += [{"date": d, **t.__dict__} for t in trades]
        rej_rows += [{"date": d, **r} for r in eng.rejected]
    return pd.DataFrame(daily), pd.DataFrame(trade_rows), pd.DataFrame(rej_rows)


def main():
    ap = argparse.ArgumentParser(description="LEO Quanta multi-strike strategy (Pine port)")
    ap.add_argument("csv")
    ap.add_argument("--symbol", default="", help="NIFTY / SENSEX text for lot size (65 / 20)")
    ap.add_argument("--instrument", default="auto", choices=["auto", "nifty", "sensex"])
    ap.add_argument("--tf", type=int, default=2, help="chart timeframe in minutes (TradingView chart = 2)")
    ap.add_argument("--filter-price", default="open", choices=["open", "close", "entry", "off"],
                    help="premium filter: 9:15 candle open / close, the entry price, or off")
    ap.add_argument("--min-premium", type=float, default=100.0)
    ap.add_argument("--max-premium", type=float, default=200.0)
    ap.add_argument("--big-candle", type=float, default=25.0, help="9:15 candle range above this is ignored as day-low")
    ap.add_argument("--max-wait", type=int, default=4, help="Mode B window (candles after the low candle)")
    ap.add_argument("--no-pivots", action="store_true", help="disable pivot logic (pure direct breakout)")
    ap.add_argument("--no-green", action="store_true")
    ap.add_argument("--risk", type=float, default=2500.0)
    ap.add_argument("--target", type=float, default=10000.0)
    ap.add_argument("--days", type=int, default=10)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    cfg = Config(tf_min=a.tf, filter_price=a.filter_price, min_premium=a.min_premium,
                 max_premium=a.max_premium, big_open_candle_pts=a.big_candle, max_wait_candles=a.max_wait,
                 use_pivots=not a.no_pivots, require_green_breakout=not a.no_green,
                 risk_per_trade=a.risk, target_amount=a.target, rolling_days=a.days)
    lot = detect_lot(a.symbol or os.path.basename(a.csv), a.instrument)
    df = to_timeframe(load_data(a.csv, cfg), cfg)
    daily, trades, rejected = run(df, cfg, lot)

    print(f"Lot {lot} | {cfg.tf_min}-min candles | premium {cfg.min_premium:.0f}-{cfg.max_premium:.0f} "
          f"on {cfg.filter_price} | pivots {'on' if cfg.use_pivots else 'off'} | 9:15 candle ignored if > {cfg.big_open_candle_pts:.0f} pts\n")
    if not daily.empty:
        print(daily.to_string(index=False, float_format=lambda v: f"{v:,.0f}"))
        last = daily.tail(cfg.rolling_days)
        print(f"\n{cfg.rolling_days}DAY PL ({last['date'].iloc[0]} -> {last['date'].iloc[-1]}): {rs(last['net'].sum())}")
    if not trades.empty:
        show = trades[["date", "strike", "side", "mode", "entry_time", "entry", "sl", "target", "qty", "status", "pnl"]].tail(30).copy()
        show["entry_time"] = show["entry_time"].astype(str).str[11:16]
        print("\nLast trades:")
        print(show.to_string(index=False, float_format=lambda v: f"{v:,.2f}"))
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        daily.to_csv(os.path.join(a.out, "daily_summary.csv"), index=False)
        trades.to_csv(os.path.join(a.out, "trades.csv"), index=False)
        rejected.to_csv(os.path.join(a.out, "rejected_same_time.csv"), index=False)
        print(f"\nCSV results -> {a.out}/")


if __name__ == "__main__":
    main()
