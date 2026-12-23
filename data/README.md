# Market data

`ecb_market_data.csv` holds one row per business day since 6 September 2004.

| Column | Content | ECB series |
|---|---|---|
| `2Y`, `5Y`, `10Y`, `30Y` | Spot rates of euro area government bonds rated AAA, percent per year, continuously compounded | `YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y` and so on |
| `USD`, `CHF`, `GBP`, `JPY` | Euro foreign exchange reference rates, foreign currency per euro | `EXR.D.USD.EUR.SP00.A` and so on |

**Source: European Central Bank, [ECB Data Portal](https://data.ecb.europa.eu/).** The data are available there free of charge. The MIT licence of this repository covers the code, not the data.

**Changes made here:** values are unchanged. Only days on which the ECB published both the yield curve and the exchange rates are kept. All returns, risk figures and scenarios in this project are own calculations and not ECB figures.

The scheduled run stores a new version once a week. Every run compares the download with the stored version and reports values that the ECB has revised.
