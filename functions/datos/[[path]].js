// Los datos que genera el robot de GitHub (precios, histórico, noticias, mercado), servidos desde esta misma web.
const ORIGEN = 'https://idimsilent.github.io/TradeInvest/';

export async function onRequestGet({params}) {
  const f = [].concat(params.path || []).join('/');
  if (!/^[a-z_]+\.json$/.test(f)) return new Response('No encontrado', {status: 404});
  const r = await fetch(ORIGEN + f, {cf: {cacheTtl: 20, cacheEverything: true}});
  return new Response(r.body, {status: r.status, headers: {'content-type': 'application/json; charset=utf-8', 'cache-control': 'public, max-age=20'}});
}
