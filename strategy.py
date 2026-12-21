#!/usr/bin/env python3
"""
BUSINESSMAN - Smart Levels  (Python port of the TradingView Pine v6 indicator)

Modules ported:
  1. LEO Quanta       - day-low reversal setup (Pivot Sweep & Reclaim, or clean
                        direct breakout), risk-based sizing, cooldowns, PERFECT tag
  2. Yellow Candle    - first valid one-sided-wick candle, breakout entries,
                        2R..10R targets, multi-entry tracking
  3. Smart Levels     - prev-close/2, prev-close, 1.5 x prev-close + BUY crosses
  4. Pivots           - daily traditional pivots (P,R1,R2,S1,S2,S3) + prev close
  5. EOD report       - per-day LEO + Yellow P&L and rolling N-day total

Input: intraday OHLC CSV (one instrument, e.g. an option premium or index).
Required columns (case-insensitive): datetime|time|timestamp, open, high, low, close

Usage:
    python strategy.py data.csv --symbol NIFTY
    python strategy.py data.csv --instrument sensex --out results/

Backtest conventions (same as Pine on historical bars): every bar is treated as
confirmed, and on a bar where both target and SL could trigger, target is
checked first (as in the original script).
"""
from __future__ import annotations

import argparse
import math
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import pandas as pd

# =============================================================================
# CONFIG (mirrors the indicator's inputs)
# =============================================================================
@dataclass
class Config:
    # LEO Quanta - candle requirements
    wick_mult: float = 0.0
    up_wick_max: float = 0.5
    max_body_ratio: float = 0.9
    # strategy
    target_amount: float = 10000.0
    max_sl_percent: float = 10.0
    max_sweep_depth_pts: float = 15.0
    pivot_reclaim_window: int = 8
    min_buffer_above_pivot: float = 5.0
    max_wait_candles: int = 4
    require_green_breakout: bool = True
    # pivot warning
    enable_pivot_warning: bool = True
    pivot_warn_atr_mult: float = 0.3
    # risk
    risk_per_trade: float = 2500.0
    cooldown_period: int = 5
    sl_cooldown_percent: float = 5.0
    enforce_cooldown_move_pct: float = 1.0
    auto_hide_weak_entry: bool = True
    # perfect entry
    use_triple_confirm: bool = True
    require_unclamped_sl: bool = True
    # yellow candle
    fvc_risk_amount: float = 2500.0
    fvc_max_range_pct: float = 10.0
    session_start: str = "09:15"
    session_end: str = "15:30"
    tz: str = "Asia/Kolkata"
    # smart levels
    pcl_sl_points: float = 10.0
    # reporting
    rolling_days: int = 10
    mintick: float = 0.05
    # toggles
    leo_enable: bool = True
    yellow_enable: bool = True
    smart_levels_enable: bool = True


def detect_lot(symbol: str, instrument: str) -> int:
    inst = instrument.lower()
    if inst == "sensex":
        return 20
    if inst == "nifty":
        return 65
    s = symbol.upper()
    if "SENSEX" in s or "BSX" in s:
        return 20
    return 65  # NIFTY or unknown -> 65


# =============================================================================
# DATA
# =============================================================================
def load_data(path: str, cfg: Config) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    tcol = next((c for c in ("datetime", "time", "timestamp", "date") if c in df.columns), None)
    if tcol is None:
        raise ValueError("CSV needs a datetime/time/timestamp column")
    df["dt"] = pd.to_datetime(df[tcol])
    if df["dt"].dt.tz is None:
        df["dt"] = df["dt"].dt.tz_localize(cfg.tz)
    else:
        df["dt"] = df["dt"].dt.tz_convert(cfg.tz)
    df = df.sort_values("dt").reset_index(drop=True)
    t = df["dt"].dt.strftime("%H:%M")
    df = df[(t >= cfg.session_start) & (t < cfg.session_end)].reset_index(drop=True)
    df["day"] = df["dt"].dt.date
    return df[["dt", "day", "open", "high", "low", "close"]]


