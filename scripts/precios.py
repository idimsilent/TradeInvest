#!/usr/bin/env python3
"""Crea site/precios.json con el último precio en euros de cada valor de cartera.json.

Fuente: Yahoo Finance. Si un valor falla, se mantiene el último precio publicado.
En cartera.json, un ticker vacío ("") se busca solo a partir del ISIN.
"""
import datetime
import json
import os
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
PAGES = os.environ.get("PAGES_URL", "https://idimsilent.github.io/tradeinvest/")


def get(url, tries=3):
    err = None
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                return json.load(r)
        except Exception as e:  # red o límite de peticiones: reintentar
            err = e
            time.sleep(2 + 3 * k)
    raise err


def quote(sym):
    j = get("https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(sym) + "?range=5d&interval=1d")
    m = j["chart"]["result"][0]["meta"]
    return float(m["regularMarketPrice"]), m.get("currency") or "EUR", int(m.get("regularMarketTime") or time.time())


def search(isin):
    j = get("https://query2.finance.yahoo.com/v1/finance/search?q=" + urllib.parse.quote(isin) + "&quotesCount=10&newsCount=0")
    qs = [q for q in j.get("quotes", []) if q.get("symbol")]
    for ex in ("GER", "FRA", "STU", "MUN"):  # primero bolsas alemanas, en euros
        for q in qs:
            if q.get("exchange") == ex:
                return q["symbol"]
    return qs[0]["symbol"] if qs else None


_rates = {}


def to_eur(price, ccy):
    if ccy == "EUR":
        return price
    if ccy in ("GBp", "GBX"):
        price, ccy = price / 100, "GBP"
    if ccy not in _rates:
        _rates[ccy] = quote("EUR" + ccy + "=X")[0]  # cuántos ccy vale 1 euro
    return price / _rates[ccy]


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
        try:
            sym = sym or search(isin)
            if not sym:
                raise ValueError("ticker no encontrado")
            p, ccy, t = quote(sym)
            out[isin] = {"eur": round(to_eur(p, ccy), 6), "sym": sym, "ccy": ccy,
                         "time": datetime.datetime.fromtimestamp(t, datetime.timezone.utc).isoformat(),
                         "url": "https://finance.yahoo.com/quote/" + urllib.parse.quote(sym)}
        except Exception as e:
            print(f"{isin} ({sym}): {e}")
            if isin in prev:
                out[isin] = prev[isin]
            else:
                missing.append(isin)
        time.sleep(0.4)
    os.makedirs("site", exist_ok=True)
    json.dump({"updated": datetime.datetime.now(datetime.timezone.utc).isoformat(), "prices": out, "missing": missing},
              open("site/precios.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(out)} precios, {len(missing)} sin precio")


if __name__ == "__main__":
    main()
