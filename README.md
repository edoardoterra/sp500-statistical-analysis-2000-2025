# The S&P 500 since 2000: seven things its days say about risk

How long does it take to break even after buying at the top? How often do "impossible" days happen? Does yesterday say anything about today? Seven questions, one chart each, answered with every daily close since January 2000.

**[Read the report →](https://edoardoterra.github.io/sp500-statistical-analysis-2000-2025/)**

## It updates itself

Every weekday, after the New York close, a workflow downloads the closes, runs the tests, writes the report and publishes it. Every sentence that contains a number is written by the code, so the text always matches the data.

Closes come from Yahoo Finance and are checked against FRED, the database of the Federal Reserve of St. Louis. If the two disagree, or the data are more than a week old, nothing is published and an issue opens here. If Yahoo does not answer, FRED covers the last ten years and the open-source package [skfolio](https://github.com/skfolio/skfolio) the years before.

```
pip install -r requirements.txt
python build.py
python -m pytest
```

The closes are not stored here, because index prices belong to S&P Dow Jones Indices.

## What changed from the first version

- The first version announced 2000 to 2025, but its data stopped in November 2019, after about 5,000 days. It left out the crash of 2020 and the fall of 2022.
- Yearly returns now run from the last close of one year to the last close of the next. Before, they started from the first close of the same year: 2009 showed +19.7% instead of +23.5%.
- Anyone can run it again. Before, only an exported page was here.

## Tests

`python -m pytest` checks the yearly returns against known figures, the dates of the great falls, and that old or doubtful data stop the update.

## Disclaimer

This is a personal project. The views, code, and opinions expressed here are my own and do not represent those of my current or past employers. It is not investment advice.

Made by **Edoardo Terra** · [edoardoterra.com](https://edoardoterra.com) · [LinkedIn](https://www.linkedin.com/in/edoardo-t-893473178)
