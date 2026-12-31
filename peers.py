import pandas as pd


def multiples(price, last_year, balance):
    """Valuation multiples from the price and latest yearly results."""
    market_cap = price * balance["shares"]
    company_value = market_cap + balance["debt"] - balance["cash"]

    def ratio(top, bottom):
        return top / bottom if bottom > 0 else float("nan")

    return {
        "Market cap": market_cap,
        "EV/EBITDA": ratio(company_value, last_year["EBITDA"]),
        "P/E": ratio(market_cap, last_year["Net profit"]),
        "EBITDA margin": last_year["EBITDA"] / last_year["Revenue"],
        "Net margin": last_year["Net profit"] / last_year["Revenue"],
    }


def implied_prices(last_year, balance, peer_ev_ebitda, peer_pe):
    """Share price if the company traded at its peers' median multiples."""
    company_value = peer_ev_ebitda * last_year["EBITDA"]
    return {
        "EV/EBITDA": (company_value - balance["debt"] + balance["cash"]) / balance["shares"],
        "P/E": peer_pe * last_year["Net profit"] / balance["shares"],
    }
