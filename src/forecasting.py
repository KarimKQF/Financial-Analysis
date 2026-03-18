import logging

import numpy as np
import pandas as pd

from config import (
    FORECAST_METRICS,
    FORECAST_METHOD,
    FORECAST_YEARS,
    NON_NEGATIVE_FORECAST_METRICS,
    TICKERS,
)


def forecast_financials(historical_df: pd.DataFrame) -> pd.DataFrame:
    """Forecast the next two annual observations using a simple linear trend."""
    if historical_df.empty:
        return pd.DataFrame()

    forecast_rows = []

    for ticker in TICKERS:
        ticker_df = historical_df[
            (historical_df["Ticker"] == ticker) & (historical_df["Type"] == "Actual")
        ].sort_values("Year")
        if ticker_df.empty:
            continue

        last_year = int(ticker_df["Year"].max())
        forecast_years = [last_year + offset for offset in range(1, FORECAST_YEARS + 1)]
        base_frame = pd.DataFrame(
            {
                "Ticker": ticker,
                "Year": forecast_years,
                "Statement Date": _build_forecast_statement_dates(ticker_df, forecast_years),
                "Type": "Forecast",
                "Forecast Method": FORECAST_METHOD,
                "Market Data Source": "forecast_from_historical_market_inputs",
            }
        )

        for metric in FORECAST_METRICS:
            base_frame[metric] = _forecast_series(ticker_df, metric, forecast_years)

        base_frame["FCF"] = _derive_fcf(base_frame)
        base_frame["Market Cap"] = _derive_market_cap(base_frame)
        forecast_rows.append(base_frame)

    if not forecast_rows:
        logging.warning("No forecast rows could be created")
        return pd.DataFrame()

    forecast_df = pd.concat(forecast_rows, ignore_index=True, sort=False)
    return forecast_df.sort_values(["Ticker", "Year"]).reset_index(drop=True)


def _forecast_series(ticker_df: pd.DataFrame, metric: str, forecast_years: list[int]) -> pd.Series:
    if metric not in ticker_df.columns:
        return pd.Series([np.nan] * len(forecast_years), index=range(len(forecast_years)))

    numeric_series = pd.to_numeric(ticker_df[metric], errors="coerce")
    valid_mask = numeric_series.notna()
    if valid_mask.sum() == 0:
        return pd.Series([np.nan] * len(forecast_years), index=range(len(forecast_years)))

    if valid_mask.sum() == 1:
        value = float(numeric_series[valid_mask].iloc[0])
        predictions = np.repeat(value, len(forecast_years))
    else:
        x = ticker_df.loc[valid_mask, "Year"].astype(float).to_numpy()
        y = numeric_series[valid_mask].astype(float).to_numpy()
        coefficients = np.polyfit(x, y, 1)
        trend = np.poly1d(coefficients)
        predictions = trend(forecast_years)

    if metric in NON_NEGATIVE_FORECAST_METRICS:
        predictions = np.clip(predictions, 0, None)

    return pd.Series(predictions, index=range(len(forecast_years)))


def _derive_fcf(frame: pd.DataFrame) -> pd.Series:
    if "OCF" not in frame.columns or "CapEx" not in frame.columns:
        return pd.Series(np.nan, index=frame.index)
    return frame["OCF"] - frame["CapEx"].abs()


def _derive_market_cap(frame: pd.DataFrame) -> pd.Series:
    if "Year End Price" not in frame.columns or "Share Count" not in frame.columns:
        return pd.Series(np.nan, index=frame.index)
    return frame["Year End Price"] * frame["Share Count"]


def _build_forecast_statement_dates(ticker_df: pd.DataFrame, forecast_years: list[int]) -> list[str]:
    last_statement_date = pd.to_datetime(ticker_df["Statement Date"], errors="coerce").dropna().max()
    if pd.isna(last_statement_date):
        return [f"{year}-12-31" for year in forecast_years]

    month = int(last_statement_date.month)
    day = int(last_statement_date.day)
    dates = []

    for year in forecast_years:
        month_end_day = pd.Timestamp(year=year, month=month, day=1).days_in_month
        safe_day = min(day, month_end_day)
        dates.append(pd.Timestamp(year=year, month=month, day=safe_day).strftime("%Y-%m-%d"))

    return dates
