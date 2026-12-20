
"""
Backtesting historical data adapter.

Responsibilities:
- Load exchange universes from Google Drive.
- Normalize NSE symbol-master records into Yahoo ticker records.
- Filter suspended securities, ETFs and non-equity instruments.
- Deduplicate combined NSE/BSE universes using ISIN.
- Fetch historical OHLCV through core.fetcher.
- Return normalized price data for the backtesting engine.
"""

import logging
from datetime import date
from typing import Any

import pandas as pd

from core.db import load
from core.fetcher import fetch_ohlc

logger = logging.getLogger(__name__)

SYMBOLS_FOLDER = "symbols"

UNIVERSE_FILES = {
    "NSE": {
        "mainboard": "nse_symbols.json",
        "sme": "nse_sme_symbols.json",
        "etf": "nse_etf.json",
    },
    "BSE": {
        "mainboard": "bse_symbols.json",
        "sme": "bse_sme_symbols.json",
        "etf": "bse_etf.json",
    },
}

REQUIRED_COLUMNS = ["Open", "High", "Low", "Close", "Volume"]

DEFAULT_BATCH_SIZE = 100


def _extract_records(payload: Any) -> list[dict]:
    """Extract symbol records from supported JSON structures."""

    if isinstance(payload, list):
        return payload

    if isinstance(payload, dict):
        records = payload.get("symbols", [])
        if isinstance(records, list):
            return records

    return []


def _load_exchange_file(filename: str) -> list[dict]:
    """Load one symbol file from the Google Drive symbols folder."""

    payload = load(
        filename,
        default=None,
        subfolder=SYMBOLS_FOLDER,
    )

    if payload is None:
        raise FileNotFoundError(
            f"{filename} not found in Google Drive/{SYMBOLS_FOLDER}."
        )

    records = _extract_records(payload)

    if not records:
        raise ValueError(
            f"{filename} exists but contains no usable symbol records."
        )

    return records


def _prepare_record(
    record: dict,
    exchange_name: str,
    is_mainboard: bool,
) -> dict | None:
    """
    Normalize a source record for backtesting.

    NSE symbol-master records use 'symbol' rather than 'yahoo_symbol'.
    NSE Yahoo tickers are derived by appending '.NS'.

    BSE records continue to require an existing yahoo_symbol.
    """

    normalized = record.copy()

    symbol = str(normalized.get("symbol") or "").strip().upper()
    yahoo_symbol = str(
        normalized.get("yahoo_symbol") or ""
    ).strip().upper()

    normalized["exchange"] = (
        normalized.get("exchange") or exchange_name
    )

    if exchange_name == "NSE":
        series = str(normalized.get("series") or "").strip().upper()

        # The NSE mainboard file contains both EQ and BZ records.
        if is_mainboard and series and series != "EQ":
            return None

        if not yahoo_symbol and symbol:
            yahoo_symbol = f"{symbol}.NS"

    elif exchange_name == "BSE":
        # Do not guess BSE Yahoo ticker mappings.
        if not yahoo_symbol:
            return None

    if not yahoo_symbol:
        return None

    normalized["yahoo_symbol"] = yahoo_symbol

    # Preserve the exchange symbol even if the source only had
    # a Yahoo ticker.
    if not symbol:
        normalized["symbol"] = yahoo_symbol

    return normalized


