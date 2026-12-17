#!/usr/bin/env python3
"""Crea los datos públicos de la web (sin ninguna cantidad tuya):
site/precios.json   último precio en euros de cada valor de cartera.json
site/historico.json cierres semanales (desde 2021) y diarios (último año) de cartera.json y pasados.json
site/intradia.json  precios cada 15 minutos de los últimos 5 días de cartera.json
site/noticias.json  titulares, variación del precio y opinión media de los analistas de cartera.json
site/mercado.json   valor en bolsa y variación de hoy de las empresas de site/empresas.json (mapa del mercado)

Precio actual: Tradegate (bolsa alemana, en euros y por ISIN), CoinGecko para cripto, Yahoo (yfinance) de reserva.
Histórico: Yahoo (yfinance), una vez al día. Si algo falla, se mantiene lo último publicado.
"""
import datetime
import email.utils
import json
import os
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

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
    cuando = None
    try:   # hora real de la cotización: la web la usa para estimar el precio de los factores desde ahí
        cuando = datetime.datetime.fromisoformat(str(best[1]).replace("Z", "+00:00")).astimezone(datetime.timezone.utc).isoformat()
    except Exception:
        pass
    return best[0], url, cuando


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


def resolve(isin, sym):
    if isin in CRYPTO and not sym:
        return isin + "-EUR"
    return sym or search(isin)


def to_eur(h, ccy, fmt="%Y-%m-%d", latest_fx=False):
    """Serie de cierres de yfinance -> [[fecha, euros]]."""
    serie = []
    for d, v in h["Close"].dropna().items():
        key, v = (int(d.timestamp()) if fmt is None else d.strftime(fmt)), float(v)
        c = ccy
        if ccy in ("GBp", "GBX"):
            v, c = v / 100, "GBP"
        if c != "EUR":
            v = v / (fx_weekly(c)[-1][1] if latest_fx else rate_at(c, d.strftime("%Y-%m-%d")))
        serie.append([key, round(v, 4)])
    return serie


def historico(valores, prev, prev_d):
    """Cierres semanales desde 2021 y diarios del último año, en euros (ajustados por splits; la web los cuadra con tus operaciones)."""
    import yfinance as yf
    out, daily, sin = {}, {}, []
    for isin, sym in valores.items():
        try:
            sym = resolve(isin, sym)
            if not sym:
                raise ValueError("ticker no encontrado")
            t = yf.Ticker(sym)
            h = t.history(start="2021-01-01", interval="1wk", auto_adjust=False)
            ccy = (getattr(t, "history_metadata", None) or {}).get("currency") or "EUR"
            serie = to_eur(h, ccy)
            if not serie:
                raise ValueError("sin datos")
            out[isin] = serie
            try:
                daily[isin] = to_eur(t.history(period="13mo", interval="1d", auto_adjust=False), ccy)
            except Exception as e:
                print(f"diario {isin}: {e}")
                if isin in prev_d:
                    daily[isin] = prev_d[isin]
        except Exception as e:
            print(f"histórico {isin} ({sym}): {e}")
            if isin in prev:
                out[isin] = prev[isin]
                if isin in prev_d:
                    daily[isin] = prev_d[isin]
            else:
                sin.append(isin)
        time.sleep(0.3)
    return out, daily, sin


def intradia(cartera):
    """Precios cada 15 minutos de los últimos 5 días, para ver la semana y el día."""
    import yfinance as yf
    out = {}
    for isin, sym in cartera.items():
        if sym == "onvista":
            continue
        try:
            sym = resolve(isin, sym)
            t = yf.Ticker(sym)
            h = t.history(period="5d", interval="15m", auto_adjust=False, prepost=True)
            ccy = (getattr(t, "history_metadata", None) or {}).get("currency") or "EUR"
            serie = to_eur(h, ccy, fmt=None, latest_fx=True)
            if serie:
                out[isin] = serie
        except Exception as e:
            print(f"intradía {isin} ({sym}): {e}")
        time.sleep(0.2)
    return out


# ---------- Noticias y analistas ----------
SUFIJOS = re.compile(r"(,?\s+(inc\.?|incorporated|corporation|corp\.?|holdings?|co\.?|company|limited|ltd\.?|llc|plc|n\.v\.|s\.a\.|ag|se|class [a-c]|group))+$", re.I)


def limpio(nombre):
    n = (nombre or "").strip()
    for _ in range(3):
        n = SUFIJOS.sub("", n).strip(" ,")
    return n


