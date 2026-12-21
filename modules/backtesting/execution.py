
# modules/backtesting/execution.py

"""
DSB Capital - Backtesting Execution Module

Responsibilities:
- Calculate next-session execution prices.
- Apply slippage to buy and sell orders.
- Calculate transaction costs.
- Calculate affordable quantities.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass
class ExecutionResult:
    ticker: str
    side: Literal["BUY", "SELL"]
    quantity: int
    market_price: float
    execution_price: float
    trade_value: float
    transaction_cost: float
    total_cash_flow: float


def calculate_execution_price(
    market_price: float,
    side: str,
    slippage_pct: float,
) -> float:
    """Calculate execution price after slippage."""

    if market_price <= 0:
        raise ValueError("Market price must be positive.")

    if not 0 <= slippage_pct <= 10:
        raise ValueError("Invalid slippage percentage.")

    slippage = slippage_pct / 100

    if side == "BUY":
        return market_price * (1 + slippage)

    if side == "SELL":
        return market_price * (1 - slippage)

    raise ValueError("Side must be BUY or SELL.")


def execute_trade(
    ticker: str,
    side: str,
    quantity: int,
    market_price: float,
    transaction_cost_pct: float,
    slippage_pct: float,
) -> ExecutionResult:
    """Calculate the financial impact of a trade."""

    if side not in ("BUY", "SELL"):
        raise ValueError("Side must be BUY or SELL.")

    if quantity <= 0:
        raise ValueError("Quantity must be positive.")

    if not 0 <= transaction_cost_pct <= 10:
        raise ValueError("Invalid transaction cost percentage.")

    execution_price = calculate_execution_price(
        market_price=market_price,
        side=side,
        slippage_pct=slippage_pct,
    )

    trade_value = execution_price * quantity

    transaction_cost = (
        trade_value * transaction_cost_pct / 100
    )

    if side == "BUY":
        total_cash_flow = -(trade_value + transaction_cost)
    else:
        total_cash_flow = trade_value - transaction_cost

    return ExecutionResult(
        ticker=ticker,
        side=side,
        quantity=quantity,
        market_price=market_price,
        execution_price=execution_price,
        trade_value=trade_value,
        transaction_cost=transaction_cost,
        total_cash_flow=total_cash_flow,
    )


def calculate_affordable_quantity(
    available_cash: float,
    market_price: float,
    transaction_cost_pct: float,
    slippage_pct: float,
) -> int:
    """Calculate maximum whole shares affordable with available cash."""

    if available_cash <= 0 or market_price <= 0:
        return 0

    execution_price = calculate_execution_price(
        market_price=market_price,
        side="BUY",
        slippage_pct=slippage_pct,
    )

    cost_per_share = execution_price * (
        1 + transaction_cost_pct / 100
    )

    return int(available_cash // cost_per_share)
