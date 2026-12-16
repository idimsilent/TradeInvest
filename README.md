# Mi Trade Republic

Web para ver lo ganado y perdido con Trade Republic, las ventas, la cartera y una guía de la Renta.

- **Datos:** la web no guarda nada aquí. Sube tu CSV de movimientos en la pestaña *Actualizar*; se lee y se guarda solo en tu navegador.
- **Precios:** cada hora, GitHub Actions busca el precio en euros de los valores de `cartera.json` (Tradegate por ISIN, onvista para turbos y factores, CoinGecko para cripto, Yahoo de reserva) y lo publica en `precios.json`.
- **Gráfica de patrimonio:** una vez al día se guardan en `historico.json` los cierres semanales de `cartera.json` y de `pasados.json` (lo que ya vendiste). Lo que no tenga histórico se dibuja uniendo tus precios de compra y venta.
- **Valores nuevos:** añade su ISIN a `cartera.json` con el ticker de Yahoo, `""` para que se busque solo, o `"onvista"` para turbos y factores. Cuando lo vendas del todo, pásalo a `pasados.json`.

Orientativo: no es asesoramiento fiscal.
