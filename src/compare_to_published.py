"""
Compare our CIP spreads with Table 1 of Siriwardane, Sunderam and Wallen.

Table 1 summarizes the absolute value of each spread, in basis points, from
January 2010 to February 2020. The numbers below are typed in from "Segmented
Arbitrage", HBS Working Paper 24-030 (2023), p. 61.

Output:
- _output/table1_comparison.csv
"""

import sys

sys.path.insert(0, "./src")

import pandas as pd

import chartbook

BASE_DIR = chartbook.env.get_project_root()
DATA_DIR = BASE_DIR / "_data"
OUTPUT_DIR = BASE_DIR / "_output"

SAMPLE = ("2010-01-01", "2020-02-29")
STATISTICS = ["mean", "median", "std", "min", "max", "n"]
PUBLISHED = {
    "AUD": (13, 11, 10, 0, 59, 2541),
    "CAD": (12, 9, 10, 0, 62, 2539),
    "CHF": (51, 47, 27, 11, 198, 2541),
    "EUR": (35, 33, 21, 0, 118, 2540),
    "GBP": (17, 12, 14, 0, 93, 2540),
    "JPY": (45, 41, 24, 10, 125, 2541),
    "NZD": (11, 11, 6, 0, 36, 2540),
    "SEK": (27, 21, 22, 0, 99, 2541),
}


def compare_to_published(df):
    """Our statistics beside the published ones, one row per currency.

    `df` has the columns of ftsfr_cip_spreads: unique_id, ds and y.
    """
    sample = df[df["ds"].between(*map(pd.Timestamp, SAMPLE))]
    ours = (
        sample.assign(y=sample["y"].abs())
        .groupby("unique_id")["y"]
        .agg(["mean", "median", "std", "min", "max", "count"])
    )
    ours.columns = STATISTICS
    published = pd.DataFrame.from_dict(PUBLISHED, orient="index", columns=STATISTICS)
    table = pd.concat({"ours": ours.round(1), "published": published}, axis=1)
    table = table.swaplevel(axis=1)[STATISTICS]
    table.columns = [f"{stat}_{source}" for stat, source in table.columns]
    return table.rename_axis("unique_id")


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_parquet(DATA_DIR / "ftsfr_cip_spreads.parquet")
    table = compare_to_published(df)
    table.to_csv(OUTPUT_DIR / "table1_comparison.csv")
    print(table.to_string())


if __name__ == "__main__":
    main()
