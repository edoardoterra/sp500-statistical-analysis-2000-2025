# The S&P 500, 2000–2025: a statistical portrait

**Twenty-five years of the world's most watched index, in numbers.**
How are daily returns distributed? When did the trend turn? How deep did the drawdowns go, and how did risk and risk-adjusted return move through time? This notebook answers each question with one chart.

**[Open the report →](https://edoardoterra.github.io/sp500-statistical-analysis-2000-2025/analysis%20SP500.html)**

## What's inside

| Chart | What it tells you |
|---|---|
| **Distribution of daily returns** | The spread of daily gains and losses: the index's risk/return profile, with $r_t = P_t / P_{t-1} - 1$ |
| **Price with 20- and 50-day moving averages** | Short- and medium-term trend and momentum |
| **Cumulative return** | What one unit invested in 2000 became over time |
| **Drawdown from historical peaks** | How far the index fell from each previous high, and how long it took to recover |
| **30-day rolling volatility** | How risk rises and falls through time, with $\sigma_t = \mathrm{std}(r_{t-29}, \dots, r_t)$ |
| **Histogram of 5-day rolling volatility** | How often calm and stressed weeks occur |
| **30-day rolling Sharpe ratio** | Return per unit of risk, window by window |
| **Autocorrelation of daily returns** | Whether today's return says anything about tomorrow's |

## Files

| File | Content |
|---|---|
| `analysis SP500.html` | Exported Jupyter notebook with code, charts and results on a single page |

The underlying daily price data for 2000–2025 is not included in the repository.

## Built with

Python · pandas · NumPy · matplotlib · Jupyter

## Disclaimer

This is a personal project. The views, code, and opinions expressed here are my own and do not represent those of my current or past employers.

---

Made by **Edoardo Terra** · [edoardoterra.com](https://edoardoterra.com) · [LinkedIn](https://www.linkedin.com/in/edoardo-t-893473178) · [More projects](https://github.com/edoardoterra)
