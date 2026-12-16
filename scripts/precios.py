#!/usr/bin/env python3
"""Crea site/precios.json con el último precio en euros de cada valor de cartera.json.

Fuentes, en orden: Tradegate (bolsa alemana, en euros y por ISIN), CoinGecko para cripto,
y Yahoo Finance como reserva. Si todo falla, se mantiene el último precio publicado.
"""
import datetime
import json
import os
import time
import urllib.parse
import urllib.request

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Accept-Language": "es-ES,es;q=0.9,de;q=0.8,en;q=0.7",
}
PAGES = os.environ.get("PAGES_URL", "https://idimsilent.github.io/TradeInvest/")
CRYPTO = {"BTC": "bitcoin", "ETH": "ethereum", "SOL": "solana", "XRP": "ripple", "ADA": "cardano", "DOGE": "dogecoin"}
NOW = lambda: datetime.datetime.now(datetime.timezone.utc).isoformat()
yahoo_ok = True


def get(url, tries=2, headers=None):
    err = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={**UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as e:
            err = e
            if "429" in str(e):
                break
            time.sleep(1.5 * (k + 1))
    raise err


def num(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("\xa0", "").replace("+", "").replace("%", "")
    if not s or s in ("./.", "-", "--"):
        return None
    if "," in s:  # formato alemán: 1.234,56
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def tradegate(isin):
    j = get("https://www.tradegate.de/refresh.php?isin=" + urllib.parse.quote(isin),
            headers={"Referer": "https://www.tradegate.de/orderbuch.php?isin=" + isin, "X-Requested-With": "XMLHttpRequest"})
    last, bid, ask, close = (num(j.get(k)) for k in ("last", "bid", "ask", "close"))
    p = last or ((bid + ask) / 2 if bid and ask else None) or bid or ask or close
    if not p or p <= 0:
        raise ValueError("Tradegate sin precio")
    return p, "https://www.tradegate.de/orderbuch.php?isin=" + isin


def coingecko(isin):
    cid = CRYPTO[isin]
    p = num(get("https://api.coingecko.com/api/v3/simple/price?ids=" + cid + "&vs_currencies=eur")[cid]["eur"])
    if not p:
        raise ValueError("CoinGecko sin precio")
    return p, "https://www.coingecko.com/es/monedas/" + cid


_rates = {}


def yahoo(sym):
    global yahoo_ok
    if not yahoo_ok or not sym:
        raise ValueError("Yahoo no disponible")
    try:
        m = get("https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(sym) + "?range=5d&interval=1d")["chart"]["result"][0]["meta"]
    except Exception:
        yahoo_ok = False
        raise
    p, ccy = float(m["regularMarketPrice"]), m.get("currency") or "EUR"
    if ccy in ("GBp", "GBX"):
        p, ccy = p / 100, "GBP"
    if ccy != "EUR":
        if ccy not in _rates:
            _rates[ccy] = float(get("https://query1.finance.yahoo.com/v8/finance/chart/EUR" + ccy + "=X?range=5d&interval=1d")["chart"]["result"][0]["meta"]["regularMarketPrice"])
        p = p / _rates[ccy]
    return p, "https://finance.yahoo.com/quote/" + urllib.parse.quote(sym)


def main():
    cartera = json.load(open("cartera.json", encoding="utf-8"))
    try:
        prev = get(PAGES + "precios.json", tries=1).get("prices", {})
    except Exception:
        prev = {}
    out, missing = {}, []
    for isin, sym in cartera.items():
        if isin.startswith("_"):
            continue
        sources = [("coingecko", lambda: coingecko(isin))] if isin in CRYPTO else [("tradegate", lambda: tradegate(isin))]
        sources.append(("yahoo", lambda: yahoo(sym)))
        for name, fn in sources:
            try:
                p, url = fn()
                out[isin] = {"eur": round(p, 6), "src": name, "time": NOW(), "url": url}
                break
            except Exception as e:
                print(f"{isin} [{name}]: {e}")
        else:
            if isin in prev:
                out[isin] = prev[isin]
            else:
                missing.append(isin)
        time.sleep(0.3)
    os.makedirs("site", exist_ok=True)
    json.dump({"updated": NOW(), "prices": out, "missing": missing},
              open("site/precios.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(out)} precios, {len(missing)} sin precio")
    for isin, x in out.items():
        print(f"  {isin}: {x['eur']} € ({x.get('src')})")


if __name__ == "__main__":
    main()