def rss(q, lang="es", dias=7, n=4):
    if lang == "es":
        url = "https://news.google.com/rss/search?q=%s&hl=es&gl=ES&ceid=ES:es" % urllib.parse.quote(q + " when:%dd" % dias)
    else:
        url = "https://news.google.com/rss/search?q=%s&hl=en-US&gl=US&ceid=US:en" % urllib.parse.quote(q + " when:%dd" % dias)
    req = urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"]})
    with urllib.request.urlopen(req, timeout=20) as r:
        root = ET.fromstring(r.read())
    items, seen = [], set()
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        src_el = it.find("source")
        src = (src_el.text or "").strip() if src_el is not None else ""
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3].strip()
        key = re.sub(r"\W+", "", title.lower())[:60]
        if not title or key in seen:
            continue
        seen.add(key)
        try:
            when = email.utils.parsedate_to_datetime(it.findtext("pubDate")).astimezone(datetime.timezone.utc).isoformat()
        except Exception:
            when = ""
        items.append({"t": title, "s": src, "u": (it.findtext("link") or "").strip(), "d": when, "l": lang})
    items.sort(key=lambda x: x["d"], reverse=True)
    return items[:n]


# Medios de bolsa en español que suelen traer lo importante; salen primero
FIABLES = ("expansión", "expansion", "cinco días", "cinco dias", "el economista", "eleconomista", "bolsamanía", "bolsamania",
           "investing.com", "europa press", "business insider", "el confidencial", "estrategias de inversión", "finect",
           "la información", "infobae", "reuters", "bloomberg", "efe", "el país", "el pais", "el mundo", "abc", "rankia",
           "xtb", "bankinter", "capital", "cnbc", "yahoo")


def orden(items):
    """Primero los medios conocidos, luego lo más reciente."""
    items = sorted(items, key=lambda n: n["d"] or "", reverse=True)
    return sorted(items, key=lambda n: not any(f in n["s"].lower() for f in FIABLES))


EN = re.compile(r"\b(the|to|of|and|is|are|for|with|why|how|stock|stocks|shares|means|buy|sell|after|its|this|what|will)\b", re.I)
ES = re.compile(r"\b(de|la|el|los|las|del|por|para|con|que|una|un|sus|se|al|y|en)\b|[áéíóúñ¿¡]", re.I)


def en_ingles(t):
    return len(EN.findall(t)) > len(ES.findall(t))


def traducir(texto, cache):
    """Traduce un titular al español con MyMemory (API pública y gratuita). Se guarda para no repetir."""
    if texto in cache:
        return cache[texto]
    url = "https://api.mymemory.translated.net/get?langpair=en%7Ces&q=" + urllib.parse.quote(texto[:450])
    j = get(url, tries=1)
    t = ((j or {}).get("responseData") or {}).get("translatedText") or ""
    if t and "MYMEMORY WARNING" not in t.upper() and t.strip().lower() != texto.strip().lower():
        cache[texto] = t.strip()
        return cache[texto]
    return None


def analistas(cartera, prev):
    """Opinión media de los analistas (Yahoo Finance) y tendencia del precio. Una vez al día."""
    import yfinance as yf
    out = {}
    for isin, sym in cartera.items():
        if sym == "onvista":
            continue
        try:
            sym = resolve(isin, sym)
            info = yf.Ticker(sym).info or {}
            tipo = info.get("quoteType", "")
            x = {"sym": sym, "tipo": tipo,
                 "name": "Bitcoin" if isin in CRYPTO else limpio(info.get("shortName") or info.get("longName") or sym),
                 "ccy": info.get("currency", "")}
            for k_out, k_in in (("key", "recommendationKey"), ("mean", "recommendationMean"), ("n", "numberOfAnalystOpinions"),
                                ("tgt", "targetMeanPrice"), ("lo", "targetLowPrice"), ("hi", "targetHighPrice"),
                                ("px", "currentPrice"), ("ma50", "fiftyDayAverage"), ("ma200", "twoHundredDayAverage"),
                                ("w52lo", "fiftyTwoWeekLow"), ("w52hi", "fiftyTwoWeekHigh"), ("prev", "regularMarketPreviousClose")):
                v = info.get(k_in)
                if v not in (None, "", "none"):
                    x[k_out] = v
            if not x.get("px"):
                x["px"] = info.get("regularMarketPrice") or info.get("navPrice")
            try:
                rec = yf.Ticker(sym).recommendations
                if rec is not None and len(rec):
                    r0 = rec.iloc[0]
                    x["votos"] = [int(r0.get(k, 0) or 0) for k in ("strongBuy", "buy", "hold", "sell", "strongSell")]
            except Exception:
                pass
            out[isin] = x
        except Exception as e:
            print(f"analistas {isin} ({sym}): {e}")
            if isin in prev:
                out[isin] = prev[isin]
        time.sleep(0.4)
    return out


