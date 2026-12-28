import numpy as np
import pandas as pd
from scipy.stats import median_abs_deviation, zscore


def numeric(s, percentile=90):
    s = s.dropna().astype(float)
    q1, med, q3 = s.quantile([0.25, 0.5, 0.75])
    mode = s.mode()
    return {
        "Count": len(s),
        "Mean": s.mean(),
        "Median": med,
        "Mode": mode.iloc[0] if len(mode) and len(mode) < len(s) else np.nan,
        "Minimum": s.min(),
        "Maximum": s.max(),
        "Range": s.max() - s.min(),
        "Std. deviation": s.std(),
        "Variance": s.var(),
        "Q1": q1,
        "Q3": q3,
        "IQR": q3 - q1,
        f"P{percentile}": s.quantile(percentile / 100),
        "Skewness": s.skew(),
        "Excess kurtosis": s.kurt(),
    }


def frequencies(s):
    counts = s.value_counts(dropna=False)
    return pd.DataFrame({"Count": counts, "Percent": counts * 100 / max(1, len(s))})


def dates(s, period):
    s = s.dropna()
    if s.empty:
        return pd.Series(dtype=int)
    return (
        s.dt.strftime({"Day": "%Y-%m-%d", "Month": "%Y-%m", "Year": "%Y"}[period])
        .value_counts()
        .sort_index()
    )


def correlate(df, cols, method):
    return df[cols].corr(method=method.lower(), min_periods=3)


def outliers(series, method, threshold):
    s = series.dropna().astype(float)
    flags = pd.Series(False, index=series.index)
    if len(s) < 2 or s.min() == s.max():
        return flags
    if method == "IQR":
        a, b = s.quantile([0.25, 0.75])
        delta = (b - a) * threshold
        flags.loc[s.index] = ~s.between(a - delta, b + delta)
    elif method == "Z-score":
        flags.loc[s.index] = np.abs(zscore(s.to_numpy())) > threshold
    elif method == "Modified Z-score":
        mad = median_abs_deviation(s)
        if not mad:
            raise ValueError("Median absolute deviation is zero. Try IQR or Z-score.")
        flags.loc[s.index] = (0.67448975 * (s - s.median()) / mad).abs() > threshold
    else:
        raise ValueError("Choose a supported method.")
    return flags
