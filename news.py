import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ElementTree
from email.utils import parsedate_to_datetime

import pandas as pd
import streamlit as st
import yfinance as yf

from data import get_prices, to_crore
from store import save_for_today

TOPICS = {
    "Growth and demand": ["growth", "demand", "volume", "market share", "rural", "urban"],
    "Margins and costs": ["margin", "cost", "raw material", "pricing", "price increase", "inflation"],
    "Investment and expansion": ["capex", "capacity", "expansion", "new plant", "acquisition", "stores"],
    "Outlook": ["guidance", "outlook", "expect", "target", "next year", "going forward"],
    "Risks": ["risk", "competition", "slowdown", "challenge", "headwind", "uncertain", "pressure"],
}


def search_name(name):
    """Company name the way newspapers write it."""
    return re.sub(r"\s+(Limited|Ltd\.?)$", "", name).strip()


def read_feed(text):
    """Date, headline, source and link for each story in a news feed."""
    rows = []
    for item in ElementTree.fromstring(text).iter("item"):
        link, date = item.findtext("link", ""), item.findtext("pubDate")
        if not link.startswith("https://") or not date:
            continue
        source = item.findtext("source", "")
        rows.append({
            "Date": parsedate_to_datetime(date).date(),
            "Headline": item.findtext("title", "").removesuffix(f" - {source}"),
            "Source": source,
            "Link": link,
        })
    table = pd.DataFrame(rows, columns=["Date", "Headline", "Source", "Link"])
    return table.sort_values("Date", ascending=False).drop_duplicates("Headline")


@st.cache_data(ttl=3600, show_spinner="Looking for news")
def get_news(name, words="", days=60, count=12, exact=True):
    """Latest Google News stories that mention the company or topic."""
    topic = f'"{search_name(name)}"' if exact else name
    query = f"{topic} {words} when:{days}d".replace("  ", " ")
    address = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
    request = urllib.request.Request(address, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=15) as reply:
        return read_feed(reply.read()).head(count)


@st.cache_data(ttl=86400)
@save_for_today
def get_quarters(ticker):
    """Revenue and net profit for recent quarters in ₹ crore, oldest first."""
    raw = yf.Ticker(ticker).quarterly_income_stmt
    if raw.empty or "Total Revenue" not in raw.index:
        return pd.DataFrame()
    table = raw.reindex(["Total Revenue", "Net Income"]).T.sort_index().astype(float)
    table.columns = ["Revenue", "Net profit"]
    table = table.dropna(subset=["Revenue"]) * to_crore(ticker)
    table.index = [date.strftime("%b %Y") for date in table.index]
    return table


@st.cache_data(ttl=3600)
@save_for_today
def get_trading(ticker):
    """A year of closing prices and shares traded."""
    raw = yf.Ticker(ticker).history(period="1y", auto_adjust=True)
    return raw[["Close", "Volume"]].dropna() if not raw.empty else pd.DataFrame()


def big_reactions(name, trading, nifty, count=8):
    """Days when the share moved most compared with the Nifty."""
    trading, nifty = trading.copy(), nifty.copy()
    trading.index = trading.index.tz_localize(None).normalize()
    nifty.index = nifty.index.tz_localize(None).normalize()
    move = trading["Close"].pct_change()
    table = pd.DataFrame({
        "Share": move * 100,
        "Nifty": nifty.pct_change().reindex(move.index) * 100,
        "Trading": trading["Volume"] / trading["Volume"].rolling(50, min_periods=20).mean().shift(1),
    }).dropna(subset=["Share", "Nifty"])
    table["Beyond Nifty"] = table["Share"] - table["Nifty"]
    table = table.loc[table["Beyond Nifty"].abs().nlargest(count).index].sort_index(ascending=False)
    links = []
    for day in table.index:
        start, end = day - pd.Timedelta(days=2), day + pd.Timedelta(days=2)
        links.append("https://www.google.com/search?" + urllib.parse.urlencode({
            "q": search_name(name), "tbm": "nws",
            "tbs": f"cdr:1,cd_min:{start:%m/%d/%Y},cd_max:{end:%m/%d/%Y}"}))
    table["What happened"] = links
    table.index = table.index.date
    table.index.name = "Date"
    return table[["Share", "Nifty", "Beyond Nifty", "Trading", "What happened"]]


def read_pages(file):
    """Text of each page of a PDF."""
    from pypdf import PdfReader
    return [page.extract_text() or "" for page in PdfReader(file).pages]


def key_passages(pages, count=4):
    """Sentences on each topic, favouring those with numbers in them."""
    found = {topic: [] for topic in TOPICS}
    for number, text in enumerate(pages, start=1):
        for sentence in re.split(r"(?<=[.?!])\s+(?=[A-Z])", re.sub(r"\s+", " ", text).strip()):
            if not 60 <= len(sentence) <= 400 or sentence.endswith("?"):
                continue
            lower = sentence.lower()
            for topic, words in TOPICS.items():
                hits = sum(bool(re.search(rf"\b{word}", lower)) for word in words)
                if hits:
                    points = hits + 2 * bool(re.search(r"\d+(\.\d+)?\s?(%|per ?cent|crore)", lower))
                    found[topic].append((points, number, sentence))
    return {topic: sorted(sorted(items, key=lambda i: -i[0])[:count], key=lambda i: i[1])
            for topic, items in found.items() if items}
