# JInvest

Web para ver lo ganado y perdido con Trade Republic, las ventas, la cartera, noticias y una guía de la Renta.

- **Datos:** la web no guarda nada aquí. Sube tu CSV de movimientos; se lee y se guarda solo en tu navegador.
- **Dónde está:** Cloudflare Pages publica la carpeta `site/` (y las funciones de `functions/`) cada vez que cambia el código. GitHub Pages sigue publicando la misma web junto con los datos que genera el robot.
- **Precios en directo:** en Cloudflare, `functions/api/precios.js` trae de Tradegate el precio de tus acciones y ETF cada vez que la web lo pide (cada 30 segundos). La cripto llega al momento desde Binance o CoinGecko.
- **Robot de datos:** cada 5 minutos en horario de bolsa (cuando GitHub lo ejecuta), GitHub Actions genera `precios.json` (Tradegate, onvista para turbos y factores, CoinGecko, Yahoo de reserva), `historico.json`, `intradia.json`, `noticias.json` y `mercado.json`. En Cloudflare se leen a través de `functions/datos/`.
- **Noticias:** titulares en español de Google Noticias sobre tus valores y la bolsa, qué podría subir o bajar según su tono, la opinión media de los analistas (Yahoo Finance) y el mapa del mercado. No es una recomendación.
- **Móvil:** se puede añadir a la pantalla de inicio (icono y `manifest.webmanifest`).
- **Valores nuevos:** añade su ISIN a `cartera.json` con el ticker de Yahoo, `""` para que se busque solo, o `"onvista"` para turbos y factores. Cuando lo vendas del todo, pásalo a `pasados.json`.

## Cloudflare Pages

Proyecto conectado a este repositorio, rama `main`, sin comando de compilación (`exit 0`) y con `site` como carpeta de salida.

Orientativo: no es asesoramiento fiscal.
