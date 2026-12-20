
from datetime import date
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Exchange(str, Enum):
    NSE = "NSE"
    BSE = "BSE"
    BOTH = "BOTH"


class StrategyType(str, Enum):
    MOMENTUM = "momentum"
    TREND_FOLLOWING = "trend_following"
    MOVING_AVERAGE_CROSSOVER = "moving_average_crossover"


class RebalanceFrequency(str, Enum):
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"


class PositionSizing(str, Enum):
    EQUAL_WEIGHT = "equal_weight"


class BacktestConfig(BaseModel):
    """Validated configuration for an EOD equity backtest."""

    name: str = Field(default="My Strategy", min_length=1, max_length=100)

    strategy_type: StrategyType = StrategyType.MOMENTUM

    exchange: Exchange = Exchange.NSE

    # Universe identifiers refer to the generated symbol files,
    # not historical index constituents.
    universe: str = Field(default="mainboard", min_length=1)

    benchmark: str = Field(default="^NSEI", min_length=1)

    start_date: date
    end_date: date

    initial_capital: float = Field(default=1_000_000, gt=0)

    rebalance_frequency: RebalanceFrequency = (
        RebalanceFrequency.MONTHLY
    )

    max_positions: int = Field(default=20, ge=1, le=500)

    position_sizing: PositionSizing = PositionSizing.EQUAL_WEIGHT

    max_exposure_pct: float = Field(default=100, gt=0, le=100)

    # One-way estimated transaction costs, excluding slippage.
    transaction_cost_pct: float = Field(default=0.10, ge=0, le=10)

    # One-way slippage assumption.
    slippage_pct: float = Field(default=0.05, ge=0, le=10)

    stop_loss_pct: Optional[float] = Field(
        default=None,
        gt=0,
        le=100,
    )

    # Strategy parameters
    momentum_lookback: int = Field(default=126, ge=5, le=750)

    momentum_skip: int = Field(default=21, ge=0, le=250)

    fast_ma: int = Field(default=50, ge=2, le=500)

    slow_ma: int = Field(default=200, ge=3, le=1000)

    # Universe filters
    include_etfs: bool = False
    include_sme: bool = False

    # Execution assumptions
    execution_price: str = "next_open"

    class Config:
        use_enum_values = True
        validate_assignment = True


def validate_backtest_config(config: BacktestConfig) -> None:
    """Validate cross-field and execution constraints."""

    if config.end_date <= config.start_date:
        raise ValueError("End date must be after start date.")

    if (
        config.strategy_type == StrategyType.MOVING_AVERAGE_CROSSOVER
        or config.strategy_type == "moving_average_crossover"
    ):
        if config.fast_ma >= config.slow_ma:
            raise ValueError(
                "Fast moving average must be smaller than slow moving average."
            )

    if config.execution_price != "next_open":
        raise ValueError(
            "Only next-session open execution is supported in the initial engine."
        )

    if config.momentum_skip >= config.momentum_lookback:
        raise ValueError(
            "Momentum skip must be smaller than the momentum lookback."
        )