def cambios(serie_d, intra):
    """Variación del precio en euros: hoy, una semana, un mes y un año."""
    pts = [(datetime.datetime.fromtimestamp(t, datetime.timezone.utc), v) for t, v in (intra or [])]
    if not pts and not serie_d:
        return {}
    last_t, last = pts[-1] if pts else (datetime.datetime.fromisoformat(serie_d[-1][0]).replace(tzinfo=datetime.timezone.utc), serie_d[-1][1])
    out = {}
    if pts:
        dia = last_t.date()
        antes = [v for t, v in pts if t.date() < dia]
        if antes:
            out["d"] = last / antes[-1] - 1
    for k, dias in (("w", 7), ("m", 30), ("y", 365)):
        lim = (last_t - datetime.timedelta(days=dias)).strftime("%Y-%m-%d")
        prev = [v for d, v in (serie_d or []) if d <= lim]
        if prev:
            out[k] = last / prev[-1] - 1
    return {k: round(v, 5) for k, v in out.items()}


def noticias(cartera, hist, intra, prev):
    ahora = datetime.datetime.now(datetime.timezone.utc)
    pa = prev.get("an_updated")
    if pa and (ahora - datetime.datetime.fromisoformat(pa)).total_seconds() < 20 * 3600 and set(k for k, v in cartera.items() if v != "onvista") <= set(prev.get("an", {})):
        an, an_upd = prev["an"], pa
    else:
        an, an_upd = analistas(cartera, prev.get("an", {})), NOW()
    pn = prev.get("updated")
    if pn and (ahora - datetime.datetime.fromisoformat(pn)).total_seconds() < 50 * 60 and set(k for k, v in cartera.items() if v != "onvista") <= set(prev.get("hold", {})):
        for isin, x in prev["hold"].items():   # titulares de hace poco: solo se recalcula la variación del precio
            x["chg"] = cambios((hist.get("daily") or {}).get(isin), intra.get(isin))
        return {**prev, "an_updated": an_upd, "an": an, "chg_updated": NOW()}
    hold, cache, n_tr = {}, {}, 0
    for x in (prev.get("hold") or {}).values():
        for n in x.get("news", []):
            if n.get("tt"):
                cache[n["t"]] = n["tt"]
    for isin, sym in cartera.items():
        if sym == "onvista":
            continue
        a = an.get(isin, {})
        x = {"chg": cambios((hist.get("daily") or {}).get(isin), intra.get(isin)), "news": []}
        name = a.get("name")
        if name and a.get("tipo") != "ETF":
            try:
                q = "bitcoin" if isin in CRYPTO else '"%s" acciones' % name
                clave = "bitcoin" if isin in CRYPTO else name.lower()
                basura = re.compile(r"gr[aá]fico de acciones|precio de acciones, noticias|cotizaci[oó]n e historial|tipo de cambio|tokenized|\b(put|call)\s*\(|\d[\d.,]* (put|call)\b", re.I)
                propias = lambda L: [n for n in L if clave in n["t"].lower() and not basura.search(n["t"])]   # solo titulares que nombran al valor, sin páginas de cotización
                x["news"] = [n for n in orden(propias(rss(q, "es", 7, 16))) if not en_ingles(n["t"])][:6]
                if len(x["news"]) < 2:   # pocas en español: se traducen las de fuera
                    for n in orden(propias(rss("bitcoin price" if isin in CRYPTO else '"%s" stock' % name, "en", 5, 10)))[:3 - len(x["news"])]:
                        try:
                            if n_tr < 12 or n["t"] in cache:
                                n_tr += n["t"] not in cache
                                tt = traducir(n["t"], cache)
                                if tt:
                                    n["tt"] = tt
                                    x["news"].append(n)
                        except Exception as e:
                            print(f"traducción: {e}")
            except Exception as e:
                print(f"noticias {isin}: {e}")
                x["news"] = (prev.get("hold", {}).get(isin) or {}).get("news", [])
            time.sleep(0.5)
        hold[isin] = x
    try:
        vistos, mercado = set(), []
        for q in ("Wall Street bolsa", "bolsa mercados Ibex", "Reserva Federal BCE tipos"):
            for n in rss(q, "es", 2, 8):
                k = re.sub(r"\W+", "", n["t"].lower())[:50]
                if k not in vistos:
                    vistos.add(k)
                    mercado.append(n)
        mercado = [n for n in orden(mercado) if not en_ingles(n["t"])][:10]
    except Exception as e:
        print(f"noticias mercado: {e}")
        mercado = prev.get("mercado", [])
    return {"updated": NOW(), "an_updated": an_upd, "an": an, "hold": hold, "mercado": mercado}


