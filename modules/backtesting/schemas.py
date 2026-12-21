
from datetime import date
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, model_validator
from pydantic import BaseModel, Field


class Exchange(str, Enum):
    NSE = "NSE"
    BSE = "BSE"
    BOTH = "BOTH"


class UniverseSource(str, Enum):
    NSE_API = "nse_api"
    GOOGLE_DRIVE = "google_drive"


class HistoricalDataSource(str, Enum):
    YFINANCE = "yfinance"
    GOOGLE_DRIVE = "google_drive"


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
    name: str = Field(default="My Strategy", min_length=1, max_length=100)

    # Universe
    universe_source: UniverseSource = UniverseSource.NSE_API
    universe: str = Field(default="nifty_total_market", min_length=1)
    exchange: Exchange = Exchange.NSE

    # Historical data
    historical_data_source: HistoricalDataSource = (
        HistoricalDataSource.YFINANCE
    )

    # Benchmark
    benchmark: str = Field(default="^NSEI", min_length=1)

    strategy_type: StrategyType = StrategyType.MOMENTUM

    # Period
    start_date: date
    end_date: date

    # Portfolio
    initial_capital: float = Field(default=1_000_000, gt=0)
    max_positions: int = Field(default=20, ge=1, le=500)
    position_sizing: PositionSizing = PositionSizing.EQUAL_WEIGHT
    max_exposure_pct: float = Field(default=100, gt=0, le=100)

    # Rebalancing
    rebalance_frequency: RebalanceFrequency = RebalanceFrequency.MONTHLY

    # Trading costs
    transaction_cost_pct: float = Field(default=0.10, ge=0, le=10)
    slippage_pct: float = Field(default=0.05, ge=0, le=10)

    # Risk management
    stop_loss_pct: Optional[float] = Field(default=None, gt=0, le=100)

    # Momentum
    momentum_lookback: int = Field(default=126, ge=5, le=750)
    momentum_skip: int = Field(default=21, ge=0, le=250)

    # Moving averages
    fast_ma: int = Field(default=50, ge=2, le=500)
    slow_ma: int = Field(default=200, ge=3, le=1000)

    # Universe filters
    include_etfs: bool = False
    include_sme: bool = False

    # Execution
    execution_price: str = "next_open"

    class Config:
        use_enum_values = True
        validate_assignment = True

    @model_validator(mode="after")
    def validate_config(self):
        if self.end_date <= self.start_date:
            raise ValueError("End date must be after start date.")

        if (
            self.strategy_type == StrategyType.MOVING_AVERAGE_CROSSOVER
            and self.fast_ma >= self.slow_ma
        ):
            raise ValueError(
                "Fast moving average must be smaller than slow moving average."
            )

        if self.execution_price != "next_open":
            raise ValueError("Only next-session open execution is supported.")

        if self.momentum_skip >= self.momentum_lookback:
            raise ValueError(
                "Momentum skip must be smaller than momentum lookback."
            )

        if (
            self.universe_source == UniverseSource.NSE_API
            and self.exchange != Exchange.NSE
        ):
            raise ValueError(
                "NSE index constituent source currently supports NSE only."
            )

        if (
            self.historical_data_source
            == HistoricalDataSource.GOOGLE_DRIVE
        ):
            raise NotImplementedError(
                "Google Drive historical OHLCV loading is not implemented yet."
            )

        return self
