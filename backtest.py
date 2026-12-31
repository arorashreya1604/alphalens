import numpy as np
import pandas as pd


def future_returns(prices, days):
    """Return from buying at tomorrow's close and holding for some days."""
    buy = prices.shift(-1)
    return prices.shift(-1 - days) / buy - 1


def pick_dates(scores, returns, days, least=50):
    """Rebalancing dates, spaced so that holding periods never overlap."""
    usable = (scores.notna() & returns.notna()).sum(axis=1) >= least
    return scores.index[usable][::days]


def rank_ic(scores, returns, dates):
    """Each date's correlation between score rank and later return rank."""
    s, r = scores.loc[dates], returns.loc[dates]
    both = s.notna() & r.notna()
    return s.where(both).rank(axis=1).corrwith(r.where(both).rank(axis=1), axis=1)


def group_returns(scores, returns, dates, groups=5):
    """Average later return of each fifth of stocks. Group 5 has the top scores."""
    rows = {}
    for date in dates:
        row = pd.DataFrame({"score": scores.loc[date], "later": returns.loc[date]}).dropna()
        group = np.ceil(row["score"].rank(method="first", pct=True) * groups).astype(int)
        rows[date] = row["later"].groupby(group).mean()
    return pd.DataFrame(rows).T


def top_group_after_costs(scores, returns, dates, cost, groups=5):
    """Hold the top fifth in equal amounts, paying a cost on everything traded."""
    result, old = {}, pd.Series(dtype=float)
    for date in dates:
        row = pd.DataFrame({"score": scores.loc[date], "later": returns.loc[date]}).dropna()
        best = row[row["score"].rank(method="first", pct=True) > 1 - 1 / groups]
        new = pd.Series(1 / len(best), index=best.index)
        traded = new.sub(old, fill_value=0).abs().sum()
        result[date] = best["later"].mean() - traded * cost
        old = new
    return pd.Series(result)


def summary(returns, days):
    """Yearly return, volatility and worst fall from period returns."""
    per_year = 252 / days
    growth = (1 + returns).cumprod()
    return {
        "Annual return": growth.iloc[-1] ** (per_year / len(returns)) - 1,
        "Volatility": returns.std() * per_year ** 0.5,
        "Worst fall": (growth / growth.cummax().clip(lower=1) - 1).min(),
    }