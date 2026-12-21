
"""LEO QUANTA - Python strategy engine

Only LEO Quanta Day-Low breakout logic.
No Businessman Smart Levels, Yellow Candle or Pivot logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time
from math import floor, isfinite
from typing import Dict, List, Mapping, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


@dataclass(frozen=True)
class Candle:
    symbol: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    underlying: str = "NIFTY"
    option_type: str = "CE"
    strike: Optional[int] = None

    def normalized_timestamp(self, timezone=IST):
        ts = self.timestamp
        if ts.tzinfo is None:
            return ts.replace(tzinfo=timezone)
        return ts.astimezone(timezone)

    def validate(self):
        if not self.symbol or not self.symbol.strip():
            raise ValueError("Candle.symbol cannot be empty")
        values = (self.open, self.high, self.low, self.close)
        if not all(isfinite(float(v)) for v in values):
            raise ValueError(f"Non-finite OHLC: {self.symbol}")
        if self.low <= 0 or self.high <= 0:
            raise ValueError("Option prices must be positive")
        if self.high < max(self.open, self.close, self.low):
            raise ValueError(f"Invalid HIGH: {self.symbol}")
        if self.low > min(self.open, self.close, self.high):
            raise ValueError(f"Invalid LOW: {self.symbol}")


@dataclass
class LeoQuantaConfig:
    risk_per_trade: float = 2500.0
    target_amount: float = 10000.0
    max_sl_percent: float = 10.0

    premium_min: float = 100.0
    premium_max: float = 200.0

    opening_candle_time: time = time(9, 15)
    market_start: time = time(9, 15)
    market_end: time = time(15, 30)
    opening_candle_max_range: float = 25.0

    timezone_name: str = "Asia/Kolkata"
    allowed_option_types: Tuple[str, ...] = ("CE",)

    lot_size_by_underlying: Mapping[str, int] = field(
        default_factory=lambda: {"NIFTY": 65, "SENSEX": 20}
    )
    default_lot_size: int = 65

    cooldown_bars_after_target: int = 5
    pine_lot_rounding: bool = True

    def __post_init__(self):
        if self.risk_per_trade <= 0:
            raise ValueError("Risk must be positive")
        if self.target_amount <= 0:
            raise ValueError("Target must be positive")
        if not (0 < self.max_sl_percent < 100):
            raise ValueError("Invalid SL percentage")
        if self.premium_min <= 0 or self.premium_max < self.premium_min:
            raise ValueError("Invalid premium range")
        if self.opening_candle_max_range < 0:
            raise ValueError("Invalid opening range")
        if self.cooldown_bars_after_target < 0:
            raise ValueError("Invalid cooldown")
        if not self.allowed_option_types:
            raise ValueError("Option type cannot be empty")


@dataclass
class LeoSignal:
    strategy: str
    symbol: str
    underlying: str
    option_type: str
    strike: Optional[int]
    timestamp: datetime

    day_low: float
    day_low_candle_high: float
    day_low_candle_time: datetime
    trigger_candle_high: float

    entry_price: float
    stop_loss: float
    target_price: float
    risk_points: float

    lot_size: int
    lots: int
    quantity: int
    planned_risk: float
    exact_risk: float
    capital_required: float
    potential_profit: float

    message: str = "LEO QUANTA BUY SIGNAL"

    def as_dict(self):
        return {
            "strategy": self.strategy,
            "symbol": self.symbol,
            "underlying": self.underlying,
            "option_type": self.option_type,
            "strike": self.strike,
            "timestamp": self.timestamp.isoformat(),
            "day_low": self.day_low,
            "day_low_candle_high": self.day_low_candle_high,
            "day_low_candle_time": self.day_low_candle_time.isoformat(),
            "trigger_candle_high": self.trigger_candle_high,
            "entry_price": self.entry_price,
            "stop_loss": self.stop_loss,
            "target_price": self.target_price,
            "risk_points": self.risk_points,
            "lot_size": self.lot_size,
            "lots": self.lots,
            "quantity": self.quantity,
            "planned_risk": self.planned_risk,
            "exact_risk": self.exact_risk,
            "capital_required": self.capital_required,
            "potential_profit": self.potential_profit,
            "message": self.message,
        }


@dataclass
class ExitEvent:
    symbol: str
    timestamp: datetime
    exit_status: str
    entry_price: float
    exit_level: float
    pnl: float


@dataclass
class _Position:
    signal: LeoSignal
    entry_timestamp: datetime


@dataclass
class _SymbolState:
    trading_day: Optional[date] = None
    day_low: Optional[float] = None
    low_candle_high: Optional[float] = None
    low_candle_time: Optional[datetime] = None
    low_candle_sequence: Optional[int] = None
    setup_pending: bool = False

    last_timestamp: Optional[datetime] = None
    sequence: int = 0
    cooldown_remaining: int = 0
    active_position: Optional[_Position] = None
    entries_today: int = 0


class LeoQuantaStrategy:

    def __init__(self, config: Optional[LeoQuantaConfig] = None):
        self.config = config or LeoQuantaConfig()
        self.timezone = ZoneInfo(self.config.timezone_name)
        self._states: Dict[str, _SymbolState] = {}
        self._claimed_timestamps: Dict[datetime, str] = {}
        self.exit_events: List[ExitEvent] = []

    def process_minute(self, candles: Sequence[Candle]) -> List[LeoSignal]:

        if not candles:
            return []

        normalized = []
        seen_symbols = set()

        for candle in candles:
            candle.validate()
            ts = candle.normalized_timestamp(self.timezone)

            if candle.symbol in seen_symbols:
                raise ValueError(
                    f"Duplicate symbol in same minute: {candle.symbol}"
                )

            seen_symbols.add(candle.symbol)
            normalized.append((candle, ts))

        timestamps = {ts for _, ts in normalized}

        if len(timestamps) != 1:
            raise ValueError(
                "All candles must have exactly the same timestamp"
            )

        timestamp = next(iter(timestamps))
        timestamp_already_claimed = (
            timestamp in self._claimed_timestamps
        )

        candidates = []

        for priority_index, (candle, ts) in enumerate(normalized):
            state = self._states.setdefault(
                candle.symbol, _SymbolState()
            )

            candidate = self._process_one_candle(
                candle, ts, state
            )

            if candidate is not None:
                candidates.append(
                    (priority_index, candidate, state)
                )

        if not candidates or timestamp_already_claimed:
            for _, _, state in candidates:
                state.setup_pending = False
            return []

        # First valid strike according to scanner priority wins.
        _, winner, winning_state = candidates[0]

        self._claimed_timestamps[timestamp] = winner.symbol

        # Reject other signals at exactly the same timestamp.
        for _, _, state in candidates[1:]:
            state.setup_pending = False

        winning_state.setup_pending = False
        winning_state.active_position = _Position(
            signal=winner,
            entry_timestamp=timestamp,
        )
        winning_state.entries_today += 1

        return [winner]

    def process_candle(self, candle: Candle):
        signals = self.process_minute([candle])
        return signals[0] if signals else None

    def _process_one_candle(
        self,
        candle: Candle,
        ts: datetime,
        state: _SymbolState
    ):

        local_time = ts.timetz().replace(tzinfo=None)
        trading_day = ts.date()

        # CE/PE filter
        if candle.option_type.upper() not in {
            value.upper()
            for value in self.config.allowed_option_types
        }:
            return None

        # Market session filter
        if not (
            self.config.market_start
            <= local_time
            < self.config.market_end
        ):
            return None

        # Ignore duplicate / out-of-order candles.
        if (
            state.last_timestamp is not None
            and ts <= state.last_timestamp
        ):
            return None

        # New day reset
        if state.trading_day != trading_day:
            state.trading_day = trading_day
            state.day_low = None
            state.low_candle_high = None
            state.low_candle_time = None
            state.low_candle_sequence = None
            state.setup_pending = False
            state.sequence = 0
            state.cooldown_remaining = 0
            state.entries_today = 0

        state.last_timestamp = ts
        state.sequence += 1

        # Manage existing position first.
        if state.active_position is not None:
            exit_event = self._check_exit(
                candle, ts, state
            )

            if exit_event is None:
                return None

            self.exit_events.append(exit_event)
            return None

        # Target cooldown
        cooldown_blocked = state.cooldown_remaining > 0

        if cooldown_blocked:
            state.cooldown_remaining -= 1

        # 9:15 oversized opening candle filter.
        if local_time == self.config.opening_candle_time:

            opening_range = candle.high - candle.low

            if opening_range > self.config.opening_candle_max_range:
                state.setup_pending = False
                return None

        # Find new Day Low.
        is_new_day_low = (
            state.day_low is None
            or candle.low < state.day_low
        )

        if is_new_day_low:

            state.day_low = float(candle.low)
            state.low_candle_high = float(candle.high)
            state.low_candle_time = ts
            state.low_candle_sequence = state.sequence
            state.setup_pending = True

            return None

        # Only immediately following candle can trigger.
        if (
            not state.setup_pending
            or state.low_candle_sequence is None
        ):
            return None

        is_immediate_next_candle = (
            state.sequence
            == state.low_candle_sequence + 1
        )

        if not is_immediate_next_candle:
            state.setup_pending = False
            return None

        base_low = float(state.day_low)
        base_high = float(state.low_candle_high)
        base_time = state.low_candle_time

        # Consume setup so it cannot fire repeatedly.
        state.setup_pending = False

        # No lower low allowed on trigger candle.
        if candle.low < base_low:
            return None

        # Breakout above Day-Low candle High.
        if candle.high <= base_high:
            return None

        entry_price = float(candle.high)

        # Option premium filter.
        if not (
            self.config.premium_min
            <= entry_price
            <= self.config.premium_max
        ):
            return None

        # Cooldown check.
        if cooldown_blocked:
            return None

        lot_size = self._get_lot_size(
            candle.underlying
        )

        # Original LEO SL logic.
        sl_percent = (
            (entry_price - base_low) / entry_price
        ) * 100.0

        stop_loss = base_low

        if sl_percent > self.config.max_sl_percent:
            stop_loss = entry_price * (
                1.0 - self.config.max_sl_percent / 100.0
            )

        risk_points = entry_price - stop_loss

        if risk_points <= 0:
            return None

        # Lot calculation.
        raw_lots = (
            self.config.risk_per_trade / risk_points
        ) / lot_size

        if self.config.pine_lot_rounding:
            lots = max(
                1,
                int(floor(raw_lots + 0.5))
            )
        else:
            lots = int(floor(raw_lots))

            if lots < 1:
                return None

        quantity = lots * lot_size

        exact_risk = risk_points * quantity

        target_price = entry_price + (
            self.config.target_amount / quantity
        )

        capital_required = entry_price * quantity

        potential_profit = (
            target_price - entry_price
        ) * quantity

        return LeoSignal(
            strategy="LEO QUANTA",
            symbol=candle.symbol,
            underlying=candle.underlying.upper(),
            option_type=candle.option_type.upper(),
            strike=candle.strike,
            timestamp=ts,
            day_low=base_low,
            day_low_candle_high=base_high,
            day_low_candle_time=base_time,
            trigger_candle_high=float(candle.high),
            entry_price=entry_price,
            stop_loss=stop_loss,
            target_price=target_price,
            risk_points=risk_points,
            lot_size=lot_size,
            lots=lots,
            quantity=quantity,
            planned_risk=self.config.risk_per_trade,
            exact_risk=exact_risk,
            capital_required=capital_required,
            potential_profit=potential_profit,
        )

    def _get_lot_size(self, underlying):

        key = (
            (underlying or "")
            .upper()
            .replace(" ", "")
        )

        mapping = {
            k.upper().replace(" ", ""): v
            for k, v in
            self.config.lot_size_by_underlying.items()
        }

        lot_size = int(
            mapping.get(
                key,
                self.config.default_lot_size
            )
        )

        if lot_size <= 0:
            raise ValueError(
                f"Invalid lot size for {underlying}: {lot_size}"
            )

        return lot_size

    def _check_exit(self, candle, ts, state):

        position = state.active_position

        if position is None:
            return None

        signal = position.signal

        # Target checked before SL, matching Pine Script.
        if candle.high >= signal.target_price:

            status = "TARGET HIT"
            exit_level = signal.target_price
            pnl = signal.potential_profit

            state.cooldown_remaining = (
                self.config.cooldown_bars_after_target
            )

        elif candle.low < signal.stop_loss:

            status = "STOP LOSS HIT"
            exit_level = signal.stop_loss
            pnl = -signal.exact_risk

            state.cooldown_remaining = 0

        else:
            return None

        state.active_position = None
        state.setup_pending = False

        return ExitEvent(
            symbol=signal.symbol,
            timestamp=ts,
            exit_status=status,
            entry_price=signal.entry_price,
            exit_level=float(exit_level),
            pnl=float(pnl),
        )

    def get_status(self, symbol: Optional[str] = None):

        symbols = (
            [symbol]
            if symbol
            else sorted(self._states)
        )

        output = {}

        for key in symbols:

            state = self._states.get(key)

            if state is None:
                continue

            position = (
                state.active_position.signal
                if state.active_position
                else None
            )

            output[key] = {
                "trading_day": (
                    state.trading_day.isoformat()
                    if state.trading_day
                    else None
                ),
                "day_low": state.day_low,
                "low_candle_high": state.low_candle_high,
                "low_candle_time": (
                    state.low_candle_time.isoformat()
                    if state.low_candle_time
                    else None
                ),
                "setup_pending": state.setup_pending,
                "active_position": (
                    position.as_dict()
                    if position
                    else None
                ),
                "cooldown_remaining": state.cooldown_remaining,
                "entries_today": state.entries_today,
            }

        return output

    def get_exit_events(self, clear=False):

        events = list(self.exit_events)

        if clear:
            self.exit_events.clear()

        return events

    def release_position(self, symbol):

        state = self._states.get(symbol)

        if state is not None:
            state.active_position = None

    def reset(self):

        self._states.clear()
        self._claimed_timestamps.clear()
        self.exit_events.clear()


# ---------------------------------------------
# INTEGRATION EXAMPLE
# ---------------------------------------------

# from strategy import (
#     Candle,
#     LeoQuantaStrategy,
#     LeoQuantaConfig
# )

# leo = LeoQuantaStrategy(
#     LeoQuantaConfig(
#         risk_per_trade=2500,
#         target_amount=10000,
#         premium_min=100,
#         premium_max=200,
#         allowed_option_types=("CE",),
#     )
# )

# Pass all strikes for the SAME timestamp together.
#
# signals = leo.process_minute([
#     Candle(
#         "NIFTY_OPTION_A",
#         ts,
#         101, 105, 98, 104,
#         "NIFTY", "CE", 23000
#     ),
#     Candle(
#         "NIFTY_OPTION_B",
#         ts,
#         102, 106, 99, 105,
#         "NIFTY", "CE", 23050
#     ),
# ])

# for signal in signals:
#     print(signal.as_dict())


__all__ = [
    "Candle",
    "LeoQuantaConfig",
    "LeoQuantaStrategy",
    "LeoSignal",
    "ExitEvent",
]
