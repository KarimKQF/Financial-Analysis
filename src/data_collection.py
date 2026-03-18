import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yfinance as yf

from config import BASE_DIR, HISTORICAL_YEARS, RAW_DATA_DIR, TABLES_DIR, TICKERS
from src.utils import write_dataframe

STATEMENT_FETCH_PLAN = {
    "income": {
        "attributes": ["income_stmt", "financials"],
        "methods": ["get_income_stmt", "get_financials"],
    },
    "balance": {
        "attributes": ["balance_sheet"],
        "methods": ["get_balance_sheet"],
    },
    "cashflow": {
        "attributes": ["cashflow", "cash_flow"],
        "methods": ["get_cashflow", "get_cash_flow"],
    },
}


def download_financials(refresh: bool = False) -> pd.DataFrame:
    """Download annual statements or reuse local cached CSV files when possible."""
    status_rows = []

    for ticker in TICKERS:
        stock = yf.Ticker(ticker)

        for statement_name, fetch_plan in STATEMENT_FETCH_PLAN.items():
            output_path = RAW_DATA_DIR / f"{ticker}_{statement_name}.csv"
            action = "used_cached_file"
            notes = ""

            if refresh or not output_path.exists():
                frame = _fetch_statement_frame(stock, fetch_plan)
                if frame is not None and not frame.empty:
                    prepared = _prepare_statement_frame(frame)
                    if not prepared.empty:
                        write_dataframe(prepared, output_path, index=True)
                        action = "downloaded_from_yahoo"
                    else:
                        action = "failed_empty_after_normalization"
                        notes = "Statement was returned but contained no valid annual columns."
                elif output_path.exists():
                    action = "kept_existing_cache_after_download_failure"
                    notes = "Live download failed, cached CSV reused."
                else:
                    action = "missing"
                    notes = "No live data and no cached CSV available."
            elif output_path.exists():
                action = "used_cached_file"

            status_rows.append(
                {
                    "Ticker": ticker,
                    "Statement": statement_name,
                    "Status": action,
                    "Output Path": _portable_path(output_path),
                    "Notes": notes,
                }
            )

    return pd.DataFrame(status_rows)


def get_market_data(historical_df: pd.DataFrame) -> pd.DataFrame:
    """Build annual market data needed for valuation ratios."""
    rows = []
    market_columns = [
        "Ticker",
        "Year",
        "Type",
        "Year End Price",
        "Market Cap",
        "Share Count",
        "Market Data Source",
    ]

    for ticker in TICKERS:
        ticker_history = historical_df[
            (historical_df["Ticker"] == ticker) & (historical_df["Type"] == "Actual")
        ].sort_values("Year")
        if ticker_history.empty:
            continue

        stock = yf.Ticker(ticker)
        price_history = _fetch_price_history(stock, ticker_history)
        current_share_count = _fetch_current_share_count(stock)

        for _, row in ticker_history.iterrows():
            statement_date = pd.to_datetime(row.get("Statement Date"), errors="coerce")
            year_end_price = _find_price_near_statement_date(price_history, statement_date)
            share_count = row.get("Share Count")
            share_source = "historical_statement_share_count"

            if pd.isna(share_count) and current_share_count is not None:
                share_count = current_share_count
                share_source = "current_share_count_fallback"
            elif pd.isna(share_count):
                share_source = "missing_share_count"

            market_cap = np.nan
            if pd.notna(year_end_price) and pd.notna(share_count):
                market_cap = float(year_end_price) * float(share_count)

            rows.append(
                {
                    "Ticker": ticker,
                    "Year": int(row["Year"]),
                    "Type": "Actual",
                    "Year End Price": year_end_price,
                    "Market Cap": market_cap,
                    "Share Count": share_count,
                    "Market Data Source": share_source,
                }
            )

    market_df = pd.DataFrame(rows, columns=market_columns)
    cached_market_df = _load_cached_market_data()
    if not cached_market_df.empty:
        market_df = _merge_with_cached_market_data(market_df, cached_market_df, market_columns)
    write_dataframe(market_df, TABLES_DIR / "market_data.csv")
    write_dataframe(market_df, RAW_DATA_DIR / "market_data.csv")
    return market_df


def _fetch_statement_frame(stock: yf.Ticker, fetch_plan: dict[str, list[str]]) -> pd.DataFrame | None:
    for method_name in fetch_plan["methods"]:
        candidate = getattr(stock, method_name, None)
        frame = _resolve_yfinance_candidate(candidate)
        if frame is not None and not frame.empty:
            return frame

    for attribute_name in fetch_plan["attributes"]:
        candidate = getattr(stock, attribute_name, None)
        frame = _resolve_yfinance_candidate(candidate)
        if frame is not None and not frame.empty:
            return frame

    return None


