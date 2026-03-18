import logging

import numpy as np
import pandas as pd

from config import RATIO_METADATA
from src.utils import safe_divide, write_dataframe


def compute_ratios(df: pd.DataFrame, output_path=None) -> pd.DataFrame:
    """Compute all required ratios while preserving missing values honestly."""
    if df.empty:
        logging.warning("Ratio computation skipped because the input dataframe is empty")
        return pd.DataFrame()

    ratios = df.copy()

    for definition in RATIO_METADATA:
        numerator = definition["numerator"]
        denominator = definition["denominator"]
        ratio_name = definition["name"]
        kind = definition["kind"]

        if numerator not in ratios.columns or denominator not in ratios.columns:
            ratios[ratio_name] = np.nan
            continue

        if kind == "multiple_positive":
            ratios[ratio_name] = ratios.apply(
                lambda row: _positive_multiple(row.get(numerator), row.get(denominator)),
                axis=1,
            )
        else:
            ratios[ratio_name] = ratios.apply(
                lambda row: safe_divide(row.get(numerator), row.get(denominator)),
                axis=1,
            )

    if output_path is not None:
        write_dataframe(ratios, output_path)
    return ratios


def _positive_multiple(numerator, denominator):
    if pd.isna(numerator) or pd.isna(denominator):
        return np.nan
    if numerator <= 0 or denominator <= 0:
        return np.nan
    return safe_divide(numerator, denominator)
