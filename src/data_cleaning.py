import logging
import re
from functools import reduce

import numpy as np
import pandas as pd

from config import PROCESSED_DATA_DIR, RAW_DATA_DIR, TICKERS
from src.utils import first_valid, write_dataframe

INCOME_FIELD_MAP = {
    "Revenue": ["Total Revenue", "TotalRevenue"],
    "COGS": ["Cost Of Revenue", "CostOfRevenue", "ReconciledCostOfRevenue"],
    "Gross Profit": ["Gross Profit", "GrossProfit"],
    "Operating Income": [
        "Operating Income",
        "OperatingIncome",
        "Total Operating Income As Reported",
        "TotalOperatingIncomeAsReported",
    ],
    "Net Income": [
        "Net Income",
        "NetIncome",
        "Net Income Common Stockholders",
        "NetIncomeCommonStockholders",
        "Net Income From Continuing Operation Net Minority Interest",
        "NetIncomeFromContinuingOperationNetMinorityInterest",
        "Net Income From Continuing And Discontinued Operation",
        "NetIncomeFromContinuingAndDiscontinuedOperation",
    ],
    "EBITDA": ["EBITDA", "Normalized EBITDA", "NormalizedEBITDA"],
    "Share Count": [
        "Diluted Average Shares",
        "DilutedAverageShares",
        "Basic Average Shares",
        "BasicAverageShares",
    ],
}

BALANCE_FIELD_MAP = {
    "Total Assets": ["Total Assets", "TotalAssets"],
    "Total Liabilities": [
        "Total Liabilities Net Minority Interest",
        "TotalLiabilitiesNetMinorityInterest",
        "Total Liab",
        "TotalLiab",
    ],
    "Current Assets": ["Current Assets", "CurrentAssets"],
    "Current Liabilities": ["Current Liabilities", "CurrentLiabilities"],
    "Cash": [
        "Cash And Cash Equivalents",
        "CashAndCashEquivalents",
        "Cash Cash Equivalents And Short Term Investments",
        "CashCashEquivalentsAndShortTermInvestments",
        "Cash And Short Term Investments",
        "CashAndShortTermInvestments",
    ],
    "Equity": [
        "Stockholders Equity",
        "Stockholders’ Equity",
        "Stockholders' Equity",
        "StockholdersEquity",
        "Common Stock Equity",
        "CommonStockEquity",
        "Total Equity Gross Minority Interest",
        "TotalEquityGrossMinorityInterest",
    ],
    "Total Debt": ["Total Debt", "TotalDebt"],
    "Long Term Debt": [
        "Long Term Debt And Capital Lease Obligation",
        "LongTermDebtAndCapitalLeaseObligation",
        "Long Term Debt",
        "LongTermDebt",
    ],
    "Current Debt": [
        "Current Debt And Capital Lease Obligation",
        "CurrentDebtAndCapitalLeaseObligation",
        "Current Debt",
        "CurrentDebt",
    ],
    "Share Count": [
        "Ordinary Shares Number",
        "OrdinarySharesNumber",
        "Share Issued",
        "ShareIssued",
    ],
}

CASHFLOW_FIELD_MAP = {
    "OCF": [
        "Operating Cash Flow",
        "OperatingCashFlow",
        "Total Cash From Operating Activities Continuing Operations",
        "TotalCashFromOperatingActivitiesContinuingOperations",
    ],
    "CapEx": [
        "Capital Expenditure",
        "CapitalExpenditure",
        "Capital Expenditures",
        "CapitalExpenditures",
    ],
    "FCF": ["Free Cash Flow", "FreeCashFlow"],
}


def clean_statements() -> pd.DataFrame:
    """Load raw annual statements, standardize labels, and save a clean long table."""
    all_tickers = []

    for ticker in TICKERS:
        income = _load_statement(ticker, "income")
        balance = _load_statement(ticker, "balance")
        cashflow = _load_statement(ticker, "cashflow")

        frames = []
        if income is not None:
            frames.append(_extract_statement_metrics(income, INCOME_FIELD_MAP, ticker, "income"))
        if balance is not None:
            frames.append(_extract_statement_metrics(balance, BALANCE_FIELD_MAP, ticker, "balance"))
        if cashflow is not None:
            frames.append(_extract_statement_metrics(cashflow, CASHFLOW_FIELD_MAP, ticker, "cashflow"))

        if not frames:
            logging.warning("No raw statements available for %s", ticker)
            continue

        merged = reduce(
            lambda left, right: left.merge(right, how="outer", on=["Ticker", "Year"]),
            frames,
        )
        merged["Statement Date"] = merged.apply(
            lambda row: first_valid(
                row.get("income_statement_date"),
                row.get("balance_statement_date"),
                row.get("cashflow_statement_date"),
            ),
            axis=1,
        )
        merged = _finalize_cleaned_frame(merged)
        all_tickers.append(merged)
        logging.info("Standardized financial statements for %s", ticker)

    if not all_tickers:
        return pd.DataFrame()

    final_df = pd.concat(all_tickers, ignore_index=True, sort=False)
    final_df = final_df.sort_values(["Ticker", "Year"]).reset_index(drop=True)
    write_dataframe(final_df, PROCESSED_DATA_DIR / "cleaned_financials.csv")
    return final_df


