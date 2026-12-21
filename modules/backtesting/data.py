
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
from urllib.parse import quote

import pandas as pd

from core.db import load
from core.fetcher import fetch_ohlc
from core.utils import nse_get

logger = logging.getLogger(__name__)

# Google Drive folder dedicated to backtesting.
BACKTEST_FOLDER = "backtest"
DRIVE_UNIVERSES_FOLDER = "backtest/universes"

# Existing screener symbol files remain untouched.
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

# NSE index identifiers used by getIndicesData.
NSE_INDICES = {
    "nifty_50": {
        "name": "NIFTY 50",
        "symbol": "NIFTY 50",
    },
    "nifty_next_50": {
        "name": "NIFTY NEXT 50",
        "symbol": "NIFTY NEXT 50",
    },
    "nifty_100": {
        "name": "NIFTY 100",
        "symbol": "NIFTY 100",
    },
    "nifty_200": {
        "name": "NIFTY 200",
        "symbol": "NIFTY 200",
    },
    "nifty_500": {
        "name": "NIFTY 500",
        "symbol": "NIFTY 500",
    },
    "nifty_total_market": {
        "name": "NIFTY TOTAL MARKET",
        "symbol": "NIFTY TOTAL MKT",
    },
}

NSE_INDEX_URL = (
    "https://www.nseindia.com/api/NextApi/apiClient/"
    "marketWatchApi?functionName=getIndicesData&symbol={}"
)

REQUIRED_COLUMNS = ["Open", "High", "Low", "Close", "Volume"]
DEFAULT_BATCH_SIZE = 100


def _enum_value(value):
    return value.value if hasattr(value, "value") else value


def _extract_records(payload: Any) -> list[dict]:
    """Extract symbol records from supported JSON structures."""

    if isinstance(payload, list):
        return payload

    if isinstance(payload, dict):
        records = payload.get("symbols", [])
        if isinstance(records, list):
            return records

    return []


def _prepare_record(
    record: dict,
    exchange_name: str,
    is_mainboard: bool,
) -> dict | None:
    """Normalize source records into backtesting ticker records."""

    normalized = record.copy()

    symbol = str(normalized.get("symbol") or "").strip().upper()
    yahoo_symbol = str(
        normalized.get("yahoo_symbol") or ""
    ).strip().upper()

    normalized["exchange"] = (
        normalized.get("exchange") or exchange_name
    )

    if exchange_name == "NSE":
        series = str(
            normalized.get("series") or ""
        ).strip().upper()

        if is_mainboard and series and series != "EQ":
            return None

        if not yahoo_symbol and symbol:
            yahoo_symbol = f"{symbol}.NS"

    elif exchange_name == "BSE":
        # Do not guess BSE Yahoo Finance mappings.
        if not yahoo_symbol:
            return None

    if not yahoo_symbol:
        return None

    if not symbol:
        symbol = yahoo_symbol

    normalized["symbol"] = symbol
    normalized["yahoo_symbol"] = yahoo_symbol

    return normalized


def load_nse_index_universe(universe: str) -> tuple[list[dict], dict]:
    """
    Fetch current constituents of an NSE index.

    This uses current membership, not historical index membership.
    """

    universe_key = str(universe).strip().lower()

    if universe_key not in NSE_INDICES:
        raise ValueError(
            f"Unsupported NSE index: {universe_key}. "
            f"Available indices: {', '.join(NSE_INDICES)}"
        )

    index_config = NSE_INDICES[universe_key]
    index_symbol = index_config["symbol"]

    url = NSE_INDEX_URL.format(quote(index_symbol))

    response = nse_get(url)
    payload = response.get("data", {})

    if not isinstance(payload, dict):
        raise ValueError(
            f"Unexpected NSE response for {index_symbol}."
        )

    adu = payload.get("aduCount", {})

    metadata = {
        "index_key": universe_key,
        "index_name": index_config["name"],
        "timestamp": payload.get("timestamp", ""),
        "advances": adu.get("advances", 0),
        "declines": adu.get("declines", 0),
        "unchanged": adu.get("unchange", 0),
        "source": "nse_api",
    }

    raw_records = payload.get("data", [])

    if not isinstance(raw_records, list):
        raise ValueError(
            f"Invalid constituent list returned for {index_symbol}."
        )

    records = []

    for item in raw_records:
        if not isinstance(item, dict):
            continue

        # Priority 1 is the index summary row, not a constituent.
        if item.get("priority") == 1:
            continue

        symbol = str(item.get("symbol") or "").strip().upper()

        if not symbol:
            continue

        record = {
            "symbol": symbol,
            "identifier": item.get("identifier", ""),
            "series": str(item.get("series") or "EQ").upper(),
            "company": item.get("companyName", ""),
            "industry": "",
            "isin": "",
            "listing_date": "",
            "exchange": "NSE",
            "yahoo_symbol": f"{symbol}.NS",
            "is_fno": False,
            "is_etf": False,
            "is_suspended": False,
        }

        # Mainboard equity constituents only by default.
        if record["series"] != "EQ":
            continue

        records.append(record)

    # Avoid silently proceeding with a malformed or empty response.
    if not records:
        raise ValueError(
            f"NSE returned no eligible constituents for {index_symbol}."
        )

    # Remove duplicate symbols.
    unique = {
        record["symbol"]: record
        for record in records
    }

    result = list(unique.values())

    metadata["constituent_count"] = len(result)

    logger.info(
        "NSE index %s: fetched %d constituents",
        index_config["name"],
        len(result),
    )

    return result, metadata


