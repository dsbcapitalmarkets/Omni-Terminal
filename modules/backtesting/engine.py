
"""
DSB Capital - Backtesting Engine

Initial implementation:
- Momentum strategy
- Next-session Open execution
- Equal-weight portfolio
- Weekly, monthly and quarterly rebalancing
- Daily Close valuation
- Transaction costs and slippage
- Performance metrics

No look-ahead execution:
Signals generated using date T Close are executed
using date T+1 Open.
"""

import logging

import pandas as pd

from modules.backtesting.data import (
    load_backtest_data,
    fetch_historical_data,
)
from modules.backtesting.portfolio import Portfolio
from modules.backtesting.metrics import calculate_performance_metrics
from modules.backtesting.strategies import generate_momentum_signals

logger = logging.getLogger(__name__)


def _value(value):
    """Normalize Enum or string configuration values."""
    return getattr(value, "value", value)


def _get_trading_calendar(prices):
    """Build trading calendar from available historical data."""

    dates = set()

    for frame in prices.values():
        if frame is not None and not frame.empty:
            dates.update(frame.index)

    return pd.DatetimeIndex(sorted(dates))


def _get_rebalance_dates(calendar, frequency):
    """Identify the last available session of each period."""

    frequency = _value(frequency)

    if frequency == "weekly":
        periods = calendar.to_period("W-FRI")
    elif frequency == "monthly":
        periods = calendar.to_period("M")
    elif frequency == "quarterly":
        periods = calendar.to_period("Q")
    else:
        raise ValueError(
            f"Unsupported rebalance frequency: {frequency}"
        )

    grouped = pd.Series(calendar, index=calendar).groupby(periods)

    return set(grouped.last().tolist())


def _get_daily_prices(prices, date, column):
    """Get a price column for all tickers on a given date."""

    result = {}

    for ticker, frame in prices.items():

        if date not in frame.index:
            continue

        price = frame.at[date, column]

        if pd.notna(price) and price > 0:
            result[ticker] = float(price)

    return result


def _generate_signals(config, prices, signal_date):
    """Generate signals using data available through signal_date."""

    strategy = _value(config.strategy_type)

    if strategy != "momentum":
        raise NotImplementedError(
            f"Strategy '{strategy}' is not implemented yet."
        )

    return generate_momentum_signals(
        prices=prices,
        config=config,
        as_of_date=signal_date,
    )


def run_backtest(config):
    """
    Run a complete historical backtest.

    Returns:
        Dictionary containing:
        - equity_curve
        - trades
        - final_positions
        - final_cash
        - metrics
        - data_summary
    """

    logger.info("Starting backtest: %s", config.name)

    # 1. Load universe and historical data.
    data = load_backtest_data(config)
    prices = data["prices"]

    if not prices:
        raise ValueError("No historical price data available.")

    # Fetch benchmark before constructing the trading calendar.
    benchmark_data = fetch_historical_data(
        [config.benchmark],
        config.start_date,
        config.end_date,
    )

    benchmark_frame = benchmark_data["prices"].get(config.benchmark)

    if benchmark_frame is None or benchmark_frame.empty:
        raise ValueError(
            f"Unable to load benchmark: {config.benchmark}"
        )

    if "Close" not in benchmark_frame.columns:
        raise ValueError("Benchmark Close prices unavailable.")

    benchmark_close = benchmark_frame["Close"].copy()

    # Use benchmark sessions as the master trading calendar.
    calendar = pd.DatetimeIndex(
        benchmark_frame.index
    ).sort_values().unique()

    start_date = pd.Timestamp(config.start_date)
    end_date = pd.Timestamp(config.end_date)

    calendar = calendar[
        (calendar >= start_date) &
        (calendar <= end_date)
    ]

    if len(calendar) < 2:
        raise ValueError(
            "Insufficient trading sessions for backtesting."
        )

    # 2. Initialize portfolio.
    portfolio = Portfolio(
        initial_capital=config.initial_capital
    )

    rebalance_dates = _get_rebalance_dates(
        calendar,
        config.rebalance_frequency,
    )

    equity_records = []
    executed_trades = []

    # Signals are generated on one date and executed on the next.
    pending_targets = {}

    # 3. Iterate through historical trading sessions.
    for i, current_date in enumerate(calendar):

        # Execute signals generated on the previous session.
        if current_date in pending_targets:

            target_tickers = pending_targets.pop(current_date)

            open_prices = _get_daily_prices(
                prices,
                current_date,
                "Open",
            )

            trades = portfolio.rebalance(
                target_tickers=target_tickers,
                open_prices=open_prices,
                max_exposure_pct=config.max_exposure_pct,
                transaction_cost_pct=config.transaction_cost_pct,
                slippage_pct=config.slippage_pct,
            )

            executed_trades.extend(trades)

        # Update portfolio valuation using today's closing prices.
        close_prices = _get_daily_prices(
            prices,
            current_date,
            "Close",
        )

        portfolio.update_prices(close_prices)

        equity_records.append({
            "date": current_date,
            "cash": portfolio.cash,
            "market_value": portfolio.market_value(),
            "portfolio_value": portfolio.total_value(),
            "positions_count": len(portfolio.positions),
            "trade_count": len(executed_trades),
        })

        # 4. Generate signals after today's Close.
        # No execution is possible beyond the final available session.
        if (
            current_date in rebalance_dates
            and i + 1 < len(calendar)
        ):

            signals = _generate_signals(
                config,
                prices,
                current_date,
            )

            target_tickers = (
                signals["ticker"].tolist()
                if not signals.empty
                else []
            )

            next_date = calendar[i + 1]

            pending_targets[next_date] = target_tickers

    # 5. Construct daily equity curve.
    equity_curve = pd.DataFrame(equity_records)

    equity_curve = equity_curve.set_index("date")
    equity_curve.index.name = "date"

    # 6. Align benchmark with portfolio valuation dates.
    benchmark_close = benchmark_close.reindex(
        equity_curve.index
    )

    if benchmark_close.isna().any():
        raise ValueError(
            "Benchmark prices missing for portfolio valuation dates."
        )

    if (benchmark_close <= 0).any():
        raise ValueError("Invalid benchmark prices.")

    # Normalize benchmark to the same initial capital.
    benchmark_equity = (
        benchmark_close / benchmark_close.iloc[0]
    ) * config.initial_capital

    equity_curve["benchmark_value"] = benchmark_equity

    # 7. Calculate strategy and benchmark metrics.
    metrics = calculate_performance_metrics(
        equity_curve["portfolio_value"]
    )

    benchmark_metrics = calculate_performance_metrics(
        equity_curve["benchmark_value"]
    )

    relative_return = (
        metrics["total_return"]
        - benchmark_metrics["total_return"]
    )


    logger.info(
        "Backtest completed: %.2f final portfolio value",
        portfolio.total_value(),
    )

    return {
        "equity_curve": equity_curve,
        "trades": executed_trades,
        "final_positions": portfolio.positions.copy(),
        "final_cash": portfolio.cash,
        "final_portfolio_value": portfolio.total_value(),
        "metrics": metrics,
        "benchmark_ticker": config.benchmark,
        "benchmark_metrics": benchmark_metrics,
        "relative_return": relative_return,
        "data_summary": {
            "universe_size": len(data["universe"]),
            "loaded": data["loaded"],
            "failed": data["failed"],
            "period": data["period"],
            "start_date": data["start_date"],
            "end_date": data["end_date"],
        },
    }