def _resolve_yfinance_candidate(candidate: Any) -> pd.DataFrame | None:
    if candidate is None:
        return None

    if callable(candidate):
        for kwargs in ({"freq": "yearly"}, {"pretty": False}, {}):
            try:
                value = candidate(**kwargs)
                frame = _as_dataframe(value)
                if frame is not None and not frame.empty:
                    return frame
            except TypeError:
                continue
            except Exception as exc:
                logging.warning("yfinance request failed: %s", exc)
                return None
        return None

    return _as_dataframe(candidate)


def _as_dataframe(value: Any) -> pd.DataFrame | None:
    if value is None:
        return None
    frame = pd.DataFrame(value).copy()
    return frame if not frame.empty else None


def _prepare_statement_frame(frame: pd.DataFrame) -> pd.DataFrame:
    frame = pd.DataFrame(frame).copy()
    if frame.empty:
        return frame

    if _should_transpose(frame):
        frame = frame.T

    frame.index = frame.index.astype(str).str.strip()
    frame.columns = pd.to_datetime(frame.columns, errors="coerce")
    frame = frame.loc[:, ~frame.columns.isna()]
    frame = frame.sort_index(axis=1)
    if frame.empty:
        return frame

    frame = frame.iloc[:, -HISTORICAL_YEARS:]
    frame.columns = [column.strftime("%Y-%m-%d") for column in frame.columns]
    return frame


def _should_transpose(frame: pd.DataFrame) -> bool:
    column_dates = pd.to_datetime(frame.columns, errors="coerce")
    index_dates = pd.to_datetime(frame.index, errors="coerce")
    return index_dates.notna().sum() > column_dates.notna().sum()


def _fetch_price_history(stock: yf.Ticker, historical_df: pd.DataFrame) -> pd.DataFrame:
    dates = pd.to_datetime(historical_df["Statement Date"], errors="coerce").dropna()
    if dates.empty:
        return pd.DataFrame()

    start_date = (dates.min() - pd.Timedelta(days=400)).strftime("%Y-%m-%d")
    end_date = (dates.max() + pd.Timedelta(days=30)).strftime("%Y-%m-%d")

    try:
        history = stock.history(start=start_date, end=end_date, auto_adjust=False)
    except Exception as exc:
        logging.warning("Unable to fetch price history for %s: %s", stock.ticker, exc)
        return pd.DataFrame()

    if history.empty:
        return history

    history = history.copy()
    history_index = pd.to_datetime(history.index)
    if getattr(history_index, "tz", None) is not None:
        history.index = history_index.tz_localize(None)
    else:
        history.index = history_index
    return history


def _fetch_current_share_count(stock: yf.Ticker) -> float | None:
    try:
        info = stock.info
    except Exception as exc:
        logging.warning("Unable to fetch share count for %s: %s", stock.ticker, exc)
        return None

    for key in ("sharesOutstanding", "impliedSharesOutstanding"):
        value = info.get(key)
        if value:
            try:
                return float(value)
            except (TypeError, ValueError):
                return None
    return None


def _find_price_near_statement_date(price_history: pd.DataFrame, statement_date: pd.Timestamp):
    if price_history.empty or pd.isna(statement_date):
        return np.nan

    on_or_before = price_history.loc[price_history.index <= statement_date]
    if not on_or_before.empty:
        return float(on_or_before["Close"].iloc[-1])

    on_or_after = price_history.loc[price_history.index >= statement_date]
    if not on_or_after.empty:
        return float(on_or_after["Close"].iloc[0])

    return np.nan


def _portable_path(path: Path) -> str:
    try:
        return path.relative_to(BASE_DIR).as_posix()
    except ValueError:
        return path.name


def _load_cached_market_data() -> pd.DataFrame:
    cached_path = RAW_DATA_DIR / "market_data.csv"
    if not cached_path.exists():
        return pd.DataFrame()
    try:
        cached_df = pd.read_csv(cached_path)
    except Exception as exc:
        logging.warning("Unable to load cached market data: %s", exc)
        return pd.DataFrame()
    return cached_df


def _merge_with_cached_market_data(
    market_df: pd.DataFrame,
    cached_market_df: pd.DataFrame,
    market_columns: list[str],
) -> pd.DataFrame:
    if market_df.empty:
        logging.info("Using cached market data because no live market inputs were available")
        return cached_market_df[market_columns].copy()

    merged = market_df.merge(
        cached_market_df[market_columns],
        how="outer",
        on=["Ticker", "Year", "Type"],
        suffixes=("", "_cached"),
    )

    reused_cache = False
    for column in ["Year End Price", "Market Cap", "Share Count", "Market Data Source"]:
        cached_column = f"{column}_cached"
        if cached_column not in merged.columns:
            continue
        before_missing = merged[column].isna().sum()
        merged[column] = merged[column].combine_first(merged[cached_column])
        after_missing = merged[column].isna().sum()
        reused_cache = reused_cache or after_missing < before_missing
        merged = merged.drop(columns=[cached_column])

    if reused_cache:
        logging.info("Reused cached market data for unavailable live market inputs")

    return merged[market_columns].copy()
