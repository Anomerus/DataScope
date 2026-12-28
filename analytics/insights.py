from analytics.quality import profile
from analytics.statistics import outliers


def insights(df, quality=None):
    if df.empty:
        return []
    q = quality or profile(df)
    rows = []

    def add(title, columns, detail, next_step):
        rows.append(
            dict(title=title, columns=columns, evidence=detail, action=next_step)
        )

    missing = q["nulls"]
    if missing.sum():
        cols = missing[missing > 0].sort_values(ascending=False)
        add(
            "Missing data",
            list(cols.index),
            f"{int(cols.sum()):,} empty cells across {len(cols)} columns. {cols.index[0]} has the most ({cols.iloc[0] / len(df):.1%}).",
            "Review affected rows before choosing a replacement.",
        )
    dup = q["duplicates"].sum()
    if dup:
        add(
            "Repeated records",
            list(df),
            f"{dup:,} rows match earlier records across all columns ({dup / len(df):.2%}).",
            "Check whether duplicates represent separate events.",
        )

    def groups(k):
        return [c for c, t in q["types"].items() if t == k][:12]

    nums = groups("Numeric")
    for c in nums:
        s = df[c].dropna()
        if len(s) < 8:
            continue
        n = outliers(s, "IQR", 1.5).sum()
        if n:
            add(
                "Possible outliers",
                [c],
                f"{n:,} of {len(s):,} values fall outside the 1.5 × IQR fences.",
                "Inspect the flagged records in Analysis.",
            )
        skew = s.skew()
        if abs(skew) > 1:
            add(
                "Asymmetric distribution",
                [c],
                f"Skewness is {skew:.2f}. The longer tail points toward {'higher' if skew > 0 else 'lower'} values.",
                "Compare the median and mean.",
            )
    if len(nums) > 1:
        corr = df[nums].corr(min_periods=10)
        for i, c in enumerate(nums):
            for other in nums[:i]:
                r = corr.loc[c, other]
                if abs(r) >= 0.8:
                    add(
                        "Strong association",
                        [c, other],
                        f"Pearson correlation is {r:.3f}. This does not establish causation.",
                        "Check a scatter plot for clusters or shared inputs.",
                    )
    for c in groups("Text") + groups("Boolean"):
        counts = df[c].value_counts()
        if (
            len(counts) > 1
            and counts.sum() >= 10
            and counts.iloc[0] / counts.sum() >= 0.8
        ):
            add(
                "Uneven categories",
                [c],
                f"{str(counts.index[0])[:80]} accounts for {counts.iloc[0] / counts.sum():.1%} of nonmissing values.",
                "Check how well smaller groups are represented.",
            )
    for date in groups("Date")[:1]:
        months = df[date].dt.strftime("%Y-%m")
        for c in nums:
            series = df.groupby(months)[c].mean().dropna()
            if (
                len(series) >= 4
                and series.nunique() > 1
                and (series.is_monotonic_increasing or series.is_monotonic_decreasing)
            ):
                add(
                    "Monthly pattern",
                    [date, c],
                    f"Across {len(series)} observed months, the mean moved consistently from {series.iloc[0]:.2f} to {series.iloc[-1]:.2f}.",
                    "Check monthly sample sizes and missing periods before interpreting the trend.",
                )
    if nums:
        add(
            "Numeric analysis",
            nums,
            f"{len(nums)} numeric fields in the scan.",
            "Use Analysis to compare spread and typical values.",
        )
    return rows