def wilder_atr(df: pd.DataFrame, length: int = 20) -> List[float]:
    """Pine ta.atr: RMA of true range, seeded with SMA of first `length` values."""
    out: List[float] = []
    prev_close = None
    trs: List[float] = []
    atr = None
    for h, l, c in zip(df["high"], df["low"], df["close"]):
        tr = h - l if prev_close is None else max(h - l, abs(h - prev_close), abs(l - prev_close))
        prev_close = c
        trs.append(tr)
        if len(trs) < length:
            out.append(float("nan"))
        elif len(trs) == length:
            atr = sum(trs) / length
            out.append(atr)
        else:
            atr = (atr * (length - 1) + tr) / length
            out.append(atr)
    return out


# =============================================================================
# PIVOTS
# =============================================================================
def daily_levels(df: pd.DataFrame) -> Dict[object, Dict[str, Optional[float]]]:
    """Per-day pivot levels computed from the previous session's H/L/C."""
    g = df.groupby("day").agg(h=("high", "max"), l=("low", "min"), c=("close", "last"))
    days = list(g.index)
    levels: Dict[object, Dict[str, Optional[float]]] = {}
    for i, d in enumerate(days):
        if i == 0:
            levels[d] = {k: None for k in ("P", "R1", "R2", "S1", "S2", "S3", "PDC", "MID")}
            continue
        pdh, pdl, pdc = g.iloc[i - 1]["h"], g.iloc[i - 1]["l"], g.iloc[i - 1]["c"]
        p = (pdh + pdl + pdc) / 3
        levels[d] = {
            "P": p,
            "R1": 2 * p - pdl,
            "R2": p + (pdh - pdl),
            "S1": 2 * p - pdh,
            "S2": p - (pdh - pdl),
            "S3": pdl - 2 * (pdh - p),
            "PDC": pdc,
            "MID": pdc / 2.0,
        }
    return levels


_ALL = ("P", "S1", "S2", "S3", "R1", "R2", "PDC", "MID")


def find_swept_pivot_above_low(low: float, lv: dict, cfg: Config) -> Optional[float]:
    """Nearest pivot level strictly above `low` within max_sweep_depth_pts."""
    found, best = None, cfg.max_sweep_depth_pts + 1.0
    for k in _ALL:
        v = lv.get(k)
        if v is not None and low < v and (v - low) <= cfg.max_sweep_depth_pts and (v - low) < best:
            best, found = v - low, v
    return found


def has_clean_clearance_above_pivot(low: float, lv: dict, cfg: Config) -> bool:
    below = [lv[k] for k in _ALL if lv.get(k) is not None and lv[k] <= low]
    if not below:
        return True
    return (low - max(below)) >= cfg.min_buffer_above_pivot


def is_valid_hammer(o, h, l, c, cfg: Config) -> bool:
    rng = h - l
    body = abs(c - o)
    body_adj = max(body, cfg.mintick)
    low_wick = (o - l) if c > o else (c - l)
    up_wick = (h - c) if c > o else (h - o)
    zero_tip = up_wick <= cfg.mintick * 0.1 or up_wick <= cfg.up_wick_max * body_adj
    return low_wick >= cfg.wick_mult * body_adj and zero_tip and body <= cfg.max_body_ratio * rng


# =============================================================================
# LEO QUANTA (one trading day)
# =============================================================================
@dataclass
class LeoTrade:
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
    perfect: bool = False
    money_candle: bool = False
    exit_time: object = None


@dataclass
class LeoDay:
    trades: List[LeoTrade] = field(default_factory=list)
    cum_profit: float = 0.0
    cum_loss: float = 0.0
    target_hits: int = 0
    sl_hits: int = 0
    open_trade: Optional[LeoTrade] = None
    pivot_warnings: List[object] = field(default_factory=list)

    @property
    def net(self) -> float:
        return self.cum_profit - self.cum_loss