def mercado(emp, prev):
    """Mapa del mercado: valor en bolsa (una vez al día) y variación de hoy de las empresas de empresas.json."""
    import yfinance as yf
    ahora = datetime.datetime.now(datetime.timezone.utc)
    ys = {t: t.replace(".", "-") for t in emp}
    caps, pc = prev.get("caps") or {}, prev.get("caps_updated")
    if not pc or (ahora - datetime.datetime.fromisoformat(pc)).total_seconds() > 20 * 3600 or len(caps) < len(emp) * 0.8:
        nuevo = {}
        for t, y in ys.items():
            try:
                nuevo[t] = round(float(yf.Ticker(y).fast_info["market_cap"]) / 1e9, 1)
            except Exception:
                if t in caps:
                    nuevo[t] = caps[t]
        caps, pc = nuevo, NOW()
    data = yf.download(list(ys.values()), period="5d", interval="1d", auto_adjust=False, progress=False, threads=True, group_by="ticker")
    st = {}
    for t, y in ys.items():
        try:
            c = data[y]["Close"].dropna()
            if len(c) >= 2 and caps.get(t):
                st[t] = [caps[t], round((float(c.iloc[-1]) / float(c.iloc[-2]) - 1) * 100, 2)]
        except Exception:
            pass
    return {"updated": NOW(), "caps_updated": pc, "caps": caps, "stocks": st}


def main():
    cartera = json.load(open("cartera.json", encoding="utf-8"))
    cartera = {k: v for k, v in cartera.items() if not k.startswith("_")}
    try:
        prev = get(PAGES + "precios.json", tries=1).get("prices", {})
    except Exception:
        prev = {}
    out, missing = {}, []
    for isin, sym in cartera.items():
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
                res = fn()
                p, url = res[0], res[1]
                cuando = res[2] if len(res) > 2 and res[2] else NOW()
                out[isin] = {"eur": round(p, 6), "src": name, "time": cuando, "url": url}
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

    def anterior(nombre):
        try:
            return get(PAGES + nombre, tries=1)
        except Exception:
            return {}

    # Histórico: como mucho una vez cada 20 horas
    valores = {k: v for f in ("cartera.json", "pasados.json") if os.path.exists(f)
               for k, v in json.load(open(f, encoding="utf-8")).items() if not k.startswith("_") and v != "onvista"}
    ph = anterior("historico.json")
    fresh = ph.get("updated") and (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(ph["updated"])).total_seconds() < 20 * 3600
    if fresh and "daily" in ph and set(valores) <= set(ph.get("weekly", {})) | set(ph.get("sin", [])):
        hist = ph
    else:
        weekly, daily, sin = historico(valores, ph.get("weekly", {}), ph.get("daily", {}))
        hist = {"updated": NOW(), "weekly": weekly, "daily": daily, "sin": sin}
    json.dump(hist, open("site/historico.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"histórico: {len(hist['weekly'])} valores, {len(hist.get('daily', {}))} con diario")

    try:
        intra = intradia(cartera)
    except Exception as e:
        print(f"intradía: {e}")
        intra = {}
    if not intra:
        intra = anterior("intradia.json").get("series", {})
    json.dump({"updated": NOW(), "series": intra}, open("site/intradia.json", "w", encoding="utf-8"), separators=(",", ":"))
    print(f"intradía: {len(intra)} valores")

    try:
        nw = noticias(cartera, hist, intra, anterior("noticias.json"))
        json.dump(nw, open("site/noticias.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        print(f"noticias: {sum(len(x['news']) for x in nw['hold'].values())} de tus valores, {len(nw['mercado'])} del mercado; analistas de {len(nw['an'])}")
        for isin, x in nw["an"].items():
            print(f"  {isin} {x.get('name')} {x.get('tipo')} {x.get('key')} {x.get('n')} {x.get('tgt')} {x.get('px')} {x.get('votos')} {nw['hold'][isin]['chg']}")
    except Exception as e:
        print(f"noticias: {e}")
        prevn = anterior("noticias.json")
        if prevn:
            json.dump(prevn, open("site/noticias.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

    pm = anterior("mercado.json")
    try:
        emp = json.load(open("site/empresas.json", encoding="utf-8"))
        mk = mercado(emp, pm)
        if len(mk["stocks"]) < 20 and pm.get("stocks"):
            raise ValueError("pocos datos")
        json.dump(mk, open("site/mercado.json", "w", encoding="utf-8"), separators=(",", ":"))
        print(f"mercado: {len(mk['stocks'])} empresas")
    except Exception as e:
        print(f"mercado: {e}")
        if pm:
            json.dump(pm, open("site/mercado.json", "w", encoding="utf-8"), separators=(",", ":"))


if __name__ == "__main__":
    main()
