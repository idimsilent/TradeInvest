// Precios en directo para la web (Cloudflare Pages Functions).
// Uso: /api/precios?i=ISIN1,ISIN2  ->  {"t": "...", "p": {"ISIN1": 123.45, ...}}  (euros, de Tradegate)
const ISIN = /^[A-Z]{2}[A-Z0-9]{9}\d$/;

const num = v => {
  if (v == null) return null;
  if (typeof v === 'number') return v;
  let s = String(v).trim().replace(/\u00a0|\+|%/g, '');
  if (!s || s === './.' || s === '-' || s === '--') return null;
  if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.');   // formato alemán: 1.234,56
  const n = parseFloat(s);
  return Number.isFinite(n) ? n : null;
};

async function tradegate(isin) {
  const r = await fetch('https://www.tradegate.de/refresh.php?isin=' + isin, {
    headers: {
      'Referer': 'https://www.tradegate.de/orderbuch.php?isin=' + isin,
      'X-Requested-With': 'XMLHttpRequest',
      'User-Agent': 'Mozilla/5.0 (compatible; JInvest)'
    },
    cf: {cacheTtl: 15, cacheEverything: true}
  });
  if (!r.ok) return null;
  const j = await r.json();
  const last = num(j.last), bid = num(j.bid), ask = num(j.ask), close = num(j.close);
  const p = last || (bid && ask ? (bid + ask) / 2 : null) || bid || ask || close;
  return p > 0 ? p : null;
}

export async function onRequestGet({request}) {
  const url = new URL(request.url);
  const L = [...new Set((url.searchParams.get('i') || '').split(','))].filter(x => ISIN.test(x)).sort().slice(0, 30);
  const out = {t: new Date().toISOString(), p: {}};
  await Promise.all(L.map(async i => { try { const p = await tradegate(i); if (p) out.p[i] = p; } catch (e) {} }));
  return new Response(JSON.stringify(out), {headers: {'content-type': 'application/json; charset=utf-8', 'cache-control': 'public, max-age=15'}});
}
