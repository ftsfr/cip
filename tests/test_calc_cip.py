"""Tests of the CIP calculation on synthetic quotes. They need no Bloomberg data."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR / "src"))

import calc_cip  # noqa: E402
import compare_to_published  # noqa: E402

RATE_TICKERS = {
    "AUD": "ADSOC CMPN Curncy",
    "CAD": "CDSOC CMPN Curncy",
    "CHF": "SFSNTC CMPN Curncy",
    "EUR": "EUSWEC CMPN Curncy",
    "GBP": "BPSWSC CMPN Curncy",
    "JPY": "JYSOC CMPN Curncy",
    "NZD": "NDSOC CMPN Curncy",
    "SEK": "SKSWTNC BGN Curncy",
    "USD": "USSOC CMPN Curncy",
}
# Spot rates as Bloomberg quotes them, and forward points per unit of the spot rate
SPOTS = {
    "AUD": 0.65,
    "CAD": 1.35,
    "CHF": 0.90,
    "EUR": 1.10,
    "GBP": 1.25,
    "JPY": 150.0,
    "NZD": 0.60,
    "SEK": 10.0,
}
USD_PER_FOREIGN = ["AUD", "EUR", "GBP", "NZD"]
POINTS_SCALE = {ccy: 100 if ccy == "JPY" else 10000 for ccy in SPOTS}
DATES = pd.bdate_range("2024-08-01", periods=200)
USD_RATE = 5.0
FOREIGN_RATE = 2.0


def parity_points(ccy, spread=0.0):
    """Forward points that give a spread of `spread` basis points."""
    # ln F - ln S over 3 months, in foreign currency per USD
    log_premium = (FOREIGN_RATE / 100 - USD_RATE / 100 - spread / 10000) / 4
    if ccy in USD_PER_FOREIGN:
        log_premium = -log_premium
    return SPOTS[ccy] * (np.exp(log_premium) - 1) * POINTS_SCALE[ccy]


def write_quotes(folder, spreads=None, rates=None):
    """Write raw files as pulled from Bloomberg. Parity holds unless `spreads` is given."""
    spreads, rates = spreads or {}, rates or {}
    index = pd.Index(DATES.date, name="index")
    n = len(DATES)
    spot = {f"{c} CMPN Curncy_PX_LAST": [s] * n for c, s in SPOTS.items()}
    points = {
        f"{c}3M CMPN Curncy_PX_LAST": [
            parity_points(c, x) for x in spreads.get(c, [0.0] * n)
        ]
        for c in SPOTS
    }
    rate = {
        f"{ticker}_PX_LAST": rates.get(
            c, [USD_RATE if c == "USD" else FOREIGN_RATE] * n
        )
        for c, ticker in RATE_TICKERS.items()
    }
    for name, data in [
        ("fx_spot_rates", spot),
        ("fx_forward_points", points),
        ("fx_interest_rates", rate),
    ]:
        frame = pd.DataFrame(data, index=index, dtype=float).reset_index()
        frame.to_parquet(folder / f"{name}.parquet")
    return folder


def noise(level=20.0, scale=1.0):
    return level + scale * np.random.default_rng(0).standard_normal(len(DATES))


@pytest.mark.parametrize("ccy", SPOTS)
def test_quote_direction_and_points_scale(tmp_path, ccy):
    """At parity, the spread is zero for every currency's own quoting convention."""
    out = calc_cip.calculate_cip(data_dir=write_quotes(tmp_path))
    assert np.allclose(out[ccy], 0, atol=1e-6)


@pytest.mark.parametrize("ccy", SPOTS)
def test_sign_is_synthetic_minus_direct_dollar_rate(tmp_path, ccy):
    """A synthetic dollar rate 30 bp above USD OIS is +30, not the basis of -30."""
    folder = write_quotes(tmp_path, spreads={ccy: [30.0] * len(DATES)})
    out = calc_cip.calculate_cip(data_dir=folder)
    assert np.allclose(out[ccy], 30, atol=1e-6)


def test_spread_moves_one_for_one_with_the_rates(tmp_path):
    higher_usd = [USD_RATE + 0.10] * len(DATES)
    folder = write_quotes(tmp_path, rates={"USD": higher_usd})
    assert np.allclose(calc_cip.calculate_cip(data_dir=folder), -10, atol=1e-6)


def test_filter_removes_a_one_day_bad_quote(tmp_path):
    x = noise()
    x[120] = 200.0
    out = calc_cip.calculate_cip(data_dir=write_quotes(tmp_path, {"EUR": x}))
    assert out["EUR"].isna().sum() == 1
    assert np.isnan(out["EUR"].iloc[120])
    assert np.allclose(out["EUR"].dropna(), np.delete(x, 120), atol=1e-6)


