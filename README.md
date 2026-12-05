# Demand Forecasting & Safety Stock Optimization

**How much inventory does a better forecast actually save?** This project forecasts weekly demand for 500 SKU-locations, sets safety stock from each one's measured forecast error, and replays a full year of real demand to see what each forecast method costs in stock and stockouts.

![Project summary chart](assets/social-preview.png)

`Python` `SQL (DuckDB)` `LightGBM` `pandas` `SciPy` `matplotlib`

## Case map

The project is written up as a company case: a consumer goods company selling 50 products in 10 stores, whose demand planning manager asks how much stock each product needs in each store, and whether a better forecast is worth it ([chapter 1](case-study/01_company_and_question.md)).

| # | Chapter | Status | Result so far |
|---|---|---|---|
| 1 | Company and question | Done | Demand planning manager: which forecast, how much safety stock per item-store, what to watch |
| 2 | Data audit | Partly there | No duplicates, gaps or negatives; sales stand in for demand. [Data plan](case-study/02_data_plan.md): prices, promotions, stockouts and costs simulated (M5 optional as a real price reference) |
| 3 | What happened | Partly there | 2017 forecast vs actual; seasonality breakdown to come |
| 4 | Why | Partly there | Moving average lags the seasons; last year's pattern misses growth |
| 5 | What will happen | Done | WAPE 11.1% / 6.2% / 4.4% (moving average / last year / LightGBM) |
| 6 | What to do | Done | LightGBM needs 32% less stock than the moving average for 95% in-stock weeks |
| 7 | What failed | Done | √3 shortcut understates 3-week error by up to 51%; fixed bias correction backfires |
| 8 | Rollout and monitoring | To do | |
| 9 | Startup vs big company | To do | |
| 10 | Dashboard and summary | To do | |

---

## Result

To stay in stock in **95% of weeks** across all 500 SKU-locations in 2017:

| Forecast method | Forecast error (WAPE) | Avg. units on hand needed | vs. LightGBM |
|---|---|---|---|
| 4-week moving average | 11.1% | ~199,000 | LightGBM needs **32% less** |
| Same week last year | 6.2% | ~145,000 | LightGBM needs **6% less** |
| **LightGBM** | **4.4%** | **~136,000** | — |

![In-stock weeks vs inventory](charts/04_service_vs_inventory.png)

**What this means for a planner**
1. **Drop the moving average.** It lags every seasonal turn. It over-forecast the late-2016 decline by 7%, then lagged the 2017 ramp. It needed 37–46% more stock than the other two methods for the same service.
2. **Last year's pattern does most of the work.** "Same week last year" alone gets within 6% of the best result. Most of what LightGBM adds is correcting for growth: last year's numbers ran **3.7% short** on 2017 demand, while LightGBM's bias was +1.0%.
3. **Set safety stock per SKU-location from its own measured error instead of a flat weeks-of-cover rule.** The safety stock each SKU-location actually needs ranges from 0.10 to 0.34 weeks of cover, more than 3x apart, so a single cover rule overstocks some and starves others. The per-SKU parameters are in [`outputs/sku_location_policy.csv`](outputs/sku_location_policy.csv).

---

## The setup

