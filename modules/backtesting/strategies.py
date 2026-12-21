
# modules/backtesting/strategies.py

"""
DSB Capital - Backtesting Strategy Signals

Initial strategy:
    Momentum

Signal generation only.
No orders or portfolio modifications happen here.
"""

import logging
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)


def calculate_momentum(
    prices: dict[str, pd.DataFrame],
    lookback: int = 126,
    skip: int = 21,
) -> pd.DataFrame:
    """
    Calculate cross-sectional momentum for all available tickers.

    Momentum:
        Close[t - skip] / Close[t - lookback] - 1

    The calculation uses trading-session positions, not calendar days.

    Returns:
        DataFrame indexed by date with:
            date
            ticker
            close
            momentum
    """

    if lookback <= 0:
        raise ValueError("Lookback must be positive.")

    if skip < 0 or skip >= lookback:
        raise ValueError("Skip must be >= 0 and smaller than lookback.")

    records = []

    for ticker, frame in prices.items():

        if frame is None or frame.empty:
            continue

        if "Close" not in frame.columns:
            logger.warning("Close column missing for %s", ticker)
            continue

        close = pd.to_numeric(
            frame["Close"],
            errors="coerce",
        ).dropna()

        close = close[close > 0].sort_index()

        if close.empty:
            continue

        momentum = (
            close.shift(skip) /
            close.shift(lookback)
        ) - 1

        ticker_data = pd.DataFrame({
            "date": close.index,
            "ticker": ticker,
            "close": close.values,
            "momentum": momentum.values,
        })

        records.append(ticker_data)

    if not records:
        return pd.DataFrame(
            columns=["date", "ticker", "close", "momentum"]
        )

    result = pd.concat(records, ignore_index=True)

    result = result.dropna(subset=["momentum"])

    return result.sort_values(
        ["date", "momentum"],
        ascending=[True, False],
    ).reset_index(drop=True)


def generate_momentum_signals(
    prices: dict[str, pd.DataFrame],
    config: Any,
    as_of_date=None,
) -> pd.DataFrame:
    """
    Generate ranked momentum signals for a given date.

    Eligible stocks:
        Positive momentum only.

    Selection:
        Top config.max_positions stocks.

    Returns:
        date, ticker, close, momentum, rank, signal
    """

    momentum_data = calculate_momentum(
        prices=prices,
        lookback=config.momentum_lookback,
        skip=config.momentum_skip,
    )

    if momentum_data.empty:
        return pd.DataFrame(
            columns=[
                "date",
                "ticker",
                "close",
                "momentum",
                "rank",
                "signal",
            ]
        )

    available_dates = momentum_data["date"].unique()

    if as_of_date is None:
        as_of_date = max(available_dates)
    else:
        as_of_date = pd.Timestamp(as_of_date)

        # Only generate signals from the exact requested date.
        if as_of_date not in available_dates:
            return pd.DataFrame(
                columns=[
                    "date",
                    "ticker",
                    "close",
                    "momentum",
                    "rank",
                    "signal",
                ]
            )


    signals = momentum_data[
        momentum_data["date"] == as_of_date
    ].copy()

    # Only stocks with positive momentum are eligible.
    signals = signals[
        signals["momentum"] > 0
    ].copy()

    signals = signals.sort_values(
        "momentum",
        ascending=False,
    ).reset_index(drop=True)

    signals["rank"] = range(1, len(signals) + 1)

    # Select top N stocks.
    signals = signals.head(config.max_positions).copy()

    signals["signal"] = "BUY"

    return signals[
        [
            "date",
            "ticker",
            "close",
            "momentum",
            "rank",
            "signal",
        ]
    ].reset_index(drop=True)
