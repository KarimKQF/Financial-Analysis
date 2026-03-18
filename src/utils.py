import logging
from pathlib import Path

import numpy as np
import pandas as pd

from config import LOGS_DIR


def setup_logging() -> None:
    """Configure file and console logging."""
    ensure_dirs([LOGS_DIR])
    log_file = LOGS_DIR / "execution.log"

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(logging.INFO)

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    file_handler = logging.FileHandler(log_file, mode="w", encoding="utf-8")
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)

    root_logger.addHandler(file_handler)
    root_logger.addHandler(stream_handler)
    logging.info("Logging initialized")


def ensure_dirs(paths) -> None:
    """Create directories when they do not exist."""
    for path in paths:
        Path(path).mkdir(parents=True, exist_ok=True)


def safe_divide(numerator, denominator):
    """Return a ratio only when both values are valid and the denominator is non-zero."""
    if pd.isna(numerator) or pd.isna(denominator):
        return np.nan
    if denominator == 0:
        return np.nan
    try:
        return float(numerator) / float(denominator)
    except (TypeError, ValueError):
        return np.nan


def first_valid(*values):
    """Return the first non-null value in the provided sequence."""
    for value in values:
        if pd.notna(value):
            return value
    return pd.NA


def write_dataframe(df: pd.DataFrame, output_path, index: bool = False) -> None:
    """Persist a dataframe to CSV and ensure its parent directory exists."""
    output_path = Path(output_path)
    ensure_dirs([output_path.parent])
    df.to_csv(output_path, index=index)