| | |
|---|---|
| **Data** | 913,000 daily sales rows: 50 items × 10 stores, 2013–2017 ([source](data/README.md)) |
| **Planning grain** | Weekly demand per SKU-location (500 series) |
| **Replenishment policy** | Weekly review, 2-week supplier lead time, order-up-to level |
| **Order-up-to level** | Forecast for the next 3 weeks + safety stock |
| **Safety stock** | z × weekly forecast error (RMSE) × √3, tested against the measured 3-week error [below](#sizing-safety-stock-over-the-full-3-week-window) |
| **Backtest** | Errors measured on Jul–Dec 2016 set safety stock; 2017 is replayed week by week and never used for fitting |

**No look-ahead.** An order placed today has to cover the next 3 weeks. So every forecast, baseline or model, only uses demand from 3 or more weeks back. This is enforced in SQL ([`sql/03_features.sql`](sql/03_features.sql)).

**The replay.** For each week of 2017, real demand hits the shelf. Anything not in stock is a lost sale. Then the next order is placed against the order-up-to level. I ran this at 11 service targets per method to trace the trade-off curve above.

---

## Forecast accuracy

![Forecast vs actual](charts/02_forecast_vs_actual_2017.png)

![Forecast error](charts/03_forecast_error.png)

WAPE = total absolute error ÷ total actual demand, so high-volume SKUs carry more weight.

| Method | 2016 H2 (calibration) WAPE | 2017 (test) WAPE | 2017 bias |
|---|---|---|---|
| 4-week moving average | 11.5% | 11.1% | −0.3% |
| Same week last year | 9.0% | 6.2% | −3.7% |
| LightGBM | 4.7% | 4.4% | +1.0% |

The model leans almost entirely on last year's demand for that week and its neighbors, using recent weeks to adjust the level:

![Feature importance](charts/05_feature_importance.png)

---

## Sizing safety stock over the full 3-week window

At the same 95% target setting, the moving average delivered only **90%** stockout-free weeks while holding **28% more stock** than LightGBM, which delivered **97%**.

The textbook formula takes the weekly error and multiplies it by √3 to cover the 3-week protection window. That only holds if errors are unbiased and independent from week to week. To test it, I measured the forecast error summed over every 3-week window in the calibration half-year and set safety stock from that instead ([`protection_window.py`](protection_window.py)).

| Method | Measured 3-week error vs. weekly × √3 | Week-to-week error correlation | Share of 3-week error that is bias |
|---|---|---|---|
| 4-week moving average | 51% larger | 0.65 | 36% |
| Same week last year | 47% larger | −0.02 | 84% |
| LightGBM | 11% larger | 0.05 | 27% |

The formula falls short for two different reasons:
- **Moving average:** its errors stick. When it is wrong one week, it is usually wrong the next week in the same direction.
- **Same week last year:** its errors are independent week to week, but it runs short almost every week because demand grew. A steady bias adds up in full over 3 weeks, while √3 assumes errors partly cancel.

LightGBM's errors are close to independent and unbiased, so the textbook formula is nearly right for it.

![Target vs delivered in-stock weeks](charts/06_protection_window.png)

**2017 replay at the 95% setting**

| Method | Weekly error × √3: in-stock weeks / avg. units | Measured 3-week error: in-stock weeks / avg. units |
|---|---|---|
| 4-week moving average | 90.4% / ~183,000 | 98.5% / ~222,000 |
| Same week last year | 94.9% / ~145,000 | 98.8% / ~173,000 |
| LightGBM | 97.5% / ~143,000 | 97.8% / ~147,000 |

- The moving average no longer falls short of its target. It now overshoots, because the calibration half-year carried more bias (+7.2%) than 2017 did (−0.3%), and this measure counts bias as error. Same for last year's pattern (−8.2% in calibration, −3.7% in 2017).
- The stock needed to reach 95% stockout-free weeks barely moves: 199k → 201k for the moving average, 145k → 149k for last year, 136k → 138k for LightGBM. The comparison in the Result section holds under both sizings.
- **For a planner:** with a simple forecast, size safety stock from the error over the full lead time plus review period, and track its bias separately, since bias is the part a growth or level correction can remove. With an unbiased model the √3 shortcut is close enough.

---

## Taking bias out of safety stock

Bias was 36% of the moving average's 3-week error and 84% of last year's pattern. Safety stock is meant to cover noise, and bias is meant to be fixed in the forecast. So I split the 3-week error into its average (bias) and the spread around that average (noise), and replayed 2017 three more ways ([`bias_correction.py`](bias_correction.py)):

- **Noise only:** safety stock from the noise; forecast left as is.
- **Fixed correction:** each SKU-location's forecast scaled by its calibration demand ÷ forecast; safety stock from the noise.
- **Rolling 13-week correction:** each forecast scaled by demand ÷ forecast over the 13 weeks that ended 3 weeks before the order (same no-look-ahead rule as the forecasts); safety stock from the noise.

![Taking bias out of safety stock](charts/07_bias_correction.png)

| Method | Noise only: in-stock weeks at 95% setting | Fixed correction: 2017 bias / in-stock weeks | Rolling 13-week: 2017 bias / WAPE | Units needed for 95% in-stock: as is → rolling 13-week |
|---|---|---|---|---|
| 4-week moving average | 94.6% | −7.0% / 80.8% | +1.6% / 12.3% | ~199,000 → ~236,000 |
| Same week last year | 81.9% | +4.9% / 99.1% | +0.5% / 5.9% | ~145,000 → ~149,000 |
| LightGBM | 97.2% | +2.1% / 98.0% | +0.3% / 4.6% | ~136,000 → ~142,000 |

What happened:
- **Noise-only sizing works only if the bias has gone away.** The moving average's calibration bias (+7.2%) came from lagging the late-2016 decline and was gone in 2017 (−0.3%), so noise-only sizing landed closest to target of any sizing, 94.6%. Last year's pattern kept running short in 2017 (−3.7%), so the same sizing fell to 81.9% and never reached 95% even at the 99.5% setting.
- **A fixed correction applies last half-year's bias to this year.** It turned the moving average's −0.3% into −7.0% (80.8% in-stock weeks) and over-corrected last year's pattern to +4.9%. The stock needed for 95% did not go down (moving average 199k → 199k, last year's pattern 145k → 149k).
- **A rolling correction removes the bias and still costs stock.** For last year's pattern it took 2017 bias from −3.7% to +0.5% and WAPE from 6.2% to 5.9%, and cut the 3-week error by 14%. Its noise rose 19%, though: the 13-week ratio moves with recent demand swings, and the same ratio applies to all 3 weeks of the order. Stock needed for 95% went from 145k to 149k. With 8 or 26 weeks the result is the same (149k–151k); the moving average and LightGBM get worse under every window.

