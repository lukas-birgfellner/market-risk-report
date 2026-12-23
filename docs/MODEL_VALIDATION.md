# Model validation report

| | |
|---|---|
| **Models** | One-day Value at Risk (99 %) and Expected Shortfall (97.5 %) |
| **Data** | European Central Bank, 6 September 2004 to 21 December 2026, 5,700 business days |
| **Test period** | 16 August 2006 to 21 December 2026, 5,199 daily forecasts |
| **Result** | Filtered historical simulation is suitable for this report, with four findings (section 6) |

Every table can be reproduced with `python -m riskreport.validation`.

## 1. The question

The report says every day: "With 99 % probability the portfolio loses no more than X on the next business day."
This document checks whether that sentence would have been true in the past, and where it would not.

## 2. Candidates and test method

| Model | Idea |
|---|---|
| Historical simulation | The last 500 daily results count equally. |
| Normal distribution with EWMA | Volatility reacts quickly to new data (decay 0.94), results follow a normal distribution. |
| Filtered historical simulation | The last 500 daily results are rescaled from the volatility of their day to today's volatility. |

- **No look-ahead.** Each forecast uses data up to the day before. A test changes the future and checks that no earlier forecast moves.
- **Right number of exceptions?** Kupiec test. An exception is a day with a loss above the VaR.
- **Evenly spread exceptions?** Christoffersen test. Clusters mean that the model reacts too slowly.
- **Expected Shortfall high enough?** Test after McNeil and Frey: on days above the VaR, the average loss should match the Expected Shortfall.
- A p-value below 0.05 counts as failed. The models were tested on seven portfolios, because a model that only works for one portfolio is luck.

## 3. Results for the Value at Risk

Sample portfolio, 99 %, all 5,199 days:

| Model | Exceptions | Expected | Kupiec p | Christoffersen p | Result |
|---|---:|---:|---:|---:|---|
| Historical simulation | 74 | 52 | 0.004 | <0.001 | failed |
| Normal distribution with EWMA | 77 | 52 | 0.001 | 0.033 | failed |
| **Filtered historical simulation** | 63 | 52 | 0.137 | 0.794 | passed |

How many of the seven portfolios pass both tests:

| Model | 99 % | 97.5 % | 95 % |
|---|---:|---:|---:|
| Historical simulation | 0 of 7 | 0 of 7 | 0 of 7 |
| Normal distribution with EWMA | 1 of 7 | 4 of 7 | 5 of 7 |
| **Filtered historical simulation** | 7 of 7 | 6 of 7 | 4 of 7 |

The chosen model at 99 %, portfolio by portfolio:

| Portfolio | Exceptions | Expected | Ratio | Kupiec p | Christoffersen p |
|---|---:|---:|---:|---:|---:|
| Sample portfolio | 63 | 52 | 1.21 | 0.137 | 0.794 |
| Bonds only | 61 | 52 | 1.17 | 0.222 | 0.206 |
| Currencies only | 62 | 52 | 1.19 | 0.176 | 0.221 |
| 10-year bond only | 63 | 52 | 1.21 | 0.137 | 0.794 |
| US dollar only | 54 | 52 | 1.04 | 0.781 | 0.593 |
| Swiss franc loan | 64 | 52 | 1.23 | 0.106 | 0.816 |
| Equal amounts | 65 | 52 | 1.25 | 0.081 | 0.839 |

Exceptions in three sub-periods, sample portfolio, 99 % (✕ = fails at least one test):

| Period | Days | Historical | EWMA | **Filtered** | Expected |
|---|---:|---:|---:|---:|---:|
| 2006 to 2012 | 1,634 | 31 ✕ | 17 | 16 | 16 |
| 2013 to 2019 | 1,782 | 19 ✕ | 34 ✕ | 24 | 18 |
| 2020 to 2026 | 1,783 | 24 ✕ | 26 | 23 | 18 |

## 4. Results for the Expected Shortfall

Filtered historical simulation, 97.5 %:

| Portfolio | Days above VaR | Average loss ÷ ES | p-value |
|---|---:|---:|---:|
| Sample portfolio | 132 | 1.02 | 0.188 |
| Bonds only | 136 | 1.00 | 0.433 |
| Currencies only | 123 | 1.03 | 0.093 |
| 10-year bond only | 137 | 1.00 | 0.459 |
| US dollar only | 134 | 1.01 | 0.370 |
| Swiss franc loan | 138 | 1.65 | 0.083 |
| Equal amounts | 138 | 1.01 | 0.258 |

A ratio of 1.00 means that losses beyond the VaR were as large as forecast. A small p-value would mean that the Expected Shortfall is too low.

## 5. The day no model saw coming

The Swiss franc loan stands out with a ratio of 1.65. One single day causes it: on 15 January 2015 the Swiss National Bank gave up its minimum exchange rate. The loss was about **100 times** the Expected Shortfall of the day before. Without that day the ratio is 0.93.

The exchange rate had hardly moved for three years, so every model based on recent data reported almost no risk. The danger was not in the data, it was in the policy of the central bank. No statistical test repairs this. It is the reason why the report has stress tests with their own limit.

## 6. Findings

| No. | Weight | Finding | Consequence |
|---|---|---|---|
| 1 | medium | **The VaR leans low.** At 99 % the chosen model has more exceptions than expected for all seven portfolios (ratio 1.04 to 1.25). No single test fails, but the direction is always the same. | Use an add-on where capital depends on the figure. In this sample 2 to 9 % would have been enough, depending on the portfolio. |
| 2 | medium | **Choice and test share the same data.** The model was selected on 21 December 2026 with the data it is judged on, so the results are too friendly. | The report counts the days since that date separately. Only they are a genuine test. |
| 3 | low | **Some clustering below 99 %.** For the sample portfolio the independence test fails at 97.5 % (p = 0.026) and 95 % (p = 0.041). | Accepted, because the limit uses the 99 % VaR. |
| 4 | known limit | **Not covered:** interest income, roll-down, credit spreads, equities, liquidity and holding periods longer than one day. | Stated on the report. |

## 7. Decision and monitoring

Filtered historical simulation is used. The two alternatives failed at 99 % for the sample portfolio.

- **5 to 9 exceptions in 250 days** (yellow zone of the Basel traffic light): review the model and the add-on.
- **10 or more** (red zone): the model must not be used without a correction.
- The conclusions of this document are part of the test suite. If new data change them, the weekly test run fails and the document has to be updated.

## References

- Kupiec, P. (1995): Techniques for Verifying the Accuracy of Risk Measurement Models. Journal of Derivatives 3(2).
- Christoffersen, P. (1998): Evaluating Interval Forecasts. International Economic Review 39(4).
- Hull, J. and White, A. (1998): Incorporating Volatility Updating into the Historical Simulation Method for Value-at-Risk. Journal of Risk 1(1).
- McNeil, A. and Frey, R. (2000): Estimation of Tail-Related Risk Measures for Heteroscedastic Financial Time Series. Journal of Empirical Finance 7.
- Basel Committee on Banking Supervision: Minimum capital requirements for market risk, chapters MAR32 and MAR99 (backtesting and traffic light).
