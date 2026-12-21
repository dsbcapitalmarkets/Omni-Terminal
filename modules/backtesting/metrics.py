
# modules/backtesting/metrics.py

"""
DSB Capital - Backtesting Performance Metrics

Calculates:
- Total return
- CAGR
- Annualised volatility
- Sharpe ratio
- Maximum drawdown
- Calmar ratio

Input:
    Daily portfolio equity curve.

All percentage-based outputs are decimals:
    0.15 = 15%
"""

import numpy as np
import pandas as pd


TRADING_DAYS_PER_YEAR = 252


def _prepare_equity_curve(equity_curve):
    """Normalize and validate the daily portfolio equity curve."""

    if isinstance(equity_curve, pd.DataFrame):
        if "portfolio_value" not in equity_curve.columns:
            raise ValueError(
                "DataFrame must contain a 'portfolio_value' column."
            )
        equity = equity_curve["portfolio_value"].copy()

    elif isinstance(equity_curve, pd.Series):
        equity = equity_curve.copy()

    else:
        raise TypeError(
            "Equity curve must be a pandas Series or DataFrame."
        )

    equity = pd.to_numeric(equity, errors="coerce")
    equity = equity.dropna()

    if not isinstance(equity.index, pd.DatetimeIndex):
        raise ValueError(
            "Equity curve must have a DatetimeIndex."
        )

    equity = equity.sort_index()
    equity = equity[~equity.index.duplicated(keep="last")]

    if len(equity) < 2:
        raise ValueError(
            "At least two daily equity observations are required."
        )

    if not np.isfinite(equity.to_numpy()).all():
        raise ValueError("Equity curve contains invalid values.")

    if (equity <= 0).any():
        raise ValueError(
            "Portfolio values must remain positive."
        )

    return equity.astype(float)


def calculate_performance_metrics(
    equity_curve,
    risk_free_rate=0.0,
):
    """
    Calculate portfolio performance and risk metrics.

    Args:
        equity_curve:
            Daily portfolio values as a Series or DataFrame.

        risk_free_rate:
            Annual risk-free rate as a decimal.
            Example: 0.06 represents 6%.

    Returns:
        Dictionary containing performance metrics.
    """

    if not 0 <= risk_free_rate < 1:
        raise ValueError(
            "Risk-free rate must be between 0 and 1."
        )

    equity = _prepare_equity_curve(equity_curve)

    daily_returns = equity.pct_change().dropna()

    initial_value = float(equity.iloc[0])
    final_value = float(equity.iloc[-1])

    total_return = (final_value / initial_value) - 1

    periods = len(daily_returns)

    # Calculate actual elapsed calendar time.
    elapsed_days = (
    equity.index[-1] - equity.index[0]
    ).days

    elapsed_years = elapsed_days / 365.25

    if elapsed_years <= 0:
        raise ValueError("Invalid equity curve duration.")

    cagr = (
        (final_value / initial_value)
        ** (1 / elapsed_years)
    ) - 1

    # Annualised volatility.
    daily_volatility = daily_returns.std(ddof=1)

    annualised_volatility = (
        daily_volatility * np.sqrt(TRADING_DAYS_PER_YEAR)
    )

    # Convert annual risk-free rate to an equivalent daily rate.
    daily_risk_free_rate = (
        (1 + risk_free_rate)
        ** (1 / TRADING_DAYS_PER_YEAR)
    ) - 1

    excess_returns = daily_returns - daily_risk_free_rate

    if daily_volatility > 0:
        sharpe_ratio = (
            excess_returns.mean()
            / daily_volatility
        ) * np.sqrt(TRADING_DAYS_PER_YEAR)
    else:
        sharpe_ratio = np.nan

    # Drawdown calculation.
    running_peak = equity.cummax()
    drawdown = (equity / running_peak) - 1

    max_drawdown = float(drawdown.min())

    # Calmar ratio.
    if max_drawdown < 0:
        calmar_ratio = cagr / abs(max_drawdown)
    else:
        calmar_ratio = np.nan

    return {
        "initial_value": initial_value,
        "final_value": final_value,
        "total_return": float(total_return),
        "cagr": float(cagr),
        "elapsed_years": float(elapsed_years),
        "annualised_volatility": float(annualised_volatility),
        "sharpe_ratio": float(sharpe_ratio),
        "max_drawdown": max_drawdown,
        "calmar_ratio": float(calmar_ratio),
        "trading_days": periods,
    }
