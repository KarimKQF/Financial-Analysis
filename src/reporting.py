import pandas as pd

_REPORT_ALREADY_PRINTED = False


def print_project_header() -> None:
    print("=" * 72)
    print(" FINANCIAL DATA SCIENCE - TECH SECTOR ANALYSIS ")
    print(" Apple | Microsoft | NVIDIA | Alphabet ")
    print("=" * 72)


def print_methodology_note(collection_status: pd.DataFrame, esg_df: pd.DataFrame) -> None:
    print("\n[METHODOLOGY NOTE]")
    print("- Financial workflow is fully executed in Python.")
    print("- Historical financial statements cover four annual observations when Yahoo data is available.")
    print("- Latest cross-company snapshots use each firm's latest available fiscal year, so years are not perfectly synchronized.")
    print("- Forecasts use a simple linear trend on annual data and should be treated as baseline projections.")
    print("- Missing statement items remain missing; they are not replaced with artificial zeros.")
    if not collection_status.empty:
        available = (collection_status["Status"] != "missing").sum()
        print(f"- Statement collection status rows available: {available}/{len(collection_status)}")
    if not esg_df.empty:
        live_count = (esg_df["Source"] == "Yahoo Finance Sustainability").sum()
        manual_count = (esg_df["Source"] == "Manual Fallback").sum()
        missing_count = (esg_df["Source"] == "Missing").sum()
        print(f"- ESG sources: Yahoo={live_count}, Manual={manual_count}, Missing={missing_count}")


def print_conclusions(
    historical_df: pd.DataFrame,
    historical_ratios: pd.DataFrame,
    forecast_df: pd.DataFrame,
    forecast_ratios: pd.DataFrame,
    esg_df: pd.DataFrame,
    esg_financial_df: pd.DataFrame,
) -> None:
    global _REPORT_ALREADY_PRINTED
    if _REPORT_ALREADY_PRINTED:
        return
    _REPORT_ALREADY_PRINTED = True

    print("\n" + "=" * 24 + " EXECUTIVE RESULTS " + "=" * 24)

    if historical_df.empty or historical_ratios.empty:
        print("No historical analysis could be completed.")
        return

    latest_actual_rows = _latest_row_per_ticker(historical_ratios, "Actual")
    latest_forecast_rows = _latest_row_per_ticker(forecast_ratios, "Forecast")

    print("\n1. HISTORICAL COVERAGE")
    for ticker, group in historical_df.groupby("Ticker"):
        years = ", ".join(str(int(year)) for year in sorted(group["Year"].dropna().unique()))
        print(f"   - {ticker}: annual observations loaded for {years}")
    print("   - Latest actual comparison remains descriptive because fiscal year-ends differ across firms.")

    _print_best_company(
        latest_actual_rows,
        "Net Margin",
        "2. PROFITABILITY",
        higher_is_better=True,
        is_percentage=True,
    )
    _print_best_company(
        latest_actual_rows,
        "Current Ratio",
        "3. LIQUIDITY",
        higher_is_better=True,
        is_percentage=False,
    )
    _print_best_company(
        latest_actual_rows,
        "Debt-to-Assets",
        "4. LEVERAGE",
        higher_is_better=False,
        is_percentage=False,
    )
    _print_valuation_summary(latest_actual_rows)

    if not latest_forecast_rows.empty:
        _print_forecast_growth_summary(historical_df, forecast_df)

    print("\n7. ESG RISK")
    if esg_df.empty:
        print("   - ESG table is empty.")
    else:
        available_esg = esg_df.dropna(subset=["Total ESG Score"])
        if available_esg.empty:
            print("   - ESG scores remain missing. Fill the manual fallback CSV if Yahoo ESG is unavailable.")
        else:
            best_esg = available_esg.loc[available_esg["Total ESG Score"].idxmin()]
            print(
                f"   - Lowest ESG risk score: {best_esg['Ticker']} "
                f"({best_esg['Total ESG Score']:.2f}, source: {best_esg['Source']})"
            )

    if not esg_financial_df.empty:
        print("\n8. ESG VS FINANCIAL CONDITION")
        for _, row in esg_financial_df.sort_values("Ticker").iterrows():
            print(f"   - {row['Ticker']}: {row['ESG-Financial Note']}")

    print("\n9. LIMITATIONS")
    print("   - Yahoo Finance can return incomplete or temporarily unavailable data.")
    print("   - Forecasts are descriptive baseline projections built from only four annual observations.")
    print("   - ESG comparison is descriptive only and does not imply causality.")
    print("\nOutputs saved to outputs/tables/, outputs/figures/, and outputs/logs/execution.log")
    print("=" * 72)


