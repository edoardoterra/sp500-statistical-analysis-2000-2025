"""Builds index.html, the report on the S&P 500 since 2000.

    pip install -r requirements.txt
    python build.py            # uses the freshest data it can reach
    python build.py --strict   # stops if the data are old or two sources disagree; the daily workflow runs this

Daily closes come from Yahoo Finance and are checked against FRED, the database of the Federal Reserve of St. Louis.
If Yahoo does not answer, FRED covers the last ten years and the open-source package skfolio the years before.
"""
from __future__ import annotations
import html, io, pathlib, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np, pandas as pd
from scipy import stats

HERE, START, YEAR = pathlib.Path(__file__).parent, "1999-12-31", 252
INK, SOFT, GRID, RED, BLUE = "#14171c", "#6a7280", "#e3e6ea", "#e2401c", "#1f5fbf"
plt.rcParams.update({"svg.fonttype": "none", "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"], "font.size": 12, "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
                     "axes.edgecolor": GRID, "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "axes.axisbelow": True, "xtick.color": SOFT, "ytick.color": SOFT, "ytick.major.size": 0, "xtick.major.size": 0, "text.color": INK, "axes.labelcolor": SOFT})


# ---------------------------------------------------------------- data
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=SP500"


def tidy(s: pd.Series) -> pd.Series:
    s = pd.to_numeric(s, errors="coerce"); s.index = pd.to_datetime(s.index); s.index = (s.index.tz_localize(None) if s.index.tz is not None else s.index).normalize(); s = s.dropna(); return s[~s.index.duplicated(keep="last")].sort_index()


def finished(s: pd.Series, now=None) -> pd.Series:
    """Leaves out today's close while the New York market is still open."""
    now = now or pd.Timestamp.now(tz="America/New_York"); today = now.tz_localize(None).normalize()
    return s[s.index < today] if now.hour * 60 + now.minute < 16 * 60 + 20 else s


def yahoo() -> pd.Series:
    import yfinance; return finished(tidy(yfinance.Ticker("^GSPC").history(start=START, auto_adjust=False)["Close"]))


def fred() -> pd.Series:
    d = pd.read_csv(FRED, na_values="."); return tidy(d.set_index(d.columns[0]).iloc[:, 0])


def package() -> pd.Series:
    from skfolio.datasets import load_sp500_index; return tidy(load_sp500_index().iloc[:, 0])


def merge(parts: list[pd.Series]) -> pd.Series:
    """Earlier parts win where dates overlap. A gap of more than ten days means that a stretch is missing."""
    s = pd.concat(parts); s = s[~s.index.duplicated(keep="first")].sort_index(); gaps = s.index.to_series().diff().dt.days
    if (gaps > 10).any(): raise ValueError(f"The data stop on {s.index[gaps.values.argmax() - 1]:%d %B %Y} and start again {int(gaps.max())} days later.")
    return s


def agree(a: pd.Series, b: pd.Series) -> bool:
    """Two sources agree when at least 99 closes in 100 differ by less than 0.1%."""
    both = pd.concat([a, b], axis=1, join="inner").dropna(); return len(both) > 200 and float(((both.iloc[:, 0] / both.iloc[:, 1] - 1).abs() < 0.001).mean()) >= 0.99


def load(strict=False) -> tuple[pd.Series, list[str]]:
    got, errors = {}, []
    for name, f in {"Yahoo Finance": yahoo, "FRED": fred, "skfolio": package}.items():
        try: got[name] = f().loc[START:]
        except Exception as e: errors.append(f"{name}: {type(e).__name__}")
    first = got.get("Yahoo Finance")
    if first is not None and len(first) and first.index[0] <= pd.Timestamp("2000-01-10"): parts, used = [first], ["Yahoo Finance"]
    else: used = [k for k in ("FRED", "skfolio") if k in got]; parts = [got[k] for k in used]
    if not parts: raise SystemExit("No source answered. " + ", ".join(errors))
    checked = "Yahoo Finance" in used and "FRED" in got and agree(first, got["FRED"]); p = merge(parts); age = (pd.Timestamp.now().normalize() - p.index[-1]).days
    if strict and "Yahoo Finance" in used and "FRED" in got and not checked: raise SystemExit("Yahoo Finance and FRED disagree. Nothing was written.")
    if strict and age > 7: raise SystemExit(f"The last close is {age} days old. Nothing was written. {', '.join(errors)}")
    return p, [" and ".join(used) + (", checked against FRED" if checked else "")]


# ---------------------------------------------------------------- figures
def yearly_returns(p: pd.Series) -> pd.Series:
    """From the last close of one year to the last close of the next. A first year with a single close is only the starting point."""
    last = p.groupby(p.index.year).last(); prev = last.shift(1); prev.iloc[0] = p.iloc[0]; y = last / prev - 1
    return y.iloc[1:] if (p.index.year == p.index[0].year).sum() == 1 else y


def drawdown(p: pd.Series) -> pd.Series:
    return p / p.cummax() - 1


def falls(p: pd.Series, least=0.19) -> list[dict]:
    """Every fall of about a fifth or more: peak, bottom, day the peak was reached again (None if not yet), depth."""
    out, peak, low = [], p.index[0], p.index[0]
    for day, v in p.items():
        if v >= p[peak]:
            if p[low] / p[peak] - 1 <= -least: out.append({"peak": peak, "low": low, "back": day, "depth": p[low] / p[peak] - 1})
            peak = low = day
        elif v < p[low]: low = day
    if p[low] / p[peak] - 1 <= -least: out.append({"peak": peak, "low": low, "back": None, "depth": p[low] / p[peak] - 1})
    return out


def facts(p: pd.Series) -> dict:
    r = p.pct_change().dropna(); z = (r - r.mean()) / r.std(); n = len(r); best, worst = r.nlargest(10), r.nsmallest(10)
    acf = lambda x, k: float(np.corrcoef(x[:-k], x[k:])[0, 1]); lags = range(1, 61)
    near = sum(any(abs((d - w).days) <= 14 for w in worst.index) for d in best.index)
    return {"r": r, "n": n, "years": (p.index[-1] - p.index[0]).days / 365.25, "growth": p.iloc[-1] / p.iloc[0], "vol": r.std() * YEAR ** 0.5, "far": int((z.abs() > 4).sum()), "expected": 2 * stats.norm.sf(4) * n, "kurt": float(stats.kurtosis(r)),
            "acf": [acf(r.values, k) for k in lags], "acf_abs": [acf(r.abs().values, k) for k in lags], "band": 1.96 / n ** 0.5, "without": float((1 + r.drop(best.index)).prod()), "near": near, "best": best, "worst": worst,
            "up": float((r > 0).mean()), "monthly_up": float((p.resample("ME").last().pct_change().dropna() > 0).mean())}


# ---------------------------------------------------------------- drawing
def svg(fig) -> str:
    b = io.StringIO(); fig.savefig(b, format="svg", bbox_inches="tight", transparent=True); plt.close(fig); t = b.getvalue(); return t[t.index("<svg"):]


def frame(h=3.6):
    fig, ax = plt.subplots(figsize=(9.6, h)); return fig, ax


pct = lambda v, d=0: f"{100 * v:+.{d}f}%".replace("-", "−")
share = lambda v, d=0: f"{100 * v:.{d}f}%".replace("-", "−")
words = lambda n: "zero one two three four five six seven eight nine ten".split()[n] if n <= 10 else str(n)


def charts(p, f, bad) -> dict:
    out, r = {}, f["r"]
    fig, ax = frame(); ax.plot(p.index, p, color=INK, lw=1.4); ax.set_yscale("log"); t = [v for v in (700, 1000, 1500, 2000, 3000, 4000, 5000, 7000) if p.min() * 0.95 < v < p.max() * 1.1]; ax.set_yticks(t, [f"{v:,}" for v in t]); ax.minorticks_off()
    for b in bad: ax.axvspan(b["peak"], b["back"] or p.index[-1], color=RED, alpha=0.10, lw=0)
    ax.margins(x=0.01); out["price"] = svg(fig)
    fig, ax = frame(); d = drawdown(p); ax.fill_between(d.index, 100 * d, 0, color=RED, alpha=0.85, lw=0); ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%".replace("-", "−")); ax.margins(x=0.01)
    for b in bad: ax.annotate(share(b["depth"]), (b["low"], 100 * b["depth"]), textcoords="offset points", xytext=(0, -15), ha="center", color=INK, fontsize=12, fontweight="bold")
    ax.set_ylim(100 * d.min() - 8, 1); out["fall"] = svg(fig)
    fig, ax = frame(3.8); y = yearly_returns(p); ax.bar([str(k) for k in y.index], 100 * y, color=[BLUE if v > 0 else RED for v in y], width=0.72); ax.axhline(0, color=SOFT, lw=0.8); ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%".replace("-", "−"))
    ax.set_xticks(range(len(y)), [f"’{str(k)[2:]}" for k in y.index]); ax.margins(x=0.01)
    ax.set_ylim(100 * y.min() - 7, 100 * y.max() + 6)
    for i, v in enumerate(y):
        if v in (y.max(), y.min()): ax.annotate(share(v), (i, 100 * v), textcoords="offset points", xytext=(0, 5 if v > 0 else -16), ha="center", fontweight="bold")
    out["years"] = svg(fig)
    fig, ax = frame(3.9); e = np.arange(-12.25, 12.26, 0.5); c, _ = np.histogram(100 * r, e); m = (e[:-1] + e[1:]) / 2; ax.bar(m, np.maximum(c, 0.0), width=0.44, color=INK, label="Days that happened"); g = np.linspace(-6, 6, 400); ax.plot(g, stats.norm.pdf(g, 100 * r.mean(), 100 * r.std()) * len(r) * 0.5, color=RED, lw=2.2, label="Days a bell curve expects")
    ax.set_yscale("log"); ax.set_ylim(0.6, c.max() * 1.6); ax.set_yticks([1, 10, 100, 1000], ["1", "10", "100", "1,000"]); ax.minorticks_off(); ax.set_xlim(-12.8, 12.4); ax.xaxis.set_major_formatter(lambda v, _: f"{v:+.0f}%".replace("-", "−").replace("+0", "0")); ax.legend(frameon=False, loc="upper right"); out["tails"] = svg(fig)
    fig, ax = frame(); k = np.arange(1, 61); ax.fill_between(k, -f["band"], f["band"], color=GRID, lw=0); ax.plot(k, f["acf_abs"], color=RED, lw=2.2, label="Size of the move"); ax.plot(k, f["acf"], color=BLUE, lw=2.2, label="Direction of the move"); ax.set_ylim(-0.17, 0.45); ax.set_xlabel("Trading days later"); ax.legend(frameon=False, loc="upper right"); ax.margins(x=0.01); ax.yaxis.set_major_formatter(lambda v, _: f"{v:.1f}".replace("-", "−")); out["memory"] = svg(fig)
    fig, ax = frame(3.3); v = r.rolling(30).std() * YEAR ** 0.5 * 100; ax.fill_between(v.index, v, 0, color=INK, lw=0, alpha=0.9); ax.yaxis.set_major_formatter(lambda x, _: f"{x:.0f}%"); ax.margins(x=0.01); ax.set_ylim(0); out["vol"] = svg(fig)
    fig, ax = frame(); w = r.copy(); w[f["best"].index] = 0; a, b = 100 * (1 + r).cumprod(), 100 * (1 + w).cumprod(); ax.plot(a.index, a, color=INK, lw=1.6); ax.plot(b.index, b, color=RED, lw=1.6)
    for s, t, col in ((a, "Every day", INK), (b, "Without the best ten", RED)): ax.annotate(f"{t}\n{s.iloc[-1]:.0f}", (s.index[-1], s.iloc[-1]), textcoords="offset points", xytext=(7, -6), color=col, fontweight="bold")
    ax.margins(x=0.01); out["best"] = svg(fig); return out


# ---------------------------------------------------------------- page
CSS = """*{box-sizing:border-box}body{margin:0;color:#14171c;background:#fff;font:18px/1.55 "Helvetica Neue",Arial,sans-serif}main{max-width:1020px;margin:0 auto;padding:0 24px 80px}header{padding:72px 0 28px;border-bottom:3px solid #14171c}h1{font-size:clamp(38px,6.4vw,68px);line-height:1.02;letter-spacing:-.035em;margin:0;max-width:14em;text-wrap:balance}header p{font-size:21px;max-width:36em;margin:20px 0 0}
dl{display:grid;grid-template-columns:repeat(4,1fr);margin:0;border-bottom:1px solid #e3e6ea}dl div{padding:18px 16px 18px 0}dt{color:#6a7280;font-size:15px}dd{margin:2px 0 0;font-size:30px;font-weight:700;letter-spacing:-.02em}section{padding:56px 0 0}h2{font-size:clamp(25px,3.4vw,34px);line-height:1.15;letter-spacing:-.022em;margin:0;max-width:22em;text-wrap:balance}section p{max-width:39em;margin:12px 0 0}figure{margin:22px 0 0;overflow-x:auto}figure svg{width:100%;height:auto;min-width:560px;display:block}figcaption,.soft{color:#6a7280;font-size:15px}figcaption{margin-top:6px;position:sticky;left:0}
table{border-collapse:collapse;margin-top:20px;width:100%;font-variant-numeric:tabular-nums}th,td{text-align:right;padding:9px 0 9px 16px;border-bottom:1px solid #e3e6ea}th:first-child,td:first-child{text-align:left;padding-left:0}th{font-weight:500;color:#6a7280;font-size:15px}.scroll{overflow-x:auto}a{color:#1f5fbf}footer{margin-top:64px;border-top:3px solid #14171c;padding-top:20px}@media(max-width:640px){dl{grid-template-columns:1fr 1fr}header{padding-top:44px}}"""


def page(p: pd.Series, sources: list[str]) -> str:
    f, bad = facts(p), falls(p); c, y, d = charts(p, f, bad), yearly_returns(p), lambda x: f"{x.day} {x:%B %Y}"; cagr = f["growth"] ** (1 / f["years"]) - 1; long = max((b for b in bad if b["back"]), key=lambda b: b["back"] - b["peak"]); deep = min(bad, key=lambda b: b["depth"])
    low = p[p.index > long["back"]]; span = lambda b: f"{(b['back'] - b['peak']).days / 365.25:.1f} years" if b["back"] else "not yet"; fig = lambda k, t: f"<figure>{c[k]}<figcaption>{t}</figcaption></figure>"; whole = p.index[-1].month == 12 and p.index[-1].day >= 29
    n = sum(b['depth'] < -0.45 for b in bad); half = {0: 'Never', 1: 'Once', 2: 'Twice'}.get(n, f'{words(n).capitalize()} times')
    row = lambda b: f"<tr><td>{d(b['peak'])}</td><td>{d(b['low'])}</td><td>{share(b['depth'])}</td><td>{d(b['back']) if b['back'] else 'not yet'}</td><td>{span(b)}</td></tr>"
    quiet = max(abs(v) for v in f["acf"][1:]); v30 = f["r"].rolling(30).std() * YEAR ** 0.5
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>The S&amp;P 500 since 2000</title><meta name="description" content="Seven findings from {f['n']:,} trading days of the S&amp;P 500."><style>{CSS}</style></head><body><main>
<header><h1>Seven things {f['n']:,} days of the S&amp;P 500 say about risk</h1><p>Every daily close from {d(p.index[0])} to {d(p.index[-1])}. Prices only, dividends left out.</p></header>
<dl><div><dt>Growth a year</dt><dd>{share(cagr, 1)}</dd></div><div><dt>Swings a year</dt><dd>{share(f['vol'], 0)}</dd></div><div><dt>Deepest fall</dt><dd>{share(deep['depth'])}</dd></div><div><dt>Days that ended up</dt><dd>{share(f['up'])}</dd></div></dl>
<section><h2>Whoever bought at the top in {long['peak'].year} waited {span(long)} to break even</h2><p>The index is {f['growth']:.1f} times what it was at the start. The shaded stretches are the {words(len(bad))} times it lost about a fifth or more, from the peak to the day it came back.</p>{fig('price', 'Daily close, logarithmic scale')}</section>
<section><h2>{half} in {f['years']:.0f} years it lost about half its value</h2><p>A fall of {share(-deep['depth'])} needs a gain of {share(1 / (1 + deep['depth']) - 1)} to get back.</p>{fig('fall', 'Distance from the highest close so far')}<div class="scroll"><table><thead><tr><th>Peak</th><th>Bottom</th><th>Fall</th><th>Back at the peak</th><th>Time under water</th></tr></thead><tbody>{''.join(map(row, bad))}</tbody></table></div></section>
<section><h2>{words(int((y > 0).sum())).capitalize() if (y > 0).sum() <= 10 else int((y > 0).sum())} years out of {len(y)} ended higher, and the average year hardly ever happened</h2><p>The average is {pct(y.mean())}, but only {words(int(((y - y.mean()).abs() < 0.03).sum()))} years came within three points of it. Each bar runs from the last close of one year to the last close of the next.</p>{fig('years', 'Change over the calendar year' + ('' if whole else f'. The last bar stops on {d(p.index[-1])}'))}</section>
<section><h2>Days that should never happen came {f['far']} times</h2><p>If daily moves followed a bell curve, a move larger than four times the usual size would turn up {'less than once' if f['expected'] < 1 else f"{f['expected']:.0f} times"} in {f['years']:.0f} years. It happened {f['far']} times. Models that assume the bell curve miss exactly the days that matter.</p>{fig('tails', 'Number of days by size of the move, logarithmic scale')}</section>
<section><h2>Yesterday says nothing useful about direction, and a lot about size</h2><p>The blue line stays close to zero: knowing that the market rose does not tell you whether it will rise again. The red line stays high for months: after a wild day, expect more wild days.</p>{fig('memory', 'Correlation with today’s move. Inside the grey band it could be chance')}</section>
<section><h2>Calm and storm come in blocks</h2><p>Over 30 days the yearly swings went from {share(v30.min())} to {share(v30.max())}. The usual figure, {share(f['vol'])}, describes neither.</p>{fig('vol', 'Swings over the last 30 days, scaled to a year')}</section>
<section><h2>Ten days made much of the difference</h2><p>100 invested at the start became {100 * f['growth']:.0f}. Without the ten best days, {100 * f['without']:.0f}. {words(f['near']).capitalize()} of those ten fell within two weeks of one of the ten worst, so avoiding the bad days would have meant missing good ones too.</p>{fig('best', 'Value of 100 invested at the start')}</section>
<footer><p><strong>How it was made.</strong> <code>build.py</code> reads the closes, computes every figure and writes every sentence that contains a number. Run it again with more data and the text follows.</p><p>Data: {html.escape('; '.join(sources))}.</p><p class="soft">A study, not investment advice. Personal project by <a href="https://edoardoterra.com">Edoardo Terra</a>. The views and code are my own and do not represent my current or past employers.</p></footer></main></body></html>"""


if __name__ == "__main__":
    prices, where = load("--strict" in sys.argv); (HERE / "index.html").write_text(page(prices, where), encoding="utf-8")
    print(f"index.html: {len(prices):,} closes, {prices.index[0]:%Y-%m-%d} to {prices.index[-1]:%Y-%m-%d}")
