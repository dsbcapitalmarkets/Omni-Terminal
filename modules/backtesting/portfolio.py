
# modules/backtesting/portfolio.py

"""
DSB Capital - Portfolio Management

Responsibilities:
- Maintain cash and stock holdings.
- Calculate portfolio market value.
- Allocate capital equally across selected stocks.
- Rebalance existing holdings.
- Execute trades through execution.py.
"""

import logging
from dataclasses import dataclass, field

from modules.backtesting.execution import (
    ExecutionResult,
    execute_trade,
    calculate_affordable_quantity,
)

logger = logging.getLogger(__name__)


@dataclass
class Portfolio:
    initial_capital: float

    cash: float = field(init=False)
    positions: dict[str, int] = field(default_factory=dict)
    last_prices: dict[str, float] = field(default_factory=dict)
    trades: list[ExecutionResult] = field(default_factory=list)

    def __post_init__(self):
        if self.initial_capital <= 0:
            raise ValueError("Initial capital must be positive.")

        self.cash = float(self.initial_capital)

    def update_prices(self, prices: dict[str, float]) -> None:
        """Update the latest known market prices."""

        for ticker, price in prices.items():
            if price is not None and price > 0:
                self.last_prices[ticker] = float(price)

    def market_value(self) -> float:
        """Calculate the market value of current holdings."""

        return sum(
            quantity * self.last_prices.get(ticker, 0.0)
            for ticker, quantity in self.positions.items()
        )

    def total_value(self) -> float:
        """Calculate total portfolio equity."""

        return self.cash + self.market_value()

    def apply_trade(
        self,
        ticker: str,
        side: str,
        quantity: int,
        market_price: float,
        transaction_cost_pct: float,
        slippage_pct: float,
    ) -> ExecutionResult:
        """Execute a trade and update portfolio holdings."""

        if side == "SELL":
            held_quantity = self.positions.get(ticker, 0)

            if quantity > held_quantity:
                raise ValueError(
                    f"Cannot sell {quantity} shares of {ticker}; "
                    f"only {held_quantity} held."
                )

        result = execute_trade(
            ticker=ticker,
            side=side,
            quantity=quantity,
            market_price=market_price,
            transaction_cost_pct=transaction_cost_pct,
            slippage_pct=slippage_pct,
        )

        if side == "BUY" and -result.total_cash_flow > self.cash:
            raise ValueError("Insufficient cash for purchase.")

        self.cash += result.total_cash_flow

        if side == "BUY":
            self.positions[ticker] = (
                self.positions.get(ticker, 0) + quantity
            )

        else:
            remaining = self.positions.get(ticker, 0) - quantity

            if remaining > 0:
                self.positions[ticker] = remaining
            else:
                self.positions.pop(ticker, None)

        self.last_prices[ticker] = float(market_price)
        self.trades.append(result)

        return result

    def rebalance(
        self,
        target_tickers: list[str],
        open_prices: dict[str, float],
        max_exposure_pct: float = 100.0,
        transaction_cost_pct: float = 0.10,
        slippage_pct: float = 0.05,
    ) -> list[ExecutionResult]:
        """
        Rebalance portfolio to equal-weight target positions.

        Existing holdings are adjusted rather than liquidated
        and repurchased unnecessarily.

        Stocks without a valid execution price are skipped.
        """

        if not 0 < max_exposure_pct <= 100:
            raise ValueError("Exposure must be between 0 and 100.")

        self.update_prices(open_prices)

        targets = list(dict.fromkeys(
            ticker for ticker in target_tickers
            if ticker in open_prices
            and open_prices[ticker] is not None
            and open_prices[ticker] > 0
        ))

        if not targets:
            executed = []

            for ticker, quantity in list(self.positions.items()):
                price = open_prices.get(ticker)

                if price is None or price <= 0:
                    continue

                result = self.apply_trade(
                    ticker=ticker,
                    side="SELL",
                    quantity=quantity,
                    market_price=price,
                    transaction_cost_pct=transaction_cost_pct,
                    slippage_pct=slippage_pct,
                )

                executed.append(result)

            return executed

        equity = self.total_value()

        if equity <= 0:
            raise ValueError("Portfolio equity must be positive.")

        target_allocation = (
            equity * max_exposure_pct / 100 / len(targets)
        )

        target_quantities = {}

        for ticker in targets:
            price = open_prices[ticker]

            # Include buy-side slippage and transaction costs.
            quantity = calculate_affordable_quantity(
                available_cash=target_allocation,
                market_price=price,
                transaction_cost_pct=transaction_cost_pct,
                slippage_pct=slippage_pct,
            )

            target_quantities[ticker] = quantity

        executed = []

        # 1. Sell positions no longer in the target portfolio.
        # 2. Reduce positions that exceed target quantities.
        for ticker, held_quantity in list(self.positions.items()):

            if ticker not in open_prices:
                continue

            if ticker not in target_quantities:
                desired_quantity = 0
            else:
                desired_quantity = target_quantities[ticker]

            excess = held_quantity - desired_quantity

            if excess > 0:
                result = self.apply_trade(
                    ticker=ticker,
                    side="SELL",
                    quantity=excess,
                    market_price=open_prices[ticker],
                    transaction_cost_pct=transaction_cost_pct,
                    slippage_pct=slippage_pct,
                )

                executed.append(result)

        # 3. Buy additional shares where cash permits.
        for ticker in targets:

            desired_quantity = target_quantities[ticker]
            held_quantity = self.positions.get(ticker, 0)

            additional_quantity = desired_quantity - held_quantity

            if additional_quantity <= 0:
                continue

            affordable = calculate_affordable_quantity(
                available_cash=self.cash,
                market_price=open_prices[ticker],
                transaction_cost_pct=transaction_cost_pct,
                slippage_pct=slippage_pct,
            )

            quantity = min(additional_quantity, affordable)

            if quantity <= 0:
                continue

            result = self.apply_trade(
                ticker=ticker,
                side="BUY",
                quantity=quantity,
                market_price=open_prices[ticker],
                transaction_cost_pct=transaction_cost_pct,
                slippage_pct=slippage_pct,
            )

            executed.append(result)

        logger.info(
            "Portfolio rebalanced: %d positions, cash %.2f, equity %.2f",
            len(self.positions),
            self.cash,
            self.total_value(),
        )

        return executed
