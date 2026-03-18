import logging

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, PercentFormatter
import pandas as pd
import seaborn as sns

from config import FIGURE_SIZE, FIGURES_DIR, RATIO_METADATA, TICKER_COLORS, TICKERS

THEME = {
    "navy": "#12223D",
    "gold": "#C49954",
    "text": "#24303F",
    "muted": "#63707A",
    "panel": "#F5F8FC",
    "border": "#D7E0EA",
    "white": "#FFFFFF",
    "grid": "#D9E2EC",
}

ESG_COMPONENT_COLORS = {
    "Environmental Score": "#2A9D8F",
    "Social Score": "#D39B2B",
    "Governance Score": "#C44E52",
}


def setup_viz() -> None:
    """Apply a polished, presentation-friendly chart theme."""
    plt.style.use("default")
    sns.set_theme(style="whitegrid", context="talk")
    plt.rcParams.update(
        {
            "figure.facecolor": THEME["white"],
            "axes.facecolor": THEME["panel"],
            "axes.edgecolor": THEME["border"],
            "axes.labelcolor": THEME["text"],
            "axes.titlecolor": THEME["navy"],
            "axes.titlesize": 17,
            "axes.titleweight": "bold",
            "xtick.color": THEME["muted"],
            "ytick.color": THEME["muted"],
            "grid.color": THEME["grid"],
            "grid.alpha": 0.85,
            "grid.linewidth": 0.9,
            "legend.frameon": False,
            "font.family": "DejaVu Sans",
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.12,
        }
    )


def plot_ratio_trends(historical_ratios: pd.DataFrame, forecast_ratios: pd.DataFrame) -> None:
    """Create one polished time-series chart per ratio."""
    combined = pd.concat([historical_ratios, forecast_ratios], ignore_index=True, sort=False)
    if combined.empty:
        logging.warning("No ratio data available for plotting")
        return

    for ratio_meta in RATIO_METADATA:
        ratio_name = ratio_meta["name"]
        if ratio_name not in combined.columns:
            continue
        if combined[ratio_name].dropna().empty:
            logging.info("Skipping %s figure because all values are missing", ratio_name)
            continue

        fig, ax = _new_figure()
        _shade_forecast_window(ax, combined)
        _plot_actual_vs_forecast(ax, combined, ratio_name)
        _style_time_series_axis(
            ax,
            title=ratio_name,
            subtitle="Solid lines show actual observations. Dashed extensions show the 2-year baseline forecast.",
            kind=ratio_meta["kind"],
            ylabel="Percent" if ratio_meta["kind"] == "percentage" else "Ratio multiple",
        )
        _add_company_legend(ax)
        _save_figure(fig, ratio_name.lower().replace("/", "_").replace(" ", "_") + ".png")


def plot_revenue_trends(historical_df: pd.DataFrame, forecast_df: pd.DataFrame) -> None:
    """Plot annual revenue with the same presentation-ready styling."""
    combined = pd.concat([historical_df, forecast_df], ignore_index=True, sort=False)
    if "Revenue" not in combined.columns or combined["Revenue"].dropna().empty:
        return

    fig, ax = _new_figure()
    _shade_forecast_window(ax, combined)
    _plot_actual_vs_forecast(ax, combined, "Revenue", scale=1e9)
    _style_time_series_axis(
        ax,
        title="Revenue Trajectory",
        subtitle="Solid lines show actual annual revenue. Dashed lines show the baseline 2-year extension.",
        kind="multiple",
        ylabel="USD billions",
    )
    _add_company_legend(ax)
    _save_figure(fig, "revenue_actual_vs_forecast.png")