def _load_drive_universe(universe: str) -> list[dict]:
    """
    Load a saved universe from Google Drive/backtest/universes.

    Expected filenames:
        nifty_50.json
        nifty_100.json
        nifty_500.json
        nifty_total_market.json
    """

    filename = f"{universe}.json"

    payload = load(
        filename,
        default=None,
        subfolder=DRIVE_UNIVERSES_FOLDER,
    )

    if payload is None:
        raise FileNotFoundError(
            f"{filename} not found in Google Drive/"
            f"{DRIVE_UNIVERSES_FOLDER}."
        )

    records = _extract_records(payload)

    if not records:
        raise ValueError(
            f"{filename} contains no usable universe records."
        )

    result = []

    for record in records:
        if not isinstance(record, dict):
            continue

        exchange = str(
            record.get("exchange") or "NSE"
        ).upper()

        normalized = _prepare_record(
            record=record,
            exchange_name=exchange,
            is_mainboard=True,
        )

        if normalized is None:
            continue

        if normalized.get("is_suspended", False):
            continue

        result.append(normalized)

    if not result:
        raise ValueError(
            f"No eligible instruments found in {filename}."
        )

    return result


def _load_legacy_exchange_universe(config) -> list[dict]:
    """
    Retain support for existing NSE/BSE symbol files.

    This is used when Google Drive is selected with a legacy
    exchange-based universe configuration.
    """

    exchange_value = _enum_value(config.exchange)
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

            payload = load(
                filename,
                default=None,
                subfolder=SYMBOLS_FOLDER,
            )

            if payload is None:
                if filename in (files["sme"], files["etf"]):
                    logger.warning(
                        "Optional universe file unavailable: %s",
                        filename,
                    )
                    continue

                raise FileNotFoundError(
                    f"{filename} not found in Google Drive/"
                    f"{SYMBOLS_FOLDER}."
                )

            source_records = _extract_records(payload)

            for record in source_records:
                if not isinstance(record, dict):
                    continue

                normalized = _prepare_record(
                    record,
                    exchange_name,
                    is_mainboard,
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

    # Deduplicate by ISIN, preferring NSE.
    unique = {}
    missing_isin = []

    for record in records:
        isin = str(record.get("isin") or "").strip().upper()

        if not isin:
            missing_isin.append(record)
            continue

        if isin not in unique:
            unique[isin] = record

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

    return result


def load_universe(config) -> list[dict]:
    """
    Resolve the constituent universe using the configured source.

    NSE_API:
        Fetch current constituents of the selected NSE index.

    GOOGLE_DRIVE:
        Load a saved index universe from backtest/universes.
    """

    source = str(
        _enum_value(config.universe_source)
    ).lower()

    universe = str(config.universe).strip().lower()

    if source == "nse_api":
        if str(_enum_value(config.exchange)).upper() != "NSE":
            raise ValueError(
                "NSE API universe source supports NSE only."
            )

        records, _metadata = load_nse_index_universe(universe)

    elif source == "google_drive":
        records = _load_drive_universe(universe)

    else:
        raise ValueError(
            f"Unsupported universe source: {source}"
        )

    logger.info(
        "Universe loaded: source=%s, universe=%s, instruments=%d",
        source,
        universe,
        len(records),
    )

    return records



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
    """Complete data-loading pipeline for a backtest."""

    historical_source = str(
        _enum_value(config.historical_data_source)
    ).lower()

    if historical_source == "google_drive":
        raise NotImplementedError(
            "Google Drive historical OHLCV loading is planned "
            "but has not been implemented yet."
        )

    if historical_source != "yfinance":
        raise ValueError(
            f"Unsupported historical data source: {historical_source}"
        )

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
