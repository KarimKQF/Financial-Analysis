import logging

import pandas as pd

from config import (
    FIGURES_DIR,
    LOGS_DIR,
    MANUAL_DATA_DIR,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
    SLIDES_DIR,
    TABLES_DIR,
)
from src.data_cleaning import clean_statements
from src.data_collection import download_financials, get_market_data
from src.esg_analysis import analyze_esg_vs_financial, collect_esg_data, create_esg_template
from src.forecasting import forecast_financials
from src.ratio_analysis import compute_ratios
from src.reporting import print_conclusions, print_methodology_note, print_project_header
from src.utils import ensure_dirs, setup_logging, write_dataframe
from src.visualization import (
    plot_esg_comparison,
    plot_esg_vs_financial,
    plot_ratio_trends,
    plot_revenue_trends,
    setup_viz,
)


def run_pipeline() -> None:
    """Execute the full academic workflow with one command."""
    ensure_dirs(
        [
            RAW_DATA_DIR,
            PROCESSED_DATA_DIR,
            MANUAL_DATA_DIR,
            FIGURES_DIR,
            TABLES_DIR,
            LOGS_DIR,
            SLIDES_DIR,
        ]
    )
    setup_logging()
    setup_viz()
    print_project_header()

    logging.info("Step 1 - Downloading or reusing annual financial statements")
    collection_status = download_financials()
    write_dataframe(collection_status, TABLES_DIR / "financial_data_collection_status.csv")

    logging.info("Step 2 - Cleaning and standardizing historical financial statements")
    historical_df = clean_statements()
    if historical_df.empty:
        raise RuntimeError(
            "No historical financial statements were available. "
            "Check Yahoo Finance access or provide cached CSVs in data/raw/."
        )
    write_dataframe(historical_df, TABLES_DIR / "cleaned_financials.csv")

    logging.info("Step 3 - Building market inputs for valuation ratios")
    market_df = get_market_data(historical_df)
    historical_df = historical_df.drop(columns=["Market Data Source"], errors="ignore")
    historical_df = historical_df.merge(
        market_df,
        how="left",
        on=["Ticker", "Year", "Type"],
        suffixes=("", "_market"),
    )
    if "Share Count_market" in historical_df.columns:
        historical_df["Share Count"] = historical_df["Share Count"].combine_first(historical_df["Share Count_market"])
        historical_df = historical_df.drop(columns=["Share Count_market"])
    if "Market Data Source_market" in historical_df.columns:
        historical_df["Market Data Source"] = historical_df["Market Data Source_market"]
        historical_df = historical_df.drop(columns=["Market Data Source_market"])
    write_dataframe(historical_df, TABLES_DIR / "historical_financials_enriched.csv")

    logging.info("Step 4 - Computing historical ratios")
    historical_ratios = compute_ratios(
        historical_df,
        output_path=TABLES_DIR / "historical_ratios.csv",
    )

    logging.info("Step 5 - Forecasting the next two annual periods")
    forecast_df = forecast_financials(historical_df)
    write_dataframe(forecast_df, TABLES_DIR / "forecasted_financials.csv")

    logging.info("Step 6 - Computing forecasted ratios from forecasted inputs only")
    forecast_ratios = compute_ratios(
        forecast_df,
        output_path=TABLES_DIR / "forecasted_ratios.csv",
    )
    all_ratios = pd.concat([historical_ratios, forecast_ratios], ignore_index=True, sort=False)
    write_dataframe(all_ratios, TABLES_DIR / "all_ratios_actual_and_forecast.csv")

    logging.info("Step 7 - Collecting ESG data and building an ESG-financial summary")
    create_esg_template()
    esg_df = collect_esg_data()
    esg_financial_df = analyze_esg_vs_financial(esg_df, historical_ratios)

    logging.info("Step 8 - Generating figures")
    plot_ratio_trends(historical_ratios, forecast_ratios)
    plot_revenue_trends(historical_df, forecast_df)
    plot_esg_comparison(esg_df)
    plot_esg_vs_financial(esg_financial_df)

    logging.info("Step 9 - Printing academic conclusions")
    print_methodology_note(collection_status, esg_df)
    print_conclusions(historical_df, historical_ratios, forecast_df, forecast_ratios, esg_df, esg_financial_df)

    logging.info("Pipeline completed successfully")


if __name__ == "__main__":
    try:
        run_pipeline()
    except Exception as exc:  # pragma: no cover - runtime guard for the professor
        logging.exception("Pipeline crashed")
        print(f"\n[CRITICAL ERROR] {exc}")
        print(
            "The pipeline stopped before completion. "
            "Check outputs/logs/execution.log and the README troubleshooting section."
        )