def run_leo_day(day: pd.DataFrame, atr: List[float], lv: dict, cfg: Config, lot: int) -> LeoDay:
    res = LeoDay()
    if not cfg.leo_enable:
        return res

    day_low = low_bar_high = swept = None
    low_bar_hammer = False
    low_bar = None
    confirmed = False
    trade_active = False
    entry_count = 0
    cooldown = 0
    sl_cd_level = None
    max_active_high = None
    warn_shown = False
    cur: Optional[LeoTrade] = None
    qty = lots = 0
    exact_risk = potential_profit = 0.0

    rows = list(day.itertuples(index=False))
    for i, r in enumerate(rows):
        o, h, l, c = r.open, r.high, r.low, r.close
        a = atr[i]

        # --- cooldown only counts down once a real entry has occurred
        if entry_count > 0 and cooldown > 0:
            cooldown -= 1
        elif entry_count == 0:
            cooldown = 0
            sl_cd_level = None

        # --- manage active trade
        if trade_active:
            max_active_high = max(max_active_high, h)
            r1 = lv.get("R1")
            if (cfg.enable_pivot_warning and not warn_shown and r1 is not None and not math.isnan(a)
                    and h >= r1 - a * cfg.pivot_warn_atr_mult and h < r1 + a * 0.1):
                warn_shown = True
                res.pivot_warnings.append(r.dt)

            if h >= cur.target:
                res.target_hits += 1
                res.cum_profit += potential_profit
                cur.status, cur.pnl, cur.exit_time = "TARGET HIT", potential_profit, r.dt
                res.trades.append(cur)
                trade_active = False
                cooldown = cfg.cooldown_period
                max_active_high = None
                cur = None
            elif l < cur.sl:
                trade_active = False
                move_pct = (max_active_high - cur.entry) / cur.entry * 100
                weak_hidden = cfg.auto_hide_weak_entry and move_pct < cfg.enforce_cooldown_move_pct
                if move_pct >= cfg.enforce_cooldown_move_pct:
                    sl_cd_level = cur.sl * (1 - cfg.sl_cooldown_percent / 100)
                else:
                    sl_cd_level = None
                cooldown = 0
                if weak_hidden:
                    entry_count = max(0, entry_count - 1)   # excluded from EOD summary
                else:
                    res.sl_hits += 1
                    res.cum_loss += cur.risk
                    cur.status, cur.pnl, cur.exit_time = "SL HIT", -cur.risk, r.dt
                    res.trades.append(cur)
                if day_low is None or l < day_low:
                    day_low, low_bar_high = l, h
                    swept = find_swept_pivot_above_low(l, lv, cfg)
                    low_bar_hammer = is_valid_hammer(o, h, l, c, cfg)
                    low_bar = i
                    confirmed = False
                else:
                    confirmed = True
                    low_bar_high = None
                max_active_high = None
                cur = None

        if entry_count > 0 and sl_cd_level is not None and l <= sl_cd_level:
            sl_cd_level = None

        # --- day-low tracking
        if not trade_active and (day_low is None or l < day_low):
            day_low, low_bar_high = l, h
            swept = find_swept_pivot_above_low(l, lv, cfg)
            low_bar_hammer = is_valid_hammer(o, h, l, c, cfg)
            low_bar = i
            confirmed = False

        # --- entry trigger
        bars_since_low = (i - low_bar) if low_bar is not None else 0
        is_sweep = swept is not None
        wait_max = cfg.pivot_reclaim_window if is_sweep else cfg.max_wait_candles
        green_ok = (not cfg.require_green_breakout) or c > o
        no_cd = entry_count == 0 or (cooldown == 0 and sl_cd_level is None)

        mode_a = is_sweep and c > swept and h > swept
        mode_b = (not is_sweep and day_low is not None and has_clean_clearance_above_pivot(day_low, lv, cfg)
                  and low_bar_high is not None and h > low_bar_high)

        if (not trade_active and not confirmed and day_low is not None and low_bar_high is not None
                and 1 <= bars_since_low <= wait_max and no_cd):
            if l >= day_low and (mode_a or mode_b) and green_ok:
                confirmed = True
                trade_active = True
                entry_count += 1
                max_active_high = h
                warn_shown = False

                entry = h
                sl_pct = (entry - day_low) / entry * 100
                sl = entry * (1 - cfg.max_sl_percent / 100) if sl_pct > cfg.max_sl_percent else day_low
                risk_pts = entry - sl
                if risk_pts > 0:
                    lots = max(1, int(round((cfg.risk_per_trade / risk_pts) / lot)))
                    qty = lots * lot
                    exact_risk = risk_pts * qty
                    target = entry + cfg.target_amount / qty
                    potential_profit = (target - entry) * qty
                else:  # degenerate: keep previous sizing like Pine's `var`s
                    target = entry
                perfect = False
                if low_bar_hammer and cfg.use_triple_confirm:
                    p = lv.get("P")
                    cond1 = p is not None and entry > p
                    cond3 = (not cfg.require_unclamped_sl) or sl == day_low
                    perfect = cond1 and cond3
                cur = LeoTrade(r.dt, entry, sl, target, lots, qty, exact_risk, potential_profit,
                               perfect=perfect, money_candle=low_bar_hammer)

        # --- window closed with no entry: hide, no cooldown
        if (not trade_active and not confirmed and day_low is not None and bars_since_low >= wait_max):
            confirmed = True
            low_bar_high = None
            if entry_count == 0:
                cooldown = 0
                sl_cd_level = None

    if trade_active and cur is not None:
        cur.status = "OPEN AT EOD"
        res.open_trade = cur
    return res


