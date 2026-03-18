import logging
from contextlib import contextmanager

import numpy as np
import pandas as pd
import yfinance as yf

from config import ESG_MANUAL_FILE, TABLES_DIR, TICKERS
from src.utils import ensure_dirs, write_dataframe

ESG_COLUMNS = [
    "Total ESG Score",
    "Environmental Score",
    "Social Score",
    "Governance Score",
]


def create_esg_template() -> None:
    """Create the manual ESG fallback template when it is missing."""
    ensure_dirs([ESG_MANUAL_FILE.parent])
    if ESG_MANUAL_FILE.exists():
        return

    template = pd.DataFrame(
        {
            "Ticker": TICKERS,
            "Total ESG Score": [pd.NA] * len(TICKERS),
            "Environmental Score": [pd.NA] * len(TICKERS),
            "Social Score": [pd.NA] * len(TICKERS),
            "Governance Score": [pd.NA] * len(TICKERS),
            "Source Notes": [pd.NA] * len(TICKERS),
        }
    )
    write_dataframe(template, ESG_MANUAL_FILE)
    logging.info("Created manual ESG template at %s", ESG_MANUAL_FILE)


def collect_esg_data() -> pd.DataFrame:
    """Collect Yahoo ESG data when available, otherwise use the manual fallback file."""
    rows = []
    manual_df = _load_manual_esg()

    for ticker in TICKERS:
        live_scores = _fetch_live_esg_scores(ticker)
        manual_row = _get_manual_row(manual_df, ticker)

        if live_scores:
            row = {"Ticker": ticker, **live_scores, "Source": "Yahoo Finance Sustainability"}
        elif manual_row is not None and _manual_row_has_scores(manual_row):
            row = {
                "Ticker": ticker,
                **_manual_scores_to_dict(manual_row),
                "Source": "Manual Fallback",
            }
            logging.info("Using manual ESG fallback for %s", ticker)
        else:
            row = {
                "Ticker": ticker,
                "Total ESG Score": np.nan,
                "Environmental Score": np.nan,
                "Social Score": np.nan,
                "Governance Score": np.nan,
                "Source": "Missing",
            }

        if manual_row is not None and "Source Notes" in manual_row.index:
            row["Source Notes"] = manual_row.get("Source Notes")

        rows.append(row)

    esg_df = pd.DataFrame(rows)
    write_dataframe(esg_df, TABLES_DIR / "esg_scores.csv")
    return esg_df


def analyze_esg_vs_financial(esg_df: pd.DataFrame, historical_ratios: pd.DataFrame) -> pd.DataFrame:
    """Create a descriptive ESG vs financial-condition comparison without causal claims."""
    actual_ratios = historical_ratios[historical_ratios["Type"] == "Actual"].copy()
    if actual_ratios.empty:
        summary = pd.DataFrame()
        write_dataframe(summary, TABLES_DIR / "esg_vs_financial_summary.csv")
        return summary

    latest_ratios = (
        actual_ratios.sort_values(["Ticker", "Year"])
        .groupby("Ticker", as_index=False)
        .tail(1)
        .copy()
    )
    summary = latest_ratios[
        [
            "Ticker",
            "Year",
            "Net Margin",
            "Current Ratio",
            "Debt-to-Assets",
            "Price-to-Sales",
            "Price-to-Book",
            "P/E",
        ]
    ].merge(esg_df, how="left", on="Ticker")

    summary["ESG Rank (1=best)"] = summary["Total ESG Score"].rank(method="min", ascending=True)
    summary["Profitability Rank (1=best)"] = summary["Net Margin"].rank(method="min", ascending=False)
    summary["Liquidity Rank (1=best)"] = summary["Current Ratio"].rank(method="min", ascending=False)
    summary["Leverage Rank (1=best)"] = summary["Debt-to-Assets"].rank(method="min", ascending=True)
    summary["Average Financial Rank"] = summary[
        ["Profitability Rank (1=best)", "Liquidity Rank (1=best)", "Leverage Rank (1=best)"]
    ].mean(axis=1)
    summary["ESG-Financial Note"] = summary.apply(_build_esg_financial_note, axis=1)
    summary["Interpretation"] = (
        "Descriptive comparison only. The project does not claim that ESG causes financial outcomes."
    )

    write_dataframe(summary, TABLES_DIR / "esg_vs_financial_summary.csv")
    return summary


