"""Take forecast bias out of safety stock: does it help, and only when?

The 3-week error that safety stock covers has two parts:
  bias  = the average 3-week error (the forecast runs steadily high or low)
  noise = how much the 3-week error moves around that average
protection_window.py sizes safety stock from both (RMSE of the 3-week error). Here the
bias is taken out, and the 2017 replay is run for five versions per method:

  weekly x sqrt(3)          textbook formula (from protection_window.py)
  3-week error              RMSE of the measured 3-week error (from protection_window.py)
  noise only                safety stock from the 3-week error with its calibration
                            average removed; forecast left as is
  noise + fixed correction  forecast scaled by each SKU-location's calibration
                            demand / forecast ratio; safety stock from noise only
  noise + rolling 13-week   forecast scaled by demand / forecast over the 13 weeks that
                            ended 3 weeks before the order (no look-ahead); noise only

Works from outputs/forecasts_2016h2_2017.csv, so it runs without the raw data:
    python bias_correction.py

Writes:
  outputs/bias_correction_error.csv    bias, WAPE, 3-week error and its noise part, per version
  outputs/bias_correction_replay.csv   2017 replay at every service target, per version
  outputs/bias_correction_log.txt      console output
  charts/07_bias_correction.png
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import norm  # noqa: E402

import charts  # noqa: E402
import inventory  # noqa: E402
from config import (CALIB_START, CHART_DIR, OUT_DIR, PROTECTION_WEEKS,  # noqa: E402
                    SERVICE_GRID, TARGET_SERVICE, TEST_START)
from forecast import METHODS  # noqa: E402

KEYS = ["store", "item"]
ROLLING_WEEKS = 13
SENSITIVITY_WEEKS = [8, 13, 26]
VERSIONS = ["weekly x sqrt(3)", "3-week error", "noise only",
            "noise + fixed correction", "noise + rolling 13-week"]


def window_errors(df, col, start, end):
    """Error summed over every run of 3 consecutive weeks in [start, end), per SKU-location."""
    part = df[(df.week_start >= start) & (df.week_start < end)].sort_values(KEYS + ["week_start"])
    e = part[col] - part.demand
    w = e.groupby([part.store, part.item]).transform(lambda s: s.rolling(PROTECTION_WEEKS).sum())
    return part.assign(e=e, w=w).dropna(subset=["w"])


def noise_sigma(df, col):
    """Std dev of the calibration 3-week error around its own average (bias removed)."""
    w = window_errors(df, col, CALIB_START, TEST_START)
    return w.groupby(KEYS)["w"].std(ddof=0).sort_index().to_numpy()


def fixed_correction(df, col):
    """Scale every forecast by that SKU-location's calibration demand / forecast."""
    calib = df[(df.week_start >= CALIB_START) & (df.week_start < TEST_START)]
    ratio = calib.groupby(KEYS).demand.sum() / calib.groupby(KEYS)[col].sum()
    return df[col] * df.set_index(KEYS).index.map(ratio).to_numpy()


def rolling_correction(df, col, weeks=ROLLING_WEEKS):
    """Scale each forecast by demand / forecast over the `weeks` weeks ending 3 weeks earlier.

    The forecasts file starts with the calibration half-year, so the first 7 calibration weeks
    have no corrected forecast; 2017 always has a full window. The shift of PROTECTION_WEEKS keeps the same no-look-ahead rule as the forecasts.
    """
    g = df.groupby(KEYS)
    lagged = lambda s: s.shift(PROTECTION_WEEKS).rolling(weeks, min_periods=4).sum()  # noqa: E731
    return df[col] * g.demand.transform(lagged) / g[col].transform(lagged)


def error_row(df, col, name, version):
    test = df[df.week_start >= TEST_START]
    calib = df[(df.week_start >= CALIB_START) & (df.week_start < TEST_START)].dropna(subset=[col])
    w = window_errors(df, col, TEST_START, "2100-01-01")
    by = w.groupby(KEYS)["w"]
    return {
        "method": name,
        "forecast": version,
        "calib_bias": calib[col].sum() / calib.demand.sum() - 1,
        "test_bias": test[col].sum() / test.demand.sum() - 1,
        "test_wape": (test[col] - test.demand).abs().sum() / test.demand.sum(),
        "test_3wk_error_units": by.apply(lambda s: np.sqrt((s ** 2).mean())).sum(),
        "test_3wk_noise_units": by.std(ddof=0).sum(),
    }