# =============================================================================
# YELLOW CANDLE (one trading day)
# =============================================================================
@dataclass
class YellowDay:
    selected: bool = False
    base_time: object = None
    entry: float = float("nan")
    stop: float = float("nan")
    risk_d: float = 0.0
    qty: int = 0
    lots: int = 0
    actual_risk: float = 0.0
    triggered: bool = False
    highest_hit_r: int = 0
    closed: List[tuple] = field(default_factory=list)   # (maxR, hit_sl)
    trade_open: bool = False
    cur_max_r: int = 0
    targets: Dict[int, float] = field(default_factory=dict)


def run_yellow_day(day: pd.DataFrame, cfg: Config, lot: int) -> YellowDay:
    y = YellowDay()
    if not cfg.yellow_enable:
        return y
    armed = False
    base_idx = None
    mt = cfg.mintick
    rows = list(day.itertuples(index=False))
    for i, r in enumerate(rows):
        if not y.selected:
            oT, cT = round(r.open / mt), round(r.close / mt)
            hT, lT = round(r.high / mt), round(r.low / mt)
            has_up = hT > max(oT, cT)
            has_lo = lT < min(oT, cT)
            rng_pct = (r.high - r.low) / r.high * 100 if r.high > 0 else 0.0
            if hT > lT and not (has_up and has_lo) and rng_pct <= cfg.fvc_max_range_pct:
                y.selected = True
                base_idx = i
                y.base_time = r.dt
                y.entry, y.stop = r.high, r.low
                y.risk_d = y.entry - y.stop
                raw = cfg.fvc_risk_amount / y.risk_d
                y.lots = int(math.floor(raw / lot + 0.5))
                y.qty = y.lots * lot
                y.actual_risk = y.qty * y.risk_d
                y.targets = {R: y.entry + R * y.risk_d for R in range(2, 11)}
                armed = True
            continue

        if i <= base_idx:
            continue

        if not y.trade_open and armed and r.high > y.entry:
            y.trade_open, armed = True, False
            y.cur_max_r = 0
            y.triggered = True

        if y.trade_open:
            for R in range(2, 11):
                if r.high >= y.targets[R]:
                    y.highest_hit_r = max(y.highest_hit_r, R)
                    y.cur_max_r = max(y.cur_max_r, R)
            if r.low < y.stop:
                y.closed.append((y.cur_max_r, True))
                y.trade_open, y.cur_max_r, armed = False, 0, False
        elif not armed and r.low < y.entry:
            armed = True
    return y