def _load_manual_esg() -> pd.DataFrame:
    if not ESG_MANUAL_FILE.exists():
        return pd.DataFrame()
    try:
        manual_df = pd.read_csv(ESG_MANUAL_FILE)
    except Exception as exc:
        logging.warning("Unable to load manual ESG file: %s", exc)
        return pd.DataFrame()

    expected_columns = {"Ticker", *ESG_COLUMNS}
    if not expected_columns.issubset(set(manual_df.columns)):
        logging.warning("Manual ESG file does not match the expected schema")
        return pd.DataFrame()

    return manual_df


def _get_manual_row(manual_df: pd.DataFrame, ticker: str):
    if manual_df.empty:
        return None
    matching_rows = manual_df[manual_df["Ticker"] == ticker]
    if matching_rows.empty:
        return None
    return matching_rows.iloc[0]


def _manual_row_has_scores(row: pd.Series) -> bool:
    for column in ESG_COLUMNS:
        value = pd.to_numeric(row.get(column), errors="coerce")
        if pd.notna(value):
            return True
    return False


def _fetch_live_esg_scores(ticker: str) -> dict[str, float]:
    try:
        with _quiet_yfinance_logger():
            stock = yf.Ticker(ticker)
            sustainability = _resolve_sustainability_object(stock)
    except Exception as exc:
        logging.warning("Yahoo ESG fetch failed for %s: %s", ticker, exc)
        return {}

    if sustainability is None or sustainability.empty:
        return {}

    normalized = _normalize_sustainability(sustainability)
    result = {
        "Total ESG Score": normalized.get("totalesg"),
        "Environmental Score": normalized.get("environmentscore"),
        "Social Score": normalized.get("socialscore"),
        "Governance Score": normalized.get("governancescore"),
    }

    if all(pd.isna(value) for value in result.values()):
        return {}
    return result


def _resolve_sustainability_object(stock: yf.Ticker) -> pd.DataFrame | None:
    for attribute_name in ("sustainability", "sustainability_score"):
        candidate = getattr(stock, attribute_name, None)
        if candidate is not None:
            frame = pd.DataFrame(candidate)
            if not frame.empty:
                return frame

    method = getattr(stock, "get_sustainability", None)
    if callable(method):
        try:
            frame = pd.DataFrame(method())
            if not frame.empty:
                return frame
        except Exception as exc:
            logging.warning("Yahoo ESG method failed for %s: %s", stock.ticker, exc)

    return None


def _normalize_sustainability(frame: pd.DataFrame) -> dict[str, float]:
    if frame.shape[1] == 1:
        series = frame.iloc[:, 0]
    elif frame.shape[0] == 1:
        series = frame.iloc[0]
    elif "Value" in frame.columns:
        series = frame["Value"]
    elif "value" in frame.columns:
        series = frame["value"]
    else:
        series = frame.stack()

    normalized = {}
    for key, value in series.items():
        normalized[str(key).replace(" ", "").lower()] = pd.to_numeric(value, errors="coerce")
    return normalized


def _manual_scores_to_dict(row: pd.Series) -> dict[str, float]:
    return {
        column: pd.to_numeric(row.get(column), errors="coerce")
        for column in ESG_COLUMNS
    }


def _build_esg_financial_note(row: pd.Series) -> str:
    score = row.get("Total ESG Score")
    margin = row.get("Net Margin")
    leverage = row.get("Debt-to-Assets")

    if pd.isna(score):
        return "No ESG score available, so only the financial profile can be interpreted."
    if pd.isna(margin) or pd.isna(leverage):
        return "ESG score available, but financial metrics are incomplete."
    if score <= 25 and margin >= 0.15:
        return "Lower ESG risk and strong profitability in the latest actual year."
    if score > 25 and leverage > 0.30:
        return "Higher ESG risk is paired with a more leveraged balance sheet."
    return "Mixed ESG and financial signals. Use this as a descriptive comparison only."


@contextmanager
def _quiet_yfinance_logger():
    logger = logging.getLogger("yfinance")
    previous_level = logger.level
    previous_propagate = logger.propagate
    logger.setLevel(logging.CRITICAL)
    logger.propagate = False
    try:
        yield
    finally:
        logger.setLevel(previous_level)
        logger.propagate = previous_propagate