def plot_esg_comparison(esg_df: pd.DataFrame) -> None:
    """Create polished ESG comparison charts aligned with the deck style."""
    if esg_df.empty:
        return

    available_total = esg_df.dropna(subset=["Total ESG Score"]).copy()
    if not available_total.empty:
        available_total = available_total.sort_values("Total ESG Score", ascending=True)
        fig, ax = _new_figure(figsize=(10.2, 5.9))
        bars = ax.barh(
            available_total["Ticker"],
            available_total["Total ESG Score"],
            color=[TICKER_COLORS[ticker] for ticker in available_total["Ticker"]],
            edgecolor="none",
            height=0.62,
            zorder=3,
        )
        ax.invert_yaxis()
        for bar, value in zip(bars, available_total["Total ESG Score"]):
            ax.text(
                bar.get_width() + 0.25,
                bar.get_y() + (bar.get_height() / 2),
                f"{value:.1f}",
                va="center",
                ha="left",
                fontsize=11,
                color=THEME["text"],
            )
        _style_static_axis(
            ax,
            title="Total ESG Risk Score",
            subtitle="Lower scores indicate lower ESG risk in this comparison.",
            xlabel="Risk score",
            ylabel="",
            x_grid=True,
            y_grid=False,
        )
        _save_figure(fig, "esg_total_score_comparison.png")

    component_columns = [
        column
        for column in ["Environmental Score", "Social Score", "Governance Score"]
        if column in esg_df.columns and esg_df[column].notna().any()
    ]
    if component_columns:
        melted = esg_df.melt(
            id_vars="Ticker",
            value_vars=component_columns,
            var_name="ESG Component",
            value_name="Score",
        ).dropna(subset=["Score"])
        if not melted.empty:
            fig, ax = _new_figure(figsize=(10.6, 6.2))
            sns.barplot(
                data=melted,
                x="Ticker",
                y="Score",
                hue="ESG Component",
                palette=ESG_COMPONENT_COLORS,
                saturation=0.95,
                errorbar=None,
                ax=ax,
            )
            _style_static_axis(
                ax,
                title="ESG Component Scores",
                subtitle="Component scores are shown separately to compare environmental, social, and governance exposure.",
                xlabel="Company",
                ylabel="Risk score",
                x_grid=False,
                y_grid=True,
            )
            legend = ax.legend(loc="upper right", title="")
            for text in legend.get_texts():
                text.set_color(THEME["text"])
            _save_figure(fig, "esg_component_score_comparison.png")


def plot_esg_vs_financial(esg_financial_df: pd.DataFrame) -> None:
    """Create a cleaner ESG-vs-profitability scatter chart."""
    if esg_financial_df.empty:
        return

    plot_df = esg_financial_df.dropna(subset=["Total ESG Score", "Net Margin"]).copy()
    if plot_df.empty:
        return

    fig, ax = _new_figure(figsize=(9.4, 6.2))
    for ticker in TICKERS:
        row = plot_df[plot_df["Ticker"] == ticker]
        if row.empty:
            continue
        x_value = row["Total ESG Score"].iloc[0]
        y_value = row["Net Margin"].iloc[0]
        ax.scatter(
            x_value,
            y_value,
            color=TICKER_COLORS[ticker],
            s=180,
            edgecolor=THEME["white"],
            linewidth=1.8,
            zorder=4,
        )
        ax.annotate(
            ticker,
            (x_value, y_value),
            xytext=(8, 8),
            textcoords="offset points",
            fontsize=11,
            color=THEME["text"],
            bbox={
                "boxstyle": "round,pad=0.25",
                "facecolor": THEME["white"],
                "edgecolor": THEME["border"],
            },
        )

    _style_static_axis(
        ax,
        title="ESG Risk vs Net Margin",
        subtitle="Descriptive comparison only. Lower ESG scores indicate lower risk, while higher net margin indicates stronger profitability.",
        xlabel="Total ESG risk score",
        ylabel="Net margin",
        x_grid=True,
        y_grid=True,
    )
    ax.yaxis.set_major_formatter(PercentFormatter(1.0))
    _save_figure(fig, "esg_vs_net_margin.png")


def _new_figure(figsize=None):
    fig, ax = plt.subplots(figsize=figsize or FIGURE_SIZE)
    fig.patch.set_facecolor(THEME["white"])
    ax.set_facecolor(THEME["panel"])
    fig.subplots_adjust(top=0.84, bottom=0.13, left=0.10, right=0.98)
    return fig, ax