def yellow_eod(y: YellowDay):
    """Returns (entries_total, targets_hit, entries_with_target, sl_hits, profit, loss, lines)."""
    total = len(y.closed) + (1 if y.trade_open else 0)
    if not y.selected or total == 0:
        return 0, 0, 0, 0, 0.0, 0.0, ["No Entry Triggered"]
    t_hit = e_tgt = sl_hits = 0
    profit = loss = 0.0
    lines = []
    for idx, (mR, is_sl) in enumerate(y.closed, 1):
        tc = mR - 1 if mR >= 2 else 0
        p = y.qty * mR * y.risk_d if tc > 0 else 0.0
        t_hit += tc
        if tc > 0:
            e_tgt += 1
            profit += p
        if is_sl:
            sl_hits += 1
            loss += y.actual_risk
        tgt = f"T{tc} ({mR}R) +Rs{p:,.0f}" if tc > 0 else "0 Targets"
        res = f"SL HIT (-Rs{y.actual_risk:,.0f})" if is_sl else "Closed"
        lines.append(f"{idx}: {tgt} | {res}")
    if y.trade_open:
        mR = y.cur_max_r
        tc = mR - 1 if mR >= 2 else 0
        p = y.qty * mR * y.risk_d if tc > 0 else 0.0
        t_hit += tc
        if tc > 0:
            e_tgt += 1
            profit += p
        tgt = f"T{tc} ({mR}R) +Rs{p:,.0f}" if tc > 0 else "0 Targets"
        lines.append(f"{len(y.closed) + 1}: {tgt} | {'TARGET HIT (EOD)' if tc > 0 else 'OPEN AT EOD (Rs0)'}")
    return total, t_hit, e_tgt, sl_hits, profit, loss, lines


# =============================================================================
# SMART LEVELS (previous-close levels)
# =============================================================================
def smart_levels(prev_close: float, sl_points: float) -> Dict[str, Dict[str, float]]:
    sup = prev_close / 2.0
    main = prev_close
    upper = main + (main - sup)
    return {
        "Support": {"entry": sup, "sl": sup - sl_points},
        "Main": {"entry": main, "sl": main - sl_points},
        "Upper": {"entry": upper, "sl": upper - sl_points},
    }


def smart_level_signals(df: pd.DataFrame, day_prev_close: Dict[object, float], cfg: Config) -> pd.DataFrame:
    """BUY when a bar closes above a level that the previous close was at/below."""
    rows = []
    prev_close_bar = None
    for r in df.itertuples(index=False):
        pc = day_prev_close.get(r.day)
        if pc is not None and prev_close_bar is not None:
            for name, d in smart_levels(pc, cfg.pcl_sl_points).items():
                if r.close > d["entry"] and prev_close_bar <= d["entry"]:
                    rows.append({"time": r.dt, "level": name, "entry": d["entry"], "sl": d["sl"]})
        prev_close_bar = r.close
    return pd.DataFrame(rows, columns=["time", "level", "entry", "sl"])


# =============================================================================
# DRIVER
# =============================================================================
def run(df: pd.DataFrame, cfg: Config, lot: int):
    levels = daily_levels(df)
    atr_all = wilder_atr(df, 20)
    df = df.copy()
    df["atr"] = atr_all

    days = sorted(df["day"].unique())
    day_prev_close: Dict[object, float] = {}
    for i, d in enumerate(days):
        if i > 0:
            day_prev_close[d] = df[df["day"] == days[i - 1]]["close"].iloc[-1]

    daily_rows, leo_rows, yc_rows = [], [], []
    for d in days:
        day = df[df["day"] == d].reset_index(drop=True)
        atr = list(day["atr"])
        leo = run_leo_day(day[["dt", "open", "high", "low", "close"]], atr, levels[d], cfg, lot)
        yc = run_yellow_day(day[["dt", "open", "high", "low", "close"]], cfg, lot)
        total, t_hit, e_tgt, sl_hits, y_profit, y_loss, y_lines = yellow_eod(yc)
        y_net = y_profit - y_loss

        leo_total = len(leo.trades) + (1 if leo.open_trade else 0)
        overall_net = leo.net + y_net
        daily_rows.append({
            "date": d,
            "leo_entries": leo_total, "leo_target_hits": leo.target_hits, "leo_sl_hits": leo.sl_hits,
            "leo_profit": leo.cum_profit, "leo_loss": leo.cum_loss, "leo_net": leo.net,
            "yc_entries": total, "yc_targets": t_hit, "yc_sl_hits": sl_hits,
            "yc_profit": y_profit, "yc_loss": y_loss, "yc_net": y_net,
            "overall_net": overall_net,
        })
        for t in leo.trades + ([leo.open_trade] if leo.open_trade else []):
            leo_rows.append({"date": d, **t.__dict__})
        if yc.selected:
            yc_rows.append({"date": d, "base_time": yc.base_time, "entry": yc.entry, "stop": yc.stop,
                            "qty": yc.qty, "lots": yc.lots, "triggered": yc.triggered,
                            "highest_R": yc.highest_hit_r, "detail": " ; ".join(y_lines)})

    daily = pd.DataFrame(daily_rows)
    leo_df = pd.DataFrame(leo_rows)
    yc_df = pd.DataFrame(yc_rows)
    sl_sig = smart_level_signals(df, day_prev_close, cfg) if cfg.smart_levels_enable else pd.DataFrame()
    next_day = (smart_levels(df["close"].iloc[-1], cfg.pcl_sl_points)
                if cfg.smart_levels_enable and len(df) else {})
    return daily, leo_df, yc_df, sl_sig, next_day


