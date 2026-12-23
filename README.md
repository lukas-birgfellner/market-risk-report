# Market risk report

[![Tests](https://github.com/lukas-birgfellner/market-risk-report/actions/workflows/tests.yml/badge.svg)](https://github.com/lukas-birgfellner/market-risk-report/actions/workflows/tests.yml)
[![Daily report](https://github.com/lukas-birgfellner/market-risk-report/actions/workflows/daily-report.yml/badge.svg)](https://github.com/lukas-birgfellner/market-risk-report/actions/workflows/daily-report.yml)

**How much can a €100 million portfolio lose tomorrow?** Every business day this project downloads interest rates and exchange rates from the European Central Bank, checks the data, calculates the risk, compares it with limits and publishes a report in English and German.

### [Open the live report](https://lukas-birgfellner.github.io/market-risk-report/)

[![Screenshot of the report](docs/screenshot.png)](https://lukas-birgfellner.github.io/market-risk-report/)

## Questions the report answers

| Question | Answer in the report |
|---|---|
| How much can we lose tomorrow? | Value at Risk (99 %) and Expected Shortfall (97.5 %) |
| Are we within the limits? | Six limits, amber from 80 %, red above 100 % |
| Which position carries the risk? | Contributions that add up to the total |
| What would a crisis cost? | Six past crises, six defined shocks, the worst periods since 2004, and a reverse stress test |
| Can we trust the model? | 5,199 daily forecasts compared with what really happened |
| Can we trust the data? | Seven checks before any figure is calculated |

## Three results worth a look

1. **The simplest model fails.** Plain historical simulation had 74 days with a larger loss than forecast instead of 52, and those days came in clusters. The model used here passes both tests but leans slightly low. Details are in the [model validation report](docs/MODEL_VALIDATION.md).
2. **A Swiss franc loan can lower the Value at Risk and still be dangerous.** On ordinary days it offsets part of the bond risk. In the franc shock of January 2015 the same loan would have cost 19 % of its value within two days. The page lets you try this.
3. **The stress limit has a blind spot.** In the worst 250 business days since 2004 the portfolio would have lost more than the limit allows, because the limit only covers the named scenarios. The report says so itself.

## How it works

```
ECB download  →  data checks  →  revaluation of every position  →  risk, limits, stress tests  →  web page
                     │
                     └─ check failed: the run stops, the last good report stays online
```

| Part | Task |
|---|---|
| `riskreport/data.py` | Download and reading of the ECB data |
| `riskreport/quality.py` | Data checks: gaps, unit errors, old or frozen values, jumps, revisions |
| `riskreport/portfolio.py` | Positions and their revaluation |
| `riskreport/models.py` | Three VaR models and the Expected Shortfall |
| `riskreport/backtest.py` | Kupiec, Christoffersen, McNeil and Frey, Basel traffic light |
| `riskreport/stress.py`, `limits.py` | Scenarios, reverse stress test, limits |
| `riskreport/report.py` | Figures, rule-based text, web page |
| `config/portfolio.json` | Portfolio, limits and scenarios, can be changed without touching the code |

## Run it yourself

```
pip install -e ".[dev]"
python -m riskreport              # download, check, write the report to site/
python -m riskreport --offline    # the same with the stored data
python -m pytest                  # tests
python -m riskreport.validation   # tables of the model validation
```

Then open `site/index.html`. The browser recalculates the risk when you move the sliders. A separate test makes sure that Python and the browser return the same figures.

## Limits of this project

- Portfolio and limits are fictitious. The market data are real.
- Interest income, credit spreads, equities, liquidity and holding periods longer than one day are not covered.
- This is a demonstration, not investment advice and not a certified risk system.

## Data and licence

Source of the market data: European Central Bank, [ECB Data Portal](https://data.ecb.europa.eu/), available there free of charge. See [data/README.md](data/README.md) for series and changes. The code is available under the [MIT licence](LICENSE).

Built with AI support (Claude Code).

---

## Auf Deutsch

**Wie viel kann ein Portfolio mit 100 Mio. € morgen verlieren?** Das Projekt lädt jeden Werktag Zinsen und Wechselkurse der EZB, prüft die Daten, berechnet das Risiko, vergleicht es mit den Limits und veröffentlicht einen Bericht auf Deutsch und Englisch.

- **Kennzahlen:** Value at Risk, Expected Shortfall, Zinsrisiko, Beitrag jeder Position
- **Stresstests:** sechs frühere Krisen, sechs festgelegte Schocks, die schlimmsten Zeiträume seit 2004 und die umgekehrte Frage, was zu 10 % Verlust führt
- **Modellprüfung:** 5.199 Tagesprognosen im Vergleich mit dem, was wirklich passiert ist
- **Datenprüfung:** Fällt eine Prüfung durch, erscheint kein neuer Bericht

[Zum Bericht](https://lukas-birgfellner.github.io/market-risk-report/?lang=de)