The stock a method needs tracks its noise. A steady bias is cheap once safety stock is sized for it, because the order-up-to level ends up in the same place whether the extra units come from the forecast or from safety stock. LightGBM's 3-week noise in 2017 was 20.5k units against 23.6k for last year's pattern and 72.6k for the moving average, and the stock each needs ranks the same way.

**For a planner:**
1. Take bias out of safety stock only after it is out of the forecast, and check it on recent weeks. Otherwise keep sizing from the full 3-week error; on this data that needs 1%–3% more stock than the textbook formula for the same in-stock weeks, and it protects against a bias that persists.
2. A blanket ratio correction did not save stock here. Growth belongs in the forecast model itself: LightGBM already handles it (+1.0% bias, lowest noise) and needs the least stock under every sizing tested.

---

## Limits

- **The data is very clean.** It has no stockouts, promotions, missing days or new items, so at the 95% target all three methods reach fill rates above 99%. Real-world errors and stockouts will be higher. **Read the gap between methods as the result; absolute levels on real data will be higher.**
- Recorded sales are treated as true demand. In real data, sales during stockouts understate demand.
- No minimum order quantities, case packs, shelf capacity or lead-time variability. Each would add stock on top of these numbers.
- Safety stock assumes roughly normal errors and is set per SKU-location, not optimized jointly across the network.
- The measured 3-week error comes from 24 overlapping windows per SKU-location (one half-year), so each estimate is noisy. A full year of calibration would steady it.

---

## Run it

```bash
pip install -r requirements.txt
# put train.csv in data/raw/ (see data/README.md)
python run_all.py
```

Runs in about 10 seconds and rebuilds every number and chart here. The full console output is in [`outputs/run_log.txt`](outputs/run_log.txt).

The 3-week window test runs from the committed forecasts, so it works without the raw data:

```bash
python protection_window.py
```

Its console output is in [`outputs/protection_window_log.txt`](outputs/protection_window_log.txt). The bias test works the same way:

```bash
python bias_correction.py
```

Its console output is in [`outputs/bias_correction_log.txt`](outputs/bias_correction_log.txt).

```
sql/
  01_quality_checks.sql      duplicates, gaps, negative sales (all zero)
  02_weekly_demand.sql       daily -> weekly per SKU-location
  03_features.sql            lag and rolling features via window functions
src/
  data.py                    loads CSV into DuckDB, runs the SQL
  forecast.py                baselines + LightGBM, WAPE / bias
  inventory.py               safety stock, order-up-to policy, week-by-week replay
  charts.py
protection_window.py         safety stock from the measured 3-week error vs weekly error x sqrt(3)
bias_correction.py           safety stock from noise only, with and without a bias correction on the forecast
outputs/
  summary.csv                headline numbers
  forecast_accuracy.csv
  service_vs_inventory.csv   fill rate, in-stock weeks, inventory at each service target
  sku_location_policy.csv    forecast, error, safety stock, order-up-to level per SKU-location
  forecasts_2016h2_2017.csv  every weekly forecast vs actual
  protection_window_error.csv   measured 3-week error, error correlation and bias share per method
  protection_window_replay.csv  2017 replay at every target, both safety stock sizings
  bias_correction_error.csv     2017 bias, WAPE, 3-week error and its noise part per forecast version
  bias_correction_replay.csv    2017 replay at every target for all five versions
```