def fmt_rs(x: float) -> str:
    return f"{'+' if x >= 0 else '-'}Rs{abs(x):,.0f}"


def main():
    ap = argparse.ArgumentParser(description="BUSINESSMAN Smart Levels - Python port")
    ap.add_argument("csv")
    ap.add_argument("--symbol", default="", help="symbol text used for lot detection (SENSEX/BSX -> 20, else 65)")
    ap.add_argument("--instrument", default="auto", choices=["auto", "nifty", "sensex"])
    ap.add_argument("--risk", type=float, default=None, help="LEO risk per trade (default 2500)")
    ap.add_argument("--target", type=float, default=None, help="LEO target amount (default 10000)")
    ap.add_argument("--yc-risk", type=float, default=None, help="Yellow Candle risk amount (default 2500)")
    ap.add_argument("--mintick", type=float, default=0.05)
    ap.add_argument("--days", type=int, default=10, help="rolling P&L window")
    ap.add_argument("--no-leo", action="store_true")
    ap.add_argument("--no-yellow", action="store_true")
    ap.add_argument("--no-smart-levels", action="store_true")
    ap.add_argument("--out", default=None, help="folder to write CSV results")
    a = ap.parse_args()

    cfg = Config(mintick=a.mintick, rolling_days=a.days,
                 leo_enable=not a.no_leo, yellow_enable=not a.no_yellow,
                 smart_levels_enable=not a.no_smart_levels)
    if a.risk is not None:
        cfg.risk_per_trade = a.risk
    if a.target is not None:
        cfg.target_amount = a.target
    if a.yc_risk is not None:
        cfg.fvc_risk_amount = a.yc_risk

    sym = a.symbol or os.path.basename(a.csv)
    lot = detect_lot(sym, a.instrument)
    df = load_data(a.csv, cfg)
    daily, leo_df, yc_df, sl_sig, next_day = run(df, cfg, lot)

    print(f"Instrument lot size: {lot}   bars: {len(df)}   days: {len(daily)}\n")
    if len(daily):
        show = daily[["date", "leo_entries", "leo_net", "yc_entries", "yc_net", "overall_net"]].copy()
        print(show.to_string(index=False, float_format=lambda v: f"{v:,.0f}"))
        last = daily.tail(cfg.rolling_days)
        print(f"\n{cfg.rolling_days}DAY PL ({last['date'].iloc[0]} -> {last['date'].iloc[-1]})")
        print(f"  LEO Quanta   : {fmt_rs(last['leo_net'].sum())}")
        print(f"  Yellow Candle: {fmt_rs(last['yc_net'].sum())}")
        print(f"  Final        : {fmt_rs(last['overall_net'].sum())}")
    if next_day:
        print("\nNext session Smart Levels (from last close):")
        for k, v in next_day.items():
            print(f"  {k:8s} entry {v['entry']:.2f}  SL {v['sl']:.2f}")
    if not sl_sig.empty:
        print(f"\nSmart Level BUY crosses: {len(sl_sig)}")

    if a.out:
        os.makedirs(a.out, exist_ok=True)
        daily.to_csv(os.path.join(a.out, "daily_summary.csv"), index=False)
        leo_df.to_csv(os.path.join(a.out, "leo_trades.csv"), index=False)
        yc_df.to_csv(os.path.join(a.out, "yellow_candle.csv"), index=False)
        sl_sig.to_csv(os.path.join(a.out, "smart_level_signals.csv"), index=False)
        print(f"\nCSV results written to {a.out}/")


if __name__ == "__main__":
    main()