def _latest_row_per_ticker(frame: pd.DataFrame, type_value: str) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame()
    filtered = frame[frame["Type"] == type_value].copy()
    if filtered.empty:
        return filtered
    return filtered.sort_values(["Ticker", "Year"]).groupby("Ticker", as_index=False).tail(1)


def _print_best_company(
    frame: pd.DataFrame,
    column: str,
    title: str,
    higher_is_better: bool,
    is_percentage: bool,
    raw_value: bool = False,
) -> None:
    print(f"\n{title}")
    usable = frame.dropna(subset=[column])
    if usable.empty:
        print(f"   - No usable values were available for {column}.")
        return

    target_row = usable.loc[usable[column].idxmax()] if higher_is_better else usable.loc[usable[column].idxmin()]
    value = target_row[column]
    if raw_value:
        display_value = f"{value / 1e9:.2f} bn USD"
    elif is_percentage:
        display_value = f"{value:.2%}"
    else:
        display_value = f"{value:.2f}"
    print(f"   - Best latest value for {column}: {target_row['Ticker']} ({display_value})")


def _print_valuation_summary(frame: pd.DataFrame) -> None:
    print("\n5. VALUATION")
    usable_pe = frame.dropna(subset=["P/E"])
    usable_pb = frame.dropna(subset=["Price-to-Book"])
    usable_ps = frame.dropna(subset=["Price-to-Sales"])

    if usable_pe.empty and usable_pb.empty and usable_ps.empty:
        print("   - No usable valuation values were available.")
        return

    if not usable_ps.empty:
        richest_ps = usable_ps.loc[usable_ps["Price-to-Sales"].idxmax()]
        print(f"   - Richest latest Price-to-Sales: {richest_ps['Ticker']} ({richest_ps['Price-to-Sales']:.2f})")
    if not usable_pe.empty:
        cheapest_pe = usable_pe.loc[usable_pe["P/E"].idxmin()]
        print(f"   - Cheapest latest P/E: {cheapest_pe['Ticker']} ({cheapest_pe['P/E']:.2f})")
    if not usable_pb.empty:
        cheapest_pb = usable_pb.loc[usable_pb["Price-to-Book"].idxmin()]
        print(f"   - Cheapest latest Price-to-Book: {cheapest_pb['Ticker']} ({cheapest_pb['Price-to-Book']:.2f})")


def _print_forecast_growth_summary(historical_df: pd.DataFrame, forecast_df: pd.DataFrame) -> None:
    print("\n6. FORECAST SNAPSHOT")
    if historical_df.empty or forecast_df.empty:
        print("   - No usable forecast values were available.")
        return

    actual_latest = (
        historical_df[historical_df["Type"] == "Actual"]
        .dropna(subset=["Revenue"])
        .sort_values(["Ticker", "Year"])
        .groupby("Ticker", as_index=False)
        .tail(1)[["Ticker", "Revenue"]]
        .rename(columns={"Revenue": "Latest Actual Revenue"})
    )
    forecast_latest = (
        forecast_df[forecast_df["Type"] == "Forecast"]
        .dropna(subset=["Revenue"])
        .sort_values(["Ticker", "Year"])
        .groupby("Ticker", as_index=False)
        .tail(1)[["Ticker", "Revenue"]]
        .rename(columns={"Revenue": "Final Forecast Revenue"})
    )

    growth_df = actual_latest.merge(forecast_latest, how="inner", on="Ticker")
    if growth_df.empty:
        print("   - No usable forecast values were available.")
        return

    growth_df["Revenue Growth"] = (
        growth_df["Final Forecast Revenue"] - growth_df["Latest Actual Revenue"]
    ) / growth_df["Latest Actual Revenue"]
    growth_df = growth_df.dropna(subset=["Revenue Growth"])
    if growth_df.empty:
        print("   - No usable forecast values were available.")
        return

    best_growth = growth_df.loc[growth_df["Revenue Growth"].idxmax()]
    print(
        f"   - Highest baseline revenue growth to the final forecast horizon: "
        f"{best_growth['Ticker']} ({best_growth['Revenue Growth']:.1%})"
    )
