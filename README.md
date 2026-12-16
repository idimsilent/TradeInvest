# Mi Trade Republic

Web para ver lo ganado y perdido con Trade Republic, las ventas, la cartera y una guía de la Renta.

- **Datos:** la web no guarda nada aquí. Sube tu CSV de movimientos en la pestaña *Actualizar*; se lee y se guarda solo en tu navegador.
- **Precios:** cada 15 minutos en horario de bolsa, GitHub Actions busca el precio en euros de los valores de `cartera.json` (Tradegate por ISIN, onvista para turbos y factores, CoinGecko para cripto, Yahoo de reserva) y lo publica en `precios.json`.
- **Gráfica de patrimonio:** una vez al día se guardan en `historico.json` los cierres semanales (desde 2021) y diarios (último año) de `cartera.json` y de `pasados.json` (lo que ya vendiste); `intradia.json` guarda los precios cada 15 minutos de los últimos días. Lo que no tenga histórico se dibuja uniendo tus precios de compra y venta. La cripto se actualiza al momento desde la propia página (Binance o CoinGecko).
- **Noticias:** `noticias.json` trae titulares de Google Noticias sobre tus valores y la bolsa, cuánto ha subido o bajado cada uno y la opinión media de los analistas (Yahoo Finance). No es una recomendación.
- **Móvil:** se puede añadir a la pantalla de inicio (icono y `manifest.webmanifest`).
- **Valores nuevos:** añade su ISIN a `cartera.json` con el ticker de Yahoo, `""` para que se busque solo, o `"onvista"` para turbos y factores. Cuando lo vendas del todo, pásalo a `pasados.json`.

Orientativo: no es asesoramiento fiscal.