def _load_statement(ticker: str, statement_name: str) -> pd.DataFrame | None:
    path = RAW_DATA_DIR / f"{ticker}_{statement_name}.csv"
    if not path.exists():
        return None

    try:
        frame = pd.read_csv(path, index_col=0)
    except Exception as exc:
        logging.error("Unable to load %s for %s: %s", statement_name, ticker, exc)
        return None

    if frame.empty:
        logging.warning("Empty raw file detected: %s", path)
        return None

    frame.index = frame.index.astype(str).str.strip()
    frame.columns = pd.to_datetime(frame.columns, errors="coerce")
    frame = frame.loc[:, ~frame.columns.isna()]
    if frame.empty:
        logging.warning("No valid annual date columns found in %s", path)
        return None

    return frame


def _extract_statement_metrics(
    frame: pd.DataFrame,
    mapping: dict[str, list[str]],
    ticker: str,
    statement_name: str,
) -> pd.DataFrame:
    standardized = {}

    for target_name, candidates in mapping.items():
        standardized[target_name] = _extract_series(frame, candidates)

    statement_df = pd.DataFrame(standardized)
    statement_df.index = pd.to_datetime(statement_df.index, errors="coerce")
    statement_df = statement_df.loc[~statement_df.index.isna()].copy()
    statement_df["Ticker"] = ticker
    statement_df["Year"] = statement_df.index.year.astype(int)
    statement_df[f"{statement_name}_statement_date"] = statement_df.index
    statement_df = statement_df.reset_index(drop=True)
    statement_df = statement_df.groupby(["Ticker", "Year"], as_index=False).agg(_first_valid_group_value)
    return statement_df


def _extract_series(frame: pd.DataFrame, candidates: list[str]) -> pd.Series:
    index_lookup = {_normalize_label(index_label): index_label for index_label in frame.index}

    for candidate in candidates:
        matching_index = index_lookup.get(_normalize_label(candidate))
        if matching_index is None:
            continue

        values = frame.loc[matching_index]
        if isinstance(values, pd.DataFrame):
            values = values.iloc[0]
        return pd.to_numeric(values, errors="coerce")

    return pd.Series(np.nan, index=frame.columns, dtype="float64")


def _normalize_label(value: str) -> str:
    normalized = re.sub(r"[^a-zA-Z0-9]+", "", str(value)).lower()
    return normalized


def _first_valid_group_value(series: pd.Series):
    valid = series.dropna()
    if valid.empty:
        return np.nan
    return valid.iloc[0]


def _finalize_cleaned_frame(frame: pd.DataFrame) -> pd.DataFrame:
    required_columns = [
        "Revenue",
        "COGS",
        "Long Term Debt",
        "Current Debt",
        "OCF",
        "CapEx",
    ]
    for column in required_columns:
        if column not in frame:
            frame[column] = np.nan

    if "Gross Profit" not in frame:
        frame["Gross Profit"] = np.nan
    gross_profit_missing = frame["Gross Profit"].isna() & frame["Revenue"].notna() & frame["COGS"].notna()
    frame.loc[gross_profit_missing, "Gross Profit"] = (
        frame.loc[gross_profit_missing, "Revenue"] - frame.loc[gross_profit_missing, "COGS"]
    )

    if "Total Debt" not in frame:
        frame["Total Debt"] = np.nan
    debt_missing = frame["Total Debt"].isna() & (
        frame["Long Term Debt"].notna() | frame["Current Debt"].notna()
    )
    frame.loc[debt_missing, "Total Debt"] = (
        frame.loc[debt_missing, "Long Term Debt"].fillna(0)
        + frame.loc[debt_missing, "Current Debt"].fillna(0)
    )

    if "FCF" not in frame:
        frame["FCF"] = np.nan
    fcf_missing = frame["FCF"].isna() & frame["OCF"].notna() & frame["CapEx"].notna()
    frame.loc[fcf_missing, "FCF"] = (
        frame.loc[fcf_missing, "OCF"] - frame.loc[fcf_missing, "CapEx"].abs()
    )

    share_columns = [column for column in frame.columns if column.startswith("Share Count")]
    if share_columns:
        frame["Share Count"] = frame[share_columns].bfill(axis=1).iloc[:, 0]
        frame = frame.drop(columns=[column for column in share_columns if column != "Share Count"])

    date_columns = [column for column in frame.columns if column.endswith("_statement_date")]
    frame["Statement Date"] = pd.to_datetime(frame["Statement Date"], errors="coerce")
    frame["Statement Date"] = frame["Statement Date"].dt.strftime("%Y-%m-%d")
    frame["Type"] = "Actual"
    frame["Forecast Method"] = pd.NA
    frame["Market Data Source"] = pd.NA

    frame = frame.drop(columns=date_columns, errors="ignore")
    preferred_order = [
        "Ticker",
        "Year",
        "Statement Date",
        "Type",
        "Revenue",
        "COGS",
        "Gross Profit",
        "Operating Income",
        "Net Income",
        "EBITDA",
        "Total Assets",
        "Total Liabilities",
        "Current Assets",
        "Current Liabilities",
        "Cash",
        "Equity",
        "OCF",
        "CapEx",
        "FCF",
        "Total Debt",
        "Share Count",
        "Market Data Source",
        "Forecast Method",
    ]
    ordered_columns = [column for column in preferred_order if column in frame.columns]
    trailing_columns = [column for column in frame.columns if column not in ordered_columns]
    return frame[ordered_columns + trailing_columns]