def _plot_actual_vs_forecast(ax, combined: pd.DataFrame, value_column: str, scale: float = 1.0) -> None:
    for ticker in TICKERS:
        ticker_df = combined[combined["Ticker"] == ticker].sort_values("Year")
        if ticker_df.empty:
            continue

        actual_df = ticker_df[ticker_df["Type"] == "Actual"].dropna(subset=[value_column])
        forecast_df = ticker_df[ticker_df["Type"] == "Forecast"].dropna(subset=[value_column])
        color = TICKER_COLORS[ticker]

        if not actual_df.empty:
            ax.plot(
                actual_df["Year"],
                actual_df[value_column] / scale,
                color=color,
                linewidth=2.6,
                marker="o",
                markersize=6,
                markeredgecolor=THEME["white"],
                markeredgewidth=1.2,
                zorder=4,
            )

        if not forecast_df.empty:
            if not actual_df.empty:
                last_actual = actual_df.iloc[-1]
                first_forecast = forecast_df.iloc[0]
                ax.plot(
                    [last_actual["Year"], first_forecast["Year"]],
                    [last_actual[value_column] / scale, first_forecast[value_column] / scale],
                    color=color,
                    linewidth=2.0,
                    linestyle=(0, (5, 3)),
                    alpha=0.8,
                    zorder=3,
                )
            ax.plot(
                forecast_df["Year"],
                forecast_df[value_column] / scale,
                color=color,
                linewidth=2.2,
                linestyle=(0, (5, 3)),
                marker="D",
                markersize=5,
                markeredgecolor=THEME["white"],
                markeredgewidth=1.1,
                zorder=4,
            )


def _style_time_series_axis(ax, title: str, subtitle: str, kind: str, ylabel: str) -> None:
    ax.set_title(title, loc="left", pad=24)
    ax.text(
        0.0,
        1.005,
        subtitle,
        transform=ax.transAxes,
        fontsize=10.5,
        color=THEME["muted"],
        ha="left",
        va="bottom",
    )
    ax.set_xlabel("Year", fontsize=11, color=THEME["muted"], labelpad=10)
    ax.set_ylabel(ylabel, fontsize=11, color=THEME["muted"], labelpad=10)
    ax.grid(axis="y", color=THEME["grid"], linewidth=0.9)
    ax.grid(axis="x", visible=False)
    ax.set_axisbelow(True)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))

    if kind == "percentage":
        ax.yaxis.set_major_formatter(PercentFormatter(1.0))

    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(THEME["border"])
        ax.spines[spine].set_linewidth(1.0)


def _style_static_axis(
    ax,
    title: str,
    subtitle: str,
    xlabel: str,
    ylabel: str,
    x_grid: bool,
    y_grid: bool,
) -> None:
    ax.set_title(title, loc="left", pad=24)
    ax.text(
        0.0,
        1.005,
        subtitle,
        transform=ax.transAxes,
        fontsize=10.5,
        color=THEME["muted"],
        ha="left",
        va="bottom",
    )
    ax.set_xlabel(xlabel, fontsize=11, color=THEME["muted"], labelpad=10)
    ax.set_ylabel(ylabel, fontsize=11, color=THEME["muted"], labelpad=10)
    if x_grid:
        ax.grid(axis="x", color=THEME["grid"], linewidth=0.9)
    else:
        ax.grid(axis="x", visible=False)

    if y_grid:
        ax.grid(axis="y", color=THEME["grid"], linewidth=0.9)
    else:
        ax.grid(axis="y", visible=False)
    ax.set_axisbelow(True)

    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(THEME["border"])
        ax.spines[spine].set_linewidth(1.0)


def _shade_forecast_window(ax, combined: pd.DataFrame) -> None:
    forecast_years = combined.loc[combined["Type"] == "Forecast", "Year"].dropna()
    all_years = combined["Year"].dropna()
    if forecast_years.empty or all_years.empty:
        return

    forecast_start = forecast_years.min()
    forecast_end = all_years.max()
    ax.axvspan(forecast_start - 0.5, forecast_end + 0.5, color=THEME["gold"], alpha=0.08, zorder=0)
    ax.text(
        0.99,
        1.045,
        "Forecast window",
        transform=ax.transAxes,
        fontsize=10,
        color=THEME["gold"],
        ha="right",
        va="bottom",
        fontweight="bold",
    )


def _add_company_legend(ax) -> None:
    handles = [
        Line2D(
            [0],
            [0],
            color=TICKER_COLORS[ticker],
            linewidth=2.8,
            marker="o",
            markersize=6,
            label=ticker,
        )
        for ticker in TICKERS
    ]
    legend = ax.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.14),
        ncol=4,
        fontsize=10,
        handlelength=2.4,
        columnspacing=1.5,
    )
    for text in legend.get_texts():
        text.set_color(THEME["text"])


def _save_figure(fig, filename: str) -> None:
    fig.savefig(FIGURES_DIR / filename, dpi=300, facecolor=fig.get_facecolor())
    plt.close(fig)
