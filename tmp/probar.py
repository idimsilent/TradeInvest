import json, urllib.request, urllib.parse, time, traceback
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36","Accept":"application/json, text/plain, */*"}
def raw(url, h=None):
    req=urllib.request.Request(url, headers={**UA, **(h or {})})
    with urllib.request.urlopen(req, timeout=25) as r: return r.status, r.read().decode('utf-8','replace')
def t(name, f):
    try: print("OK ", name, str(f())[:300])
    except Exception as e: print("ERR", name, repr(e)[:200])
t("stooq nvda.us", lambda: raw("https://stooq.com/q/d/l/?s=nvda.us&i=w"))
t("stooq sxr8.de", lambda: raw("https://stooq.com/q/d/l/?s=sxr8.de&i=w"))
t("boerse-frankfurt", lambda: raw("https://api.boerse-frankfurt.de/v1/data/price_history?limit=5&offset=0&isin=US67066G1040&mic=XFRA&minDate=2026-11-01&maxDate=2026-12-16"))
def onv():
    s,b=raw("https://api.onvista.de/api/v1/instruments/query?searchValue=US67066G1040")
    j=json.loads(b); it=j["list"][0]; print("   onvista item", it.get("entityType"), it.get("entityValue"), it.get("name"))
    s2,b2=raw("https://api.onvista.de/api/v1/instruments/%s/%s/snapshot"%(it["entityType"], it["entityValue"]))
    return b2[:200]
t("onvista", onv)
t("justetf", lambda: raw("https://www.justetf.com/api/etfs/IE00B5BMR087/performance-chart?locale=en&currency=EUR&valuesType=MARKET_VALUE&reduceData=true&includeDividends=false"))
t("coingecko 1825", lambda: raw("https://api.coingecko.com/api/v3/coins/bitcoin/market_chart?vs_currency=eur&days=1825&interval=daily"))
t("coingecko 365", lambda: raw("https://api.coingecko.com/api/v3/coins/bitcoin/market_chart?vs_currency=eur&days=365&interval=daily"))
try:
    import yfinance as yf
    for s in ["NVDA","SXR8.DE","BTC-EUR"]:
        t("yfinance "+s, lambda: yf.Ticker(s).history(period="5y", interval="1wk")["Close"].tail(3).to_dict())
except Exception as e: print("ERR yfinance import", e)
