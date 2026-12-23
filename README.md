# Covered Interest Parity (CIP) Deviations

Daily deviations from covered interest parity, in basis points, for 8 currencies against the US dollar, at a 3-month horizon and with overnight index swap (OIS) rates.

The spread is the **synthetic dollar rate minus the dollar OIS rate**. The synthetic dollar rate is what you earn by changing dollars into a foreign currency, investing at that currency's OIS rate, and selling the proceeds forward for dollars.

> **Read before use**
>
> - **The sign is the opposite of Du, Tepper and Verdelhan (2018).** Their cross-currency basis is the dollar rate minus the synthetic dollar rate. Multiply `y` by -1 to get it.
> - **CHF is about 18 bp too low from 2009 to 2017**, compared with Siriwardane, Sunderam and Wallen, and starts only in September 2009. See [Swiss franc and euro rates](#swiss-franc-and-euro-rates).
> - **EUR ends on 2021-12-31**, because its rate series does.
> - **Files built before December 2026 lack the days around the Lehman bankruptcy** for four currencies. See [what was wrong](#what-was-wrong-in-earlier-versions-of-this-dataset).

## Output

`_data/ftsfr_cip_spreads.parquet`, with one row per currency and weekday that has all four quotes:

| Column | Description |
|---|---|
| `unique_id` | `AUD`, `CAD`, `CHF`, `EUR`, `GBP`, `JPY`, `NZD`, `SEK` |
| `ds` | Date |
| `y` | Synthetic dollar rate minus dollar OIS rate, in basis points a year |

## Method

```
CIP = 10000 × [i_foreign - (360/90) × (ln F - ln S) - i_usd]
```

- `i_foreign` and `i_usd` are the 3-month OIS rates of the foreign currency and of the dollar.
- `F` and `S` are the 3-month forward and spot rates, in **foreign currency per USD**. Bloomberg quotes AUD, EUR, GBP and NZD the other way round, so those are inverted.
- `F` is the spot rate plus the forward points, which are divided by 100 for JPY and by 10,000 for the others.

How to read the sign:

- `y` = 0: parity holds.
- `y` > 0: borrowing dollars directly is cheaper than borrowing them synthetically, through the foreign currency. This is the usual case for EUR, JPY and CHF.
- `y` < 0: borrowing dollars synthetically is cheaper. This is common for AUD and NZD.

### Sources of the method

The formula is minus equation 4 of Du, Tepper and Verdelhan (2018), who use Libor in their main analysis. OIS rates, the 8 currencies and the 3-month horizon follow Siriwardane, Sunderam and Wallen (HBS Working Paper 24-030, p. 14). Two details are in [their code](https://github.com/esiriwardane/arbitrage-spreads-public) and not in their text: the scaling of the rates and the outlier filter. We use log forward premiums, as Du et al. do. Their code uses simple ones, which changes the averages by less than 1 bp.

The text of Siriwardane et al. gives both signs on p. 14: the implied rate minus the benchmark for arbitrage spreads in general, and the dollar OIS rate minus the synthetic rate for CIP. Their code uses the first, as we do. Their tables use absolute values, so nothing there depends on it.

### Sample

| Currency | First | Last | Rows | Mean | Std. dev. | Min | Max |
|---|---|---|---|---|---|---|---|
| AUD | 2002-01-03 | 2025-08-12 | 6,129 | 1.9 | 24.0 | -58.5 | 339.7 |
| CAD | 2002-05-03 | 2025-08-12 | 5,819 | 15.6 | 20.8 | -11.1 | 313.2 |
| CHF | 2009-09-22 | 2025-08-12 | 4,115 | 33.9 | 25.7 | -9.3 | 181.4 |
| EUR | 2001-12-04 | 2021-12-31 | 5,219 | 26.4 | 28.5 | -8.1 | 370.9 |
| GBP | 2001-12-04 | 2025-08-12 | 6,146 | 14.2 | 19.0 | -11.7 | 287.6 |
| JPY | 2002-03-15 | 2025-08-12 | 5,880 | 37.5 | 31.6 | -31.2 | 439.6 |
| NZD | 2002-09-04 | 2025-08-12 | 5,919 | 0.3 | 20.8 | -65.3 | 257.5 |
| SEK | 2004-08-03 | 2025-08-12 | 5,082 | 28.9 | 32.0 | -13.9 | 374.5 |

The sample ends with the quotes on disk. The last day, 2025-08-12, looks like a normal close, but the time of the pull was not recorded. Nothing is filled: a day on which any of the four quotes is missing has no row.

## Swiss franc and euro rates

**CHF.** We use SARON swaps (`SFSNTC`) for all dates. Siriwardane et al. use TOIS swaps (`SFSOC`) through 2017 and SARON swaps from 2018. Bloomberg's SARON series is not a market quote in its early years: in the rates that the authors post with their code, it is the TOIS series minus exactly 18 bp on every day until 1 August 2017. So our CHF spread is about 18 bp lower than theirs from September 2009 to December 2017, and the same afterwards. It also misses the 2008 crisis, which the TOIS series covers.

**EUR.** We use EONIA swaps (`EUSWEC`), whose last quote is 2021-12-31. Siriwardane et al. continue with swaps on ESTR (`EESWEC`) from 2022.

### The change that would fix both

It needs a new Bloomberg pull, so it has not been made. The two parts must go in together, because `prepare_fx_data` names the rates by the first three letters of their tickers, and `SFSOC` and `SFSNTC` share them.

In `src/pull_bbg_foreign_exchange.py`, add to `interest_rate_tickers`:

```python
        "SFSOC CMPN Curncy",  # CHF, TOIS: used through 2017
        "EESWEC CMPN Curncy",  # EUR, ESTR: used from 2022
```

In `src/calc_cip.py`, add this function and call `interest_rates = splice_rates(interest_rates)` before `prepare_fx_data` in `calculate_cip`:

```python
def splice_rates(rates):
    """CHF: TOIS through 2017, then SARON. EUR: EONIA through 2021, then ESTR."""
    rates = rates.copy()
    dates = pd.to_datetime(rates["index"])
    tois = rates.pop("SFSOC CMPN Curncy_PX_LAST")
    estr = rates.pop("EESWEC CMPN Curncy_PX_LAST")
    chf, eur = "SFSNTC CMPN Curncy_PX_LAST", "EUSWEC CMPN Curncy_PX_LAST"
    rates[chf] = rates[chf].where(dates >= "2018-01-01", tois)
    rates[eur] = rates[eur].where(dates < "2022-01-01", estr)
    return rates
```

The splices create steps that are not changes in the market: CHF falls by about 18 bp on 2018-01-01, and EUR by about 8.5 bp on 2022-01-01, because EONIA was set at ESTR plus 8.5 bp. Pull after the New York close, so that the last day is complete.

## Comparison with the published numbers

Table 1 of Siriwardane, Sunderam and Wallen (HBS Working Paper 24-030, p. 61) summarizes the absolute value of each spread from January 2010 to February 2020, in basis points. `src/compare_to_published.py` makes this comparison and writes `_output/table1_comparison.csv`. Each cell is ours / published.

| Currency | Mean | Median | Std. dev. | Min | Max |
|---|---|---|---|---|---|
| AUD | 12.4 / 13 | 9.9 / 11 | 10.4 / 10 | 0.0 / 0 | 58.5 / 59 |
| CAD | 12.1 / 12 | 8.6 / 9 | 10.4 / 10 | 0.0 / 0 | 61.7 / 62 |
| **CHF** | **37.4 / 51** | **38.1 / 47** | **27.5 / 27** | **0.0 / 11** | **181.4 / 198** |
| EUR | 35.4 / 35 | 33.2 / 33 | 21.0 / 21 | 0.0 / 0 | 119.6 / 118 |
| GBP | 16.7 / 17 | 11.7 / 12 | 13.7 / 14 | 0.0 / 0 | 93.5 / 93 |
| JPY | 45.0 / 45 | 41.0 / 41 | 24.5 / 24 | 10.1 / 10 | 125.0 / 125 |
| NZD | 10.8 / 11 | 10.2 / 11 | 6.2 / 6 | 0.0 / 0 | 35.8 / 36 |
| SEK | 27.1 / 27 | 20.8 / 21 | 22.4 / 22 | 0.0 / 0 | 99.6 / 99 |

CHF differs because of its rate, as explained above. We have about 100 more days than they do (about 2,640 against 2,540), because they seem to leave out US holidays. SEK has fewer, because its rate, from a different Bloomberg source (`SKSWTNC BGN` instead of `SKSOC CMPN`), has gaps.

## Day counts

The formula treats all rates as if they were quoted on the same day count. They are not. The USD, CHF, EUR and SEK rates are for a 360-day year, and the AUD, CAD, GBP, JPY and NZD rates for a 365-day year (OpenGamma, *Interest Rate Instruments and Market Conventions Guide*, 2013). We keep the convention of Siriwardane et al., because the purpose is to replicate their series and it reproduces their Table 1.

The resulting bias grows with the level of interest rates. In 2010-2020 it averages 1.5 bp or less. In 2023-2024 it is large compared with some of the spreads:

| Mean, 2023-2024 (bp) | AUD | CAD | CHF | GBP | JPY | NZD | SEK |
|---|---|---|---|---|---|---|---|
| This dataset | 6.7 | 21.5 | 29.7 | 8.7 | 42.1 | 19.2 | 20.5 |
| All rates on a 365-day year | -0.4 | 14.4 | 24.4 | 1.6 | 35.0 | 12.1 | 18.3 |
| Bias | 7.1 | 7.1 | 5.2 | 7.1 | 7.1 | 7.1 | 2.2 |

To remove it, multiply the 360-day rates by 365/360 before applying the formula. Using the exact number of days of each forward would change the 2023-2024 means by less than 2 bp more, although single days can change by more.

## Outlier filter

A spread is deleted if it is far from the others within 45 calendar days before and after it: at least 10 times their mean absolute deviation from their median. The day itself is left out of both the median and the mean.

- This is the rule in the code of Siriwardane et al. (`cip/code/compute_cip.do`). Their paper does not mention it.
- **It uses later data**, but only to delete a quote. No other value changes. If you need a dataset without any look-ahead, this deletion is the one place where there is some.
- It keeps lasting changes, such as September 2008, but a sudden jump between two calm periods can cost the days at its edge. JPY on 2021-09-28 below is such a case.
- The window is one-sided in the last 45 days of the sample, so a decision made there can change when quotes are added.

It deletes 13 of 44,322 values:

| Currency | Date | Spread (bp) | Assessment |
|---|---|---|---|
| CAD | 2008-02-11 | 195.5 | Bad quote: forward points with the wrong sign |
| CAD | 2009-09-22 | -8.1 | Bad quote: forward points out of line for one day |
| CAD | 2014-05-15 | -8.3 | Probably a bad quote: forward points out of line for one day |
| CAD | 2015-06-11 | 58.2 | Bad quote: forward points of zero |
| EUR | 2010-08-19 | -22.9 | Bad quote: forward points out of line for one day |
| GBP | 2015-04-02 | 19.8 | Bad quote: forward points at half their level for one day |
| GBP | 2022-06-13 | 29.4 | **Doubtful.** All spreads but SEK rose that day, and most fell back the next: the dollar OIS quote seems out of step with the FX quotes |
| JPY | 2021-09-28 | 15.3 | **Genuine.** An ordinary value on the day before a lasting jump |
| NZD | 2013-12-27 | -69.2 | Bad quote: forward points out of line for one day |
| NZD | 2024-09-18 | 2.2 | **Doubtful.** The day of a Federal Reserve rate cut. Most spreads fell and came back the next day: the dollar OIS quote seems to predate the cut |
| SEK | 2004-11-24 | 119.6 | Bad quote: OIS rate about 1 percentage point too high |
| SEK | 2004-12-03 | 65.8 | Bad quote: OIS rate about 0.5 percentage points too high |
| SEK | 2007-09-17 | -75.0 | Bad quote: forward points out of line for one day |

It keeps some values that look wrong, because the days around them are volatile: AUD on 2007-11-05 (95 bp, between 27 and 29), AUD on 2008-09-18 (-4, between 179 and 93), AUD on 2008-10-01 (-33, between 267 and 289), and CHF on 2020-04-13, Easter Monday (104, between 57 and 48).

## What was wrong in earlier versions of this dataset

Fixed in December 2026:

1. **The outlier filter deleted the days around the Lehman bankruptcy.** It compared each day with past days only, so a sudden lasting change looked like an error. Of the 17 values it deleted, 14 were genuine: EUR on 16-18 September 2008, CAD, GBP and JPY on 17-18 September 2008, CHF on 2010-05-06, JPY on 2013-09-27, and EUR, GBP and JPY on 2021-09-29. It also did nothing for the 89 rows from a missing quote on, and so missed the bad SEK quotes above.
2. **The sample stopped at the end of February 2025**, although the quotes on disk go to 2025-08-12.
3. **The descriptions were wrong or silent** about the sign, the rates, the franc and the euro. They called the foreign rate "domestic" and the dollar rate "foreign", and quoted averages that Du et al. computed with Libor.
4. **The notebook's chart was cut** at -50 and 210 bp, which hid the peaks of 2008. The highest value is 440 bp, for JPY.

Average spread in September 2008, in basis points (days in parentheses):

| | AUD | CAD | EUR | GBP | JPY | NZD | SEK |
|---|---|---|---|---|---|---|---|
| Before | 88.0 (22) | 85.8 (20) | 123.4 (19) | 86.9 (20) | 136.7 (20) | 59.0 (22) | 139.6 (21) |
| Now | 88.0 (22) | 92.5 (22) | 133.6 (22) | 90.7 (22) | 150.7 (22) | 59.0 (22) | 139.6 (21) |

The dataset went from 43,490 to 44,309 rows: 14 restored, 10 newly deleted, and 815 after February 2025. No value that was there before has changed.

## What the papers find

These are the papers' results. This pipeline does not test them.

- Du et al.: parity has failed persistently since the financial crisis. Their average absolute basis in 2010-2015 is 24 bp at 3 months and 26 bp at 5 years (November 2016 manuscript, p. 2). Those are **Libor** bases for 10 currencies. The average absolute OIS spread in this dataset over the same years is 17 bp.
- Du et al.: 1-week and 1-month deviations widen when the contract crosses the end of a quarter, which they use as evidence that bank regulation causes part of the deviations. They expect no such effect at 3 months, the horizon here, because a 3-month contract always crosses a quarter end.
- Siriwardane et al.: arbitrage spreads in different markets are only weakly correlated, which points to segmented funding and balance sheets.

## Requirements

- Bloomberg Terminal running, for the pull only
- Python 3.12, which uv installs if it is missing

## Setup

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/). On the first run it installs Python and every
   package, at the versions in `uv.lock`
2. Run pipeline: `uv run doit`

To pull from Bloomberg, open the Bloomberg Terminal on the same computer and run

```bash
BLOOMBERG_TERMINAL_OPEN=1 uv run --extra bloomberg doit
```

In PowerShell: `$env:BLOOMBERG_TERMINAL_OPEN=1; uv run --extra bloomberg doit`. This overwrites the Bloomberg files in
`_data`. It also installs `xbbg` 0.7.7 and Bloomberg's `blpapi`. Without the setting, `uv run doit` uses the files in
`_data` and does not contact Bloomberg.

Run the tests, which need no Bloomberg data, with `uv run python -m pytest tests`.

## Credits

Code adapted with permission from https://github.com/Kunj121/CIP

## References

- Du, W., A. Tepper, and A. Verdelhan (2018). "Deviations from Covered Interest Rate Parity." *Journal of Finance* 73(3), 915-957. Equation and page numbers here refer to the manuscript of November 2016.
- Siriwardane, E., A. Sunderam, and J. Wallen (2025). "Segmented Arbitrage." *Journal of Finance* 80(5), 2543-2590. Page numbers here refer to HBS Working Paper 24-030 (2023).