def test_filter_keeps_a_persistent_jump(tmp_path):
    """As in September 2008: a rise over three days to a high and volatile level.

    A window of past data only would delete the first days.
    """
    x = noise()
    x[120:] = noise(level=220.0, scale=40.0)[120:]
    x[120:122] = 60.0, 150.0
    out = calc_cip.calculate_cip(data_dir=write_quotes(tmp_path, {"EUR": x}))
    assert np.allclose(out["EUR"], x, atol=1e-6)


def test_filter_can_lose_the_days_at_the_edge_of_a_clean_step(tmp_path):
    """A known limit of the rule: JPY on 2021-09-28 is a real case."""
    x = noise()
    x[120:] += 200.0
    out = calc_cip.calculate_cip(data_dir=write_quotes(tmp_path, {"EUR": x}))
    lost = np.flatnonzero(out["EUR"].isna())
    assert set(lost) <= {118, 119, 120, 121}


def test_filter_works_next_to_missing_quotes(tmp_path):
    x = noise()
    x[120] = 200.0
    rate = np.full(len(DATES), FOREIGN_RATE)
    rate[[110, 118, 122]] = np.nan
    folder = write_quotes(tmp_path, {"EUR": x}, {"EUR": rate})
    missing = calc_cip.calculate_cip(data_dir=folder)["EUR"].isna().to_numpy()
    assert list(np.flatnonzero(missing)) == [110, 118, 120, 122]


@pytest.mark.parametrize("gap, flagged", [(45, True), (46, False)])
@pytest.mark.parametrize("side", ["before", "after"])
def test_filter_window_is_45_calendar_days_on_each_side(gap, flagged, side):
    """A value is judged by others up to 45 days away. With none, it is kept."""
    block = pd.date_range("2024-06-01", periods=5)
    step = pd.Timedelta(days=gap)
    odd = block[0] - step if side == "before" else block[-1] + step
    spread = pd.Series([1.0, 2.0, 1.0, 2.0, 1.0], index=block)
    spread.loc[odd] = 500.0
    assert calc_cip.find_outliers(spread.sort_index()).loc[odd] == flagged


def test_filter_leaves_the_day_itself_out():
    """Included, 500 would be 80% of the mean deviation of 5 values, and pass."""
    dates = pd.date_range("2024-01-01", periods=5)
    flag = calc_cip.find_outliers(pd.Series([1.0, 2.0, 500.0, 1.0, 2.0], index=dates))
    assert flag.tolist() == [False, False, True, False, False]


def test_nothing_is_filled_past_the_last_quote(tmp_path):
    """EUR's rate ends in 2021. Its spread must end there too, and no other's."""
    rate = np.full(len(DATES), FOREIGN_RATE)
    rate[80:] = np.nan
    folder = write_quotes(tmp_path, rates={"EUR": rate})
    out = calc_cip.calculate_cip(data_dir=folder)
    assert out["EUR"].last_valid_index() == DATES[79].date()
    assert out.drop(columns="EUR").notna().all().all()


def test_sample_ends_with_the_data_unless_told_otherwise(tmp_path):
    folder = write_quotes(tmp_path)
    assert calc_cip.calculate_cip(data_dir=folder).index[-1] == DATES[-1].date()
    out = calc_cip.calculate_cip(end_date="2024-11-01", data_dir=folder)
    assert out.index[-1] == pd.Timestamp("2024-11-01").date()


def test_comparison_uses_absolute_values_in_the_papers_sample():
    dates = pd.to_datetime(["2009-12-31", "2010-01-01", "2020-02-28", "2020-03-02"])
    df = pd.DataFrame({"unique_id": "EUR", "ds": dates, "y": [900.0, -10, 30, 900]})
    row = compare_to_published.compare_to_published(df).loc["EUR"]
    assert row["mean_ours"] == 20
    assert row["n_ours"] == 2
    assert row["mean_published"] == 35


@pytest.mark.parametrize("odd, flagged", [(8.0, False), (15.0, True)])
def test_filter_threshold_is_ten_mean_absolute_deviations(odd, flagged):
    """Neighbors at -1 and +1: 8 is under 10 mean absolute deviations, and 15 is over."""
    dates = pd.date_range("2024-01-01", periods=41)
    x = np.tile([-1.0, 1.0], 21)[:41]
    x[20] = odd
    assert calc_cip.find_outliers(pd.Series(x, index=dates)).iloc[20] == flagged
