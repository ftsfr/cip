# %%
"""
# Covered Interest Parity (CIP) Deviations Summary

Daily deviations from covered interest parity for 8 currencies against the US dollar, at a 3-month horizon and with overnight index swap (OIS) rates. The spread is the **synthetic dollar rate minus the dollar OIS rate**, in basis points.

Three things to know before using the data:

- **Sign.** The spread is minus the cross-currency basis of Du, Tepper and Verdelhan (2018).
- **CHF is about 18 bp too low from 2009 to 2017**, compared with Siriwardane, Sunderam and Wallen, and starts only in September 2009. We use SARON swaps for all dates. They use TOIS swaps through 2017.
- **EUR ends on 2021-12-31**, with the last quote of the EONIA swap.

The README has the details.
"""

# %%
import sys
sys.path.insert(0, "./src")

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

import chartbook

BASE_DIR = chartbook.env.get_project_root()
DATA_DIR = BASE_DIR / "_data"
OUTPUT_DIR = BASE_DIR / "_output"

# %%
"""
## Methodology

The CIP spread in log terms (basis points) is calculated as:

$$
\\text{CIP} = 10000 \\times \\left[ i_{foreign} - \\frac{360}{90}(\\ln F - \\ln S) - i_{USD} \\right]
$$

Where:
- $i_{foreign}$: 3-month OIS rate of the foreign currency
- $i_{USD}$: 3-month USD OIS rate
- $F$: 3-month forward rate, in foreign currency per USD
- $S$: Spot rate, in foreign currency per USD

The first two terms are the synthetic dollar rate. OIS rates and the outlier filter follow Siriwardane, Sunderam and Wallen, "Segmented Arbitrage". Like them, we ignore that the rates have different day counts, which adds about 7 bp to the AUD, CAD, GBP, JPY and NZD spreads in 2023-2024.

### Interpretation

- CIP = 0: Parity holds
- CIP > 0: Borrowing dollars directly is cheaper than borrowing them synthetically, through the foreign currency
- CIP < 0: Borrowing dollars synthetically is cheaper

### Data Sources

- Bloomberg FX spot rates
- Bloomberg 3M forward points
- Bloomberg 3-month OIS rates
"""

# %%
"""
## Data Overview
"""

# %%
df = pd.read_parquet(DATA_DIR / "ftsfr_cip_spreads.parquet")
print(f"Shape: {df.shape}")
print(f"Columns: {df.columns.tolist()}")
print(f"\nDate range: {df['ds'].min()} to {df['ds'].max()}")
print(f"Number of currencies: {df['unique_id'].nunique()}")

# %%
print("\nCurrencies:")
for ccy in sorted(df['unique_id'].unique()):
    print(f"  {ccy}")

# %%
"""
### Summary Statistics
"""

# %%
cip_wide = df.pivot(index='ds', columns='unique_id', values='y')
cip_stats = cip_wide.describe().T
cip_stats['skewness'] = cip_wide.skew()
cip_stats['kurtosis'] = cip_wide.kurtosis()
print(cip_stats[['mean', 'std', 'min', 'max', 'skewness', 'kurtosis']].round(2).to_string())

# %%
"""
### Comparison with the Published Numbers

Absolute values, in basis points, from January 2010 to February 2020. The published numbers are from Table 1 of Siriwardane, Sunderam and Wallen (HBS Working Paper 24-030, p. 61). CHF differs because of its rate, as explained above.
"""

# %%
comparison = pd.read_csv(OUTPUT_DIR / "table1_comparison.csv", index_col="unique_id")
for stat in ["mean", "median", "std", "min", "max"]:
    print(f"\n{stat}")
    print(comparison[[f"{stat}_ours", f"{stat}_published"]].T.to_string())

# %%
"""
### CIP Spreads Time Series
"""

# %%
fig, ax = plt.subplots(figsize=(14, 8))

for ccy in cip_wide.columns:
    ax.plot(cip_wide.index, cip_wide[ccy], label=ccy, alpha=0.8, linewidth=1)

ax.axhline(y=0, color='black', linestyle='--', alpha=0.5)
ax.set_xlabel('Date')
ax.set_ylabel('CIP Spread (bps)')
ax.set_title('CIP Deviations: Synthetic Dollar Rate minus Dollar OIS Rate')
ax.legend()
ax.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig(DATA_DIR.parent / "_output" / "cip_spreads.png", dpi=150, bbox_inches='tight')
plt.show()

# %%
"""
### Major Currencies Only
"""

# %%
fig, ax = plt.subplots(figsize=(12, 6))

major = ['EUR', 'GBP', 'JPY', 'CHF']
for ccy in major:
    if ccy in cip_wide.columns:
        ax.plot(cip_wide.index, cip_wide[ccy], label=ccy, alpha=0.8)

ax.axhline(y=0, color='black', linestyle='--', alpha=0.5)
ax.set_xlabel('Date')
ax.set_ylabel('CIP Spread (bps)')
ax.set_title('CIP Deviations - Major Currencies')
ax.legend()
ax.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig(DATA_DIR.parent / "_output" / "cip_major.png", dpi=150, bbox_inches='tight')
plt.show()

# %%
"""
### Correlation Matrix
"""

# %%
fig, ax = plt.subplots(figsize=(10, 8))
corr = cip_wide.corr()
sns.heatmap(corr, annot=True, fmt='.2f', cmap='RdBu_r', center=0, ax=ax)
ax.set_title('CIP Spread Correlations')
plt.tight_layout()
plt.savefig(DATA_DIR.parent / "_output" / "cip_correlation.png", dpi=150, bbox_inches='tight')
plt.show()

# %%
"""
## Data Definitions

### CIP Spreads (ftsfr_cip_spreads)

| Variable | Description |
|----------|-------------|
| unique_id | Currency code (e.g., EUR, GBP, JPY) |
| ds | Date |
| y | Synthetic dollar rate minus dollar OIS rate, in basis points |

### Currencies

| Code | Currency |
|------|----------|
| AUD | Australian Dollar |
| CAD | Canadian Dollar |
| CHF | Swiss Franc |
| EUR | Euro |
| GBP | British Pound |
| JPY | Japanese Yen |
| NZD | New Zealand Dollar |
| SEK | Swedish Krona |
"""
