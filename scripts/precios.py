#!/usr/bin/env python3
"""Crea site/precios.json (último precio en euros de cada valor de cartera.json) y
site/historico.json (cierres semanales en euros de cartera.json y pasados.json, para la gráfica de patrimonio).

Precio actual: Tradegate (bolsa alemana, en euros y por ISIN), CoinGecko para cripto, Yahoo (yfinance) de reserva.
Histórico: Yahoo (yfinance), una vez al día. Si algo falla, se mantiene lo último publicado.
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


def onvista(isin):
    q = get("https://api.onvista.de/api/v1/instruments/query?limit=5&searchValue=" + urllib.parse.quote(isin))
    items = [x for x in (q.get("list") or []) if x.get("isin") == isin] or (q.get("list") or [])
    if items:
        it = items[0]
        snap = get("https://api.onvista.de/api/v1/instruments/%s/%s/snapshot" % (it["entityType"], it["entityValue"]))
    else:  # turbos y factores no salen en la búsqueda
        snap = get("https://api.onvista.de/api/v1/instruments/DERIVATIVE/ISIN:%s/snapshot" % isin)
        it = snap.get("instrument") or {}
    quotes = [snap.get("quote")] + list((snap.get("quoteList") or {}).get("list") or [])
    best = None
    for pase in ("EUR", "otra"):
        for qq in quotes:
            ccy = (qq or {}).get("isoCurrency") or "EUR"
            if not qq or (pase == "EUR") != (ccy == "EUR"):
                continue
            p = num(qq.get("last")) or num(qq.get("bid"))
            if p and p > 0 and ccy != "EUR":
                p = p / fx_weekly(ccy)[-1][1]
            if p and p > 0 and (best is None or str(qq.get("datetimeLast", "")) > str(best[1])):
                best = (p, qq.get("datetimeLast", ""))
        if best:
            break
    if not best:
        print("   onvista:", str(snap.get("quote"))[:300])
        raise ValueError("onvista sin precio")
    url = (it.get("urls") or {}).get("WEBSITE") or "https://www.onvista.de/suche/?searchValue=" + isin
    return best[0], url


_fx = {}


def fx_weekly(ccy):
    """Serie semanal de cuántos ccy vale 1 euro."""
    import yfinance as yf
    if ccy not in _fx:
        h = yf.Ticker("EUR" + ccy + "=X").history(start="2021-01-01", interval="1wk", auto_adjust=False)
        _fx[ccy] = [(d.strftime("%Y-%m-%d"), float(v)) for d, v in h["Close"].dropna().items()]
    return _fx[ccy]


def rate_at(ccy, day):
    serie = fx_weekly(ccy)
    r = serie[0][1]
    for d, v in serie:
        if d > day:
            break
        r = v
    return r


def search(isin):
    import yfinance as yf
    qs = [q for q in yf.Search(isin, max_results=8).quotes if q.get("symbol")]
    us = ("NMS", "NYQ", "NGM", "NCM", "ASE", "PCX", "BTS")
    for pref in ((us,) if isin.startswith("US") else ()) + (("GER",), ("FRA", "STU", "MUN", "PAR", "AMS", "MIL")):
        for q in qs:
            if q.get("exchange") in pref:
                return q["symbol"]
    return qs[0]["symbol"] if qs else None


def yahoo(sym):
    import yfinance as yf
    if not sym:
        raise ValueError("sin ticker")
    t = yf.Ticker(sym)
    p, ccy = float(t.fast_info["last_price"]), t.fast_info.get("currency") or "EUR"
    if ccy in ("GBp", "GBX"):
        p, ccy = p / 100, "GBP"
    if ccy != "EUR":
        p = p / fx_weekly(ccy)[-1][1]
    return p, "https://finance.yahoo.com/quote/" + urllib.parse.quote(sym)


def historico(valores, prev):
    """Cierres semanales en euros desde 2021 (ajustados por splits; la web los cuadra con tus operaciones)."""
    import yfinance as yf
    out, sin = {}, []
    for isin, sym in valores.items():
        try:
            if isin in CRYPTO and not sym:
                sym = isin + "-EUR"
            sym = sym or search(isin)
            if not sym:
                raise ValueError("ticker no encontrado")
            t = yf.Ticker(sym)
            h = t.history(start="2021-01-01", interval="1wk", auto_adjust=False)
            ccy = (getattr(t, "history_metadata", None) or {}).get("currency") or "EUR"
            serie = []
            for d, v in h["Close"].dropna().items():
                day, v = d.strftime("%Y-%m-%d"), float(v)
                if ccy in ("GBp", "GBX"):
                    v, c = v / 100, "GBP"
                else:
                    c = ccy
                if c != "EUR":
                    v = v / rate_at(c, day)
                serie.append([day, round(v, 4)])
            if not serie:
                raise ValueError("sin datos")
            out[isin] = serie
        except Exception as e:
            print(f"histórico {isin} ({sym}): {e}")
            if isin in prev:
                out[isin] = prev[isin]
            else:
                sin.append(isin)
        time.sleep(0.3)
    return out, sin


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
        if isin in CRYPTO:
            sources = [("coingecko", lambda: coingecko(isin))]
        elif sym == "onvista":
            sources = [("onvista", lambda: onvista(isin))]
        else:
            sources = [("tradegate", lambda: tradegate(isin)), ("onvista", lambda: onvista(isin))]
        if sym and sym != "onvista":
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
    # Histórico: como mucho una vez cada 20 horas
    valores = {k: v for f in ("cartera.json", "pasados.json") if os.path.exists(f)
               for k, v in json.load(open(f, encoding="utf-8")).items() if not k.startswith("_") and v != "onvista"}
    try:
        ph = get(PAGES + "historico.json", tries=1)
    except Exception:
        ph = {}
    fresh = ph.get("updated") and (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(ph["updated"])).total_seconds() < 20 * 3600
    if fresh and set(valores) <= set(ph.get("weekly", {})) | set(ph.get("sin", [])):
        hist = ph
    else:
        weekly, sin = historico(valores, ph.get("weekly", {}))
        hist = {"updated": NOW(), "weekly": weekly, "sin": sin}
    json.dump(hist, open("site/historico.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"histórico: {len(hist['weekly'])} valores")
    json.dump({"updated": NOW(), "prices": out, "missing": missing},
              open("site/precios.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(out)} precios, {len(missing)} sin precio")
    for isin, x in out.items():
        print(f"  {isin}: {x['eur']} € ({x.get('src')})")


if __name__ == "__main__":
    main()
