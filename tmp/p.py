import json, urllib.request, urllib.parse
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36","Accept":"application/json, text/plain, */*"}
def raw(url):
    req=urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r: return r.read().decode('utf-8','replace')
for isin in ["DE000FE111H0","DE000FH1UHA6","CA65344X1050"]:
    for u in ["https://www.ls-tc.de/_rpc/json/.lstc/instrument/search/main?q=%s&localeId=2",
              "https://api.onvista.de/api/v1/instruments/search/facet?searchValue=%s",
              "https://api.onvista.de/api/v1/instruments/DERIVATIVE/ISIN:%s/snapshot",
              "https://www.tradegate.de/refresh.php?isin=%s"]:
        try: print("OK ", u % isin, raw(u % isin)[:400].replace("\n"," "))
        except Exception as e: print("ERR", u % isin, repr(e)[:150])
