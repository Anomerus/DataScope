from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
n = 12400
units = rng.integers(1, 12, n)
price = rng.choice([19.5, 35, 49, 89, 125, 240], n)
df = pd.DataFrame(
    {
        "Order ID": np.arange(10001, 10001 + n),
        "Order date": pd.Timestamp("2025-01-01")
        + pd.to_timedelta(rng.integers(0, 365, n), unit="D"),
        "Region": rng.choice(["North", "West", "East", "South"], n),
        "Category": rng.choice(["Home", "Office", "Outdoors", "Tech"], n),
        "Channel": rng.choice(["Store", "Web", "Partner"], n),
        "Units": units,
        "Unit price": price,
        "Revenue": price * units,
        "Profit": np.round(price * units * rng.uniform(0.12, 0.42, n), 2),
        "Discount": rng.choice([0, 0.05, 0.1, 0.2], n),
        "Segment": rng.choice(["Retail", "Business"], n),
        "Rating": rng.integers(1, 6, n).astype(float),
    }
)
for c, count in zip(
    ["Rating", "Segment", "Discount", "Region"], [865, 524, 248, 112], strict=True
):
    df.loc[rng.choice(n, count, replace=False), c] = None
pd.concat([df, df.iloc[:80]]).to_csv(
    Path(__file__).with_name("Retail orders.csv"), index=False
)
