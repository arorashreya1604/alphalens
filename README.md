# AlphaLens

Equity research and valuation tool for NSE-listed companies, built in Python and Streamlit.

## What it does
- Search any NSE company for prices, results, news and industry performance
- DCF with a calculated WACC and the growth implied by the market price
- Peer valuation using EV/EBITDA and P/E, with a football field chart
- Factor scores for the Nifty 200, with a backtest
- Concall reader that finds key sentences in a transcript PDF

## What I found
- **Gillette India:** my DCF gives about ₹3,400 a share against a price of ₹7,185 (31 Dec 2026). Grooming would need about 26% growth to justify the price, against 6.7% last year.
- **Factor model:** Rank IC was 0.029 in 2018-2024 but 0.014 (t-statistic 0.8) on held-back data, so I don't consider it tradable.

## Limits
- Data comes mainly from Yahoo Finance and can contain errors.
- Valuations start from automatic assumptions. Only Gillette's were checked against its annual report.
- The backtest uses today's Nifty 200, so companies that failed are missing.
- For learning only. Not investment advice.

Built with AI help on the code.

## Run it
    pip install -r requirements.txt
    streamlit run Home.py