def load_universe(config) -> list[dict]:
    """
    Load the requested NSE/BSE universe.

    NSE is preferred when the same ISIN appears on both exchanges.
    BSE-only securities are retained.

    SME and ETF instruments are optional.
    Suspended securities are excluded.
    """

    exchange_value = config.exchange

    if hasattr(exchange_value, "value"):
        exchange = str(exchange_value.value).upper()
    else:
        exchange = str(exchange_value).upper()

    if exchange == "NSE + BSE":
        exchange = "BOTH"

    if exchange not in {"NSE", "BSE", "BOTH"}:
        raise ValueError(f"Unsupported exchange: {exchange}")

    exchanges = (
        ["NSE", "BSE"] if exchange == "BOTH" else [exchange]
    )

    records = []

    for exchange_name in exchanges:
        files = UNIVERSE_FILES[exchange_name]

        selected_files = [files["mainboard"]]

        if config.include_sme:
            selected_files.append(files["sme"])

        if config.include_etfs:
            selected_files.append(files["etf"])

        for filename in selected_files:
            is_mainboard = filename == files["mainboard"]

            try:
                exchange_records = _load_exchange_file(filename)

                prepared_count = 0

                for record in exchange_records:
                    if not isinstance(record, dict):
                        continue

                    normalized = _prepare_record(
                        record=record,
                        exchange_name=exchange_name,
                        is_mainboard=is_mainboard,
                    )

                    if normalized is None:
                        continue

                    if normalized.get("is_suspended", False):
                        continue

                    if (
                        normalized.get("is_etf", False)
                        and not config.include_etfs
                    ):
                        continue

                    records.append(normalized)
                    prepared_count += 1

                logger.info(
                    "%s: loaded %d usable records from %s",
                    exchange_name,
                    prepared_count,
                    filename,
                )

            except FileNotFoundError:
                # Optional universe files may not exist.
                if filename in (files["sme"], files["etf"]):
                    logger.warning(
                        "Optional universe file unavailable: %s",
                        filename,
                    )
                    continue

                raise

    # Deduplicate by ISIN, preferring NSE records.
    unique = {}
    missing_isin = []

    for record in records:
        isin = record.get("isin")

        if not isin:
            missing_isin.append(record)
            continue

        isin = str(isin).strip().upper()

        if not isin:
            missing_isin.append(record)
            continue

        if isin not in unique:
            unique[isin] = record

    # Retain records without ISIN using exchange/ticker identity.
    seen_missing = set()

    for record in missing_isin:
        key = (
            record.get("exchange"),
            record.get("yahoo_symbol"),
        )

        if key not in seen_missing:
            unique[f"MISSING:{key}"] = record
            seen_missing.add(key)

    result = list(unique.values())

    if not result:
        raise ValueError("No eligible instruments found in the universe.")

    logger.info(
        "Universe loaded: %d instruments",
        len(result),
    )

    return result


def _required_period(start_date: date) -> str:
    """
    Select a yfinance-compatible period.

    Adds one year of historical buffer for indicator warm-up.
    Exact end-date filtering is applied after fetching.
    """

    buffered_start = pd.Timestamp(start_date) - pd.DateOffset(years=1)

    years = (
        pd.Timestamp.today().normalize() - buffered_start
    ).days / 365.25

    if years <= 1:
        return "1y"
    if years <= 2:
        return "2y"
    if years <= 5:
        return "5y"
    if years <= 10:
        return "10y"

    return "max"


def _extract_ticker_frame(
    raw: pd.DataFrame,
    ticker: str,
) -> pd.DataFrame | None:
    """Extract one ticker from a flat or MultiIndex DataFrame."""

    if raw is None or raw.empty:
        return None

    if not isinstance(raw.columns, pd.MultiIndex):
        return raw.copy()

    for level in range(raw.columns.nlevels):
        values = raw.columns.get_level_values(level)

        if ticker in values:
            frame = raw.xs(
                ticker,
                axis=1,
                level=level,
                drop_level=True,
            )

            if isinstance(frame.columns, pd.MultiIndex):
                frame.columns = frame.columns.get_level_values(0)

            return frame.copy()

    return None


