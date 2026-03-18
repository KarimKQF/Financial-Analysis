from pathlib import Path

# Project metadata
PROJECT_NAME = "Financial Data Science - Tech Sector Analysis"
AUTHOR = "Karim"
VERSION = "2.0.0"

# Target companies
TICKERS = ["AAPL", "MSFT", "NVDA", "GOOGL"]
TICKER_NAMES = {
    "AAPL": "Apple Inc.",
    "MSFT": "Microsoft Corporation",
    "NVDA": "NVIDIA Corporation",
    "GOOGL": "Alphabet Inc.",
}

# Analysis window
HISTORICAL_YEARS = 4
FORECAST_YEARS = 2
FORECAST_METHOD = "Linear trend on annual data"

# Paths
BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
MANUAL_DATA_DIR = DATA_DIR / "manual"
OUTPUT_DIR = BASE_DIR / "outputs"
FIGURES_DIR = OUTPUT_DIR / "figures"
TABLES_DIR = OUTPUT_DIR / "tables"
LOGS_DIR = OUTPUT_DIR / "logs"
SLIDES_DIR = BASE_DIR / "slides"

# Fallback files
ESG_MANUAL_FILE = MANUAL_DATA_DIR / "esg_scores_manual.csv"
SUBMISSION_CHECKLIST_FILE = BASE_DIR / "SUBMISSION_CHECKLIST.md"

# Plotting
PLOT_STYLE = "seaborn-v0_8-whitegrid"
FIGURE_SIZE = (12, 7)
TICKER_COLORS = {
    "AAPL": "#1f77b4",
    "MSFT": "#ff7f0e",
    "NVDA": "#2ca02c",
    "GOOGL": "#d62728",
}

# Fundamental fields used across the pipeline
STANDARD_COLUMNS = [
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
    "Year End Price",
    "Market Cap",
    "Market Data Source",
    "Forecast Method",
]

FORECAST_METRICS = [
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
    "Total Debt",
    "Share Count",
    "Year End Price",
    "Market Cap",
]

NON_NEGATIVE_FORECAST_METRICS = {
    "Revenue",
    "COGS",
    "Gross Profit",
    "EBITDA",
    "Total Assets",
    "Total Liabilities",
    "Current Assets",
    "Current Liabilities",
    "Cash",
    "OCF",
    "Total Debt",
    "Share Count",
    "Year End Price",
    "Market Cap",
}

RATIO_METADATA = [
    {
        "name": "Gross Margin",
        "numerator": "Gross Profit",
        "denominator": "Revenue",
        "kind": "percentage",
    },
    {
        "name": "Operating Margin",
        "numerator": "Operating Income",
        "denominator": "Revenue",
        "kind": "percentage",
    },
    {
        "name": "Net Margin",
        "numerator": "Net Income",
        "denominator": "Revenue",
        "kind": "percentage",
    },
    {
        "name": "ROA",
        "numerator": "Net Income",
        "denominator": "Total Assets",
        "kind": "percentage",
    },
    {
        "name": "ROE",
        "numerator": "Net Income",
        "denominator": "Equity",
        "kind": "percentage",
    },
    {
        "name": "Current Ratio",
        "numerator": "Current Assets",
        "denominator": "Current Liabilities",
        "kind": "multiple",
    },
    {
        "name": "Cash Ratio",
        "numerator": "Cash",
        "denominator": "Current Liabilities",
        "kind": "multiple",
    },
    {
        "name": "Debt-to-Assets",
        "numerator": "Total Debt",
        "denominator": "Total Assets",
        "kind": "multiple",
    },
    {
        "name": "Debt-to-Equity",
        "numerator": "Total Debt",
        "denominator": "Equity",
        "kind": "multiple",
    },
    {
        "name": "Operating Cash Flow Ratio",
        "numerator": "OCF",
        "denominator": "Current Liabilities",
        "kind": "multiple",
    },
    {
        "name": "Free Cash Flow Margin",
        "numerator": "FCF",
        "denominator": "Revenue",
        "kind": "percentage",
    },
    {
        "name": "Price-to-Sales",
        "numerator": "Market Cap",
        "denominator": "Revenue",
        "kind": "multiple_positive",
    },
    {
        "name": "Price-to-Book",
        "numerator": "Market Cap",
        "denominator": "Equity",
        "kind": "multiple_positive",
    },
    {
        "name": "P/E",
        "numerator": "Market Cap",
        "denominator": "Net Income",
        "kind": "multiple_positive",
    },
]
