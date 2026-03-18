# Financial Data Science Project
## Technology Sector Comparative Analysis

## Purpose of the submission

This folder is the clean project version prepared for academic review.

The project compares four listed technology companies:

- Apple (`AAPL`)
- Microsoft (`MSFT`)
- NVIDIA (`NVDA`)
- Alphabet (`GOOGL`)

The workflow:

1. collects or reuses annual financial statement data,
2. standardizes the statements,
3. computes historical financial ratios,
4. builds a 2-year baseline forecast,
5. computes forecasted ratios,
6. adds an ESG comparison,
7. exports final tables, figures, logs, and presentation material.

All slides, outputs, and conclusions are consistent with the current codebase.

## What to do first

If you only want to review the results, you can open:

- `slides/Financial_Tech_Project_Final_Presentation.pptx`
- `outputs/tables/`
- `outputs/figures/`

If you want to verify reproducibility, run:

```bash
pip install -r requirements.txt
python main.py
```

Please run these commands from the project root, that is, from this folder.

## Expected behavior when running the code

Running `python main.py` should:

- regenerate CSV tables in `outputs/tables/`,
- regenerate PNG figures in `outputs/figures/`,
- regenerate the execution log in `outputs/logs/execution.log`,
- print the final academic conclusions in the terminal.

At the end of the run, the log file should end with:

```text
Pipeline completed successfully
```

## Why the project remains runnable

The project was prepared so that it remains understandable and reproducible even if some live Yahoo Finance endpoints are temporarily unavailable.

Included in the submission:

- cached raw annual statement files in `data/raw/`,
- cached market data in `data/raw/market_data.csv`,
- documented manual ESG fallback values in `data/manual/esg_scores_manual.csv`.

This means that the code can still regenerate the outputs even when:

- Yahoo Finance live price requests are unavailable,
- Yahoo Sustainability is unavailable,
- some external fields are only partially accessible.

In that situation, the project reuses the included cache and keeps a transparent note in the log.

## Project structure

```text
Financial_Tech_Project/
|-- main.py
|-- config.py
|-- requirements.txt
|-- README.md
|-- SUBMISSION_CHECKLIST.md
|-- data/
|   |-- raw/        # cached annual financial statements and cached market inputs
|   |-- processed/  # cleaned financial dataset
|   `-- manual/     # documented ESG fallback file
|-- outputs/
|   |-- figures/    # final PNG charts
|   |-- tables/     # final CSV outputs
|   `-- logs/       # execution log
|-- slides/
|   `-- Financial_Tech_Project_Final_Presentation.pptx
`-- src/
    |-- data_collection.py
    |-- data_cleaning.py
    |-- ratio_analysis.py
    |-- forecasting.py
    |-- esg_analysis.py
    |-- visualization.py
    |-- reporting.py
    `-- utils.py
```

## Main files to inspect

- `main.py`
  - entry point that executes the full workflow
- `config.py`
  - project settings, target companies, paths, forecast settings, and ratio definitions
- `src/`
  - implementation of collection, cleaning, ratios, forecasts, ESG logic, reporting, and plotting
- `outputs/tables/`
  - final numerical outputs used for interpretation
- `outputs/figures/`
  - charts used in the presentation
- `slides/Financial_Tech_Project_Final_Presentation.pptx`
  - final presentation aligned with the outputs

## Important interpretation notes

- Cross-company "latest" comparisons are descriptive because fiscal year-ends are not perfectly synchronized across firms.
- The forecast is intentionally simple: a linear annual baseline built from four annual observations only.
- ESG discussion is descriptive only and does not claim causality.
- ESG values come from Yahoo Sustainability when available; otherwise the documented fallback file is used.

## If something looks unusual

Some warning lines may appear in the log if live Yahoo requests are unavailable.
This does not necessarily mean the project failed.

Please check:

1. whether `outputs/logs/execution.log` ends with `Pipeline completed successfully`,
2. whether the CSV files were regenerated in `outputs/tables/`,
3. whether the figures were regenerated in `outputs/figures/`.

If these conditions are met, the pipeline completed correctly.

## Quick review path

For the fastest review, the recommended order is:

1. open the PowerPoint in `slides/`,
2. inspect `outputs/tables/historical_ratios.csv`,
3. inspect `outputs/tables/forecasted_ratios.csv`,
4. inspect `outputs/tables/esg_scores.csv`,
5. inspect `outputs/logs/execution.log`.

