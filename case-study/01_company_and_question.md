# Chapter 1: The company and the question

## In one breath

A lemonade stand has to guess how many cups people will want next week. Guess too low and it runs out; guess too high and lemonade gets thrown away. The better the guess, the fewer extra cups it has to keep ready to never run out.

## The company

A consumer goods company selling 50 products through 10 of its own stores.

| | |
|---|---|
| History | Daily unit sales, January 2013 to December 2017 (913,000 rows) |
| Planning grain | Weekly demand per product per store: 500 item-stores |
| Volume | 10.7M units sold in 2017, about 206,000 a week |
| Replenishment | Each store orders once a week; the supplier delivers 2 weeks later |

Because an order placed today arrives in 2 weeks and the next order goes out a week after that, each order has to cover 3 weeks of demand.

## Who is asking

**Demand planning manager.** Owns the forecast and answers for it when shelves run empty or stock piles up.

Also in the room:

| Role | Owns | Why they care |
|---|---|---|
| Supply / replenishment planner | Weekly orders to the supplier | Turns the forecast into order quantities |
| Store operations | Shelves and customers | Feels every stockout |
| Finance | Working capital | Stock on hand is cash tied up |

**The question:** "How much stock do we really need per product per store, and is a better forecast worth paying for?"

## The decisions

1. **Which forecast method to run:** a simple 4-week average, last year's pattern for the same week, or a machine learning model (LightGBM).
2. **How much safety stock per item-store:** one flat weeks-of-cover rule for everything, or a number per item-store from its own forecast error.
3. **The order-up-to level each week,** so every order covers the next 3 weeks.
4. **How to keep the forecast honest:** what to watch over time, and when to step in.

## The KPIs that decide them

| KPI | Today (2017 replay) | What it tells the stakeholder |
|---|---|---|
| Forecast error (WAPE) | 11.1% moving average, 6.2% last year's pattern, **4.4% LightGBM** | How far off the guess is, weighted by volume |
| Bias | −0.3% / −3.7% / +1.0% | Whether a method keeps guessing low or high |
| In-stock weeks | target 95% | How often a shelf has stock all week |
| Units on hand needed for 95% | 199k / 145k / **136k** | The stock bill for each method. LightGBM needs 32% less than the moving average and 6% less than last year's pattern |
| Safety stock per item-store | 0.10 to 0.34 weeks of cover | Why one flat rule overstocks some items and starves others |
| Holding and ordering cost | to come (simulated, labelled) | The money behind the units |

## The analyst's question list

The case is worked through in this order. Status as of December 5, 2026.

| # | Question | Status | Where |
|---|---|---|---|
| 1 | Who is asking, and what do they decide? | Done | this file |
| 2 | What is in the data, and what is missing? (signs it is synthetic; sales treated as demand because stockouts aren't recorded; no prices or promotions) | Partly there: quality checks find no duplicates, gaps or negatives; gaps listed with a source for each | [`sql/01_quality_checks.sql`](../sql/01_quality_checks.sql), [Limits](../README.md#limits), [data plan](02_data_plan.md) |
| 3 | What happened? Trend, weekly and yearly pattern, store and item mix | Partly there: forecast vs actual for 2017 | [README](../README.md#forecast-accuracy) |
| 4 | Why does each method miss? | Partly there: the moving average lags seasonal turns; last year's pattern misses growth | [README](../README.md#result) |
| 5 | What will happen? | Done: three forecasts compared on 2017, never fitted on it. Next: ETS/ARIMA and whether each method beats a naive forecast | [README](../README.md#forecast-accuracy) |
| 6 | What should we do? | Done: safety stock per item-store from measured error. Next: one warehouse vs 10 stores, order frequency, an S&OP plan with a capacity limit | [README](../README.md#result), [`outputs/sku_location_policy.csv`](../outputs/sku_location_policy.csv) |
| 7 | What failed, and the repair | Done: the textbook √3 shortcut understates 3-week error by up to 51%; a fixed bias correction made things worse | [README](../README.md#sizing-safety-stock-over-the-full-3-week-window), [bias](../README.md#taking-bias-out-of-safety-stock) |
| 8 | How to roll it out and monitor it | To do | |
| 9 | How would a startup and a big company each do this? | To do | |
| 10 | What does the stakeholder look at every week? | To do | |

## How this case is told

- The company is generic. The data is the public Kaggle store-item demand dataset ([source](../data/README.md)); the company described here is a way to frame it.
- Numbers come from the committed outputs ([`outputs/summary.csv`](../outputs/summary.csv), [`outputs/forecast_accuracy.csv`](../outputs/forecast_accuracy.csv), [`outputs/forecasts_2016h2_2017.csv`](../outputs/forecasts_2016h2_2017.csv)).
- Where later chapters need data the dataset doesn't have (prices, promotions, holding cost, capacity), it will be generated by a script in `data/simulated/` and labelled "simulated" on every table and chart.