def _normalize_price_frame(
    frame: pd.DataFrame,
    start_date: date,
    end_date: date,
) -> pd.DataFrame | None:
    """Normalize OHLCV data while retaining indicator warm-up history."""

    if frame is None or frame.empty:
        return None

    frame = frame.copy()

    frame.columns = [
        str(column).strip().title()
        for column in frame.columns
    ]

    if not all(column in frame.columns for column in REQUIRED_COLUMNS):
        return None

    frame = frame[REQUIRED_COLUMNS]

    frame.index = pd.to_datetime(frame.index)

    if frame.index.tz is not None:
        frame.index = frame.index.tz_localize(None)

    frame = frame.sort_index()
    frame = frame[~frame.index.duplicated(keep="last")]

    for column in REQUIRED_COLUMNS:
        frame[column] = pd.to_numeric(
            frame[column],
            errors="coerce",
        )

    frame = frame.dropna(subset=["Open", "High", "Low", "Close"])

    frame = frame[
        (frame["Open"] > 0)
        & (frame["High"] > 0)
        & (frame["Low"] > 0)
        & (frame["Close"] > 0)
    ]

    # Keep observations before start_date for indicator warm-up.
    # The portfolio engine must restrict performance calculations
    # to the actual backtest start and end dates.
    end = pd.Timestamp(end_date)
    frame = frame.loc[frame.index <= end]

    if frame.empty:
        return None

    return frame


def fetch_historical_data(
    tickers: list[str],
    start_date: date,
    end_date: date,
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> dict:
    """
    Fetch historical daily OHLCV data in batches.

    All downloads go through core.fetcher.fetch_ohlc.
    """

    if not tickers:
        raise ValueError("No tickers supplied.")

    if end_date <= start_date:
        raise ValueError("End date must be after start date.")

    if batch_size < 1:
        raise ValueError("Batch size must be at least 1.")

    period = _required_period(start_date)

    prices = {}
    failed = []

    tickers = list(dict.fromkeys(tickers))

    logger.info(
        "Fetching %d tickers using period=%s",
        len(tickers),
        period,
    )

    for offset in range(0, len(tickers), batch_size):
        batch = tickers[offset:offset + batch_size]

        try:
            raw = fetch_ohlc(
                batch,
                period=period,
                interval="1d",
            )

        except Exception as exc:
            logger.exception(
                "Batch download failed at offset %d",
                offset,
            )

            failed.extend(
                {"ticker": ticker, "reason": str(exc)}
                for ticker in batch
            )
            continue

        if raw is None or raw.empty:
            failed.extend(
                {"ticker": ticker, "reason": "No data returned"}
                for ticker in batch
            )
            continue

        for ticker in batch:
            try:
                frame = _extract_ticker_frame(raw, ticker)

                normalized = _normalize_price_frame(
                    frame,
                    start_date,
                    end_date,
                )

                if normalized is None:
                    failed.append({
                        "ticker": ticker,
                        "reason": "No valid OHLCV data in requested date range",
                    })
                    continue

                if len(normalized) < 10:
                    failed.append({
                        "ticker": ticker,
                        "reason": "Insufficient historical observations",
                    })
                    continue

                prices[ticker] = normalized

            except Exception as exc:
                logger.exception(
                    "Failed to process ticker %s",
                    ticker,
                )

                failed.append({
                    "ticker": ticker,
                    "reason": str(exc),
                })

    logger.info(
        "Historical data loaded: %d successful, %d failed",
        len(prices),
        len(failed),
    )

    return {
        "prices": prices,
        "requested": len(tickers),
        "loaded": len(prices),
        "failed": failed,
        "period": period,
        "start_date": str(start_date),
        "end_date": str(end_date),
    }


def load_backtest_data(config) -> dict:
    """
    Complete data-loading pipeline for a backtest.

    Returns:
    - eligible instrument records
    - historical OHLCV by Yahoo ticker
    - loading diagnostics
    """

    universe = load_universe(config)

    ticker_records = {
        record["yahoo_symbol"]: record
        for record in universe
    }

    tickers = list(ticker_records)

    historical = fetch_historical_data(
        tickers=tickers,
        start_date=config.start_date,
        end_date=config.end_date,
    )

    return {
        "universe": universe,
        "ticker_records": ticker_records,
        **historical,
    }