def replay(df, col, sigma, name, version):
    d, f = inventory._matrices(df, col)
    rows = []
    for sl in SERVICE_GRID:
        ss = norm.ppf(sl) * sigma
        sold, inv = inventory.simulate(d, f, ss)
        rows.append({
            "method": name,
            "version": version,
            "target_service": sl,
            "fill_rate": sold.sum() / d.sum(),
            "weeks_without_stockout": (sold >= d - 1e-9).mean(),
            "avg_inventory_units": inv.sum(axis=0).mean(),
            "safety_stock_units": ss.sum(),
        })
    return rows


def main():
    fc = pd.read_csv(OUT_DIR / "forecasts_2016h2_2017.csv", parse_dates=["week_start"])
    fc = fc.sort_values(KEYS + ["week_start"]).reset_index(drop=True)

    err_rows, rep_rows, sens_rows = [], [], []
    for col, name in METHODS.items():
        noise = noise_sigma(fc, col)
        fc["fc_fixed"] = fixed_correction(fc, col)
        fc["fc_rolling"] = rolling_correction(fc, col)

        err_rows += [error_row(fc, col, name, "as is"),
                     error_row(fc, "fc_fixed", name, "fixed correction"),
                     error_row(fc, "fc_rolling", name, "rolling 13-week correction")]

        for version, fcol, sigma in [
            ("weekly x sqrt(3)", col, inventory.protection_sigma(fc, col, "sqrt")),
            ("3-week error", col, inventory.protection_sigma(fc, col, "window")),
            ("noise only", col, noise),
            ("noise + fixed correction", "fc_fixed", noise),
            ("noise + rolling 13-week", "fc_rolling", noise),
        ]:
            rep_rows += replay(fc, fcol, sigma, name, version)

        for weeks in SENSITIVITY_WEEKS:
            fc["fc_sens"] = rolling_correction(fc, col, weeks)
            r = pd.DataFrame(replay(fc, "fc_sens", noise, name, f"rolling {weeks}-week"))
            test = fc[fc.week_start >= TEST_START]
            sens_rows.append({
                "method": name, "rolling_weeks": weeks,
                "test_bias": test.fc_sens.sum() / test.demand.sum() - 1,
                "test_wape": (test.fc_sens - test.demand).abs().sum() / test.demand.sum(),
                "in_stock_weeks_at_target": r[r.target_service == TARGET_SERVICE].weeks_without_stockout.iloc[0],
                "inventory_for_target": inventory.inventory_needed(r, name, TARGET_SERVICE),
            })

    err = pd.DataFrame(err_rows)
    rep = pd.DataFrame(rep_rows)
    sens = pd.DataFrame(sens_rows)

    lines = []
    out = lines.append
    pd.set_option("display.width", 200)
    out("Forecast error by version (500 SKU-locations; 3-week error and noise summed across them)")
    out(err.round(4).to_string(index=False))

    at = rep[rep.target_service == TARGET_SERVICE].set_index(["method", "version"])
    need = {(m, v): inventory.inventory_needed(rep[rep.version == v], m, TARGET_SERVICE)
            for m in METHODS.values() for v in VERSIONS}
    summary = pd.DataFrame({
        "in_stock_weeks_at_95_setting": at.weeks_without_stockout,
        "fill_rate_at_95_setting": at.fill_rate,
        "avg_units_at_95_setting": at.avg_inventory_units,
        "units_needed_for_95_in_stock": pd.Series(need),
    }).reindex([(m, v) for m in METHODS.values() for v in VERSIONS])
    out(f"\n2017 replay: result at the {TARGET_SERVICE:.0%} target setting, and units needed to "
        f"actually get {TARGET_SERVICE:.0%} stockout-free weeks (read off each curve; NaN = never reached)")
    out(summary.round(4).to_string())

    out("\nRolling correction window sensitivity (safety stock from noise only)")
    out(sens.round(4).to_string(index=False))

    text = "\n".join(lines)
    print(text)
    err.to_csv(OUT_DIR / "bias_correction_error.csv", index=False)
    rep.to_csv(OUT_DIR / "bias_correction_replay.csv", index=False)
    (OUT_DIR / "bias_correction_log.txt").write_text(text + "\n")
    CHART_DIR.mkdir(exist_ok=True)
    charts.bias_correction(summary.reset_index().rename(columns={"level_0": "method", "level_1": "version"}),
                           VERSIONS)
    print("\nOutputs written to outputs and charts")


if __name__ == "__main__":
    main()